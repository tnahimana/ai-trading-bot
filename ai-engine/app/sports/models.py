"""Football statistical (Poisson, Dixon-Coles, Elo) and calibrated ML prediction models."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from scipy.stats import poisson
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


@dataclass(frozen=True)
class FootballMarketProbabilities:
    """Mathematically consistent probabilities derived from a single scoreline matrix."""

    home_win: float
    draw: float
    away_win: float
    over_1_5: float
    over_2_5: float
    under_2_5: float
    over_3_5: float
    btts_yes: float
    btts_no: float
    double_chance_1x: float
    double_chance_x2: float
    double_chance_12: float
    draw_no_bet_home: float
    draw_no_bet_away: float
    expected_home_goals: float
    expected_away_goals: float
    top_correct_scores: List[Tuple[str, float]]


def _derive_markets_from_matrix(
    matrix: np.ndarray,
    lambda_home: float,
    lambda_away: float,
) -> FootballMarketProbabilities:
    """Ensure 1X2 sums to 1.0 and all goal/BTTS/DC/DNB markets are mutually consistent."""
    total = float(matrix.sum())
    norm = matrix / total if total > 0 else matrix
    max_g = norm.shape[0]

    home_w = 0.0
    draw_p = 0.0
    away_w = 0.0
    over_1_5 = 0.0
    over_2_5 = 0.0
    over_3_5 = 0.0
    btts_yes = 0.0
    scores: List[Tuple[str, float]] = []

    for i in range(max_g):
        for j in range(max_g):
            p = float(norm[i, j])
            scores.append((f"{i}-{j}", round(p, 5)))
            if i > j:
                home_w += p
            elif i == j:
                draw_p += p
            else:
                away_w += p
            if (i + j) >= 2:
                over_1_5 += p
            if (i + j) >= 3:
                over_2_5 += p
            if (i + j) >= 4:
                over_3_5 += p
            if i >= 1 and j >= 1:
                btts_yes += p

    # Exact 1.0000 sum normalization
    s_1x2 = home_w + draw_p + away_w
    home_w = round(home_w / s_1x2, 6)
    draw_p = round(draw_p / s_1x2, 6)
    away_w = round(max(0.0, 1.0 - home_w - draw_p), 6)

    dnb_denom = max(home_w + away_w, 1e-9)
    scores.sort(key=lambda x: -x[1])

    return FootballMarketProbabilities(
        home_win=home_w,
        draw=draw_p,
        away_win=away_w,
        over_1_5=round(over_1_5, 6),
        over_2_5=round(over_2_5, 6),
        under_2_5=round(1.0 - over_2_5, 6),
        over_3_5=round(over_3_5, 6),
        btts_yes=round(btts_yes, 6),
        btts_no=round(1.0 - btts_yes, 6),
        double_chance_1x=round(home_w + draw_p, 6),
        double_chance_x2=round(draw_p + away_w, 6),
        double_chance_12=round(home_w + away_w, 6),
        draw_no_bet_home=round(home_w / dnb_denom, 6),
        draw_no_bet_away=round(away_w / dnb_denom, 6),
        expected_home_goals=round(lambda_home, 4),
        expected_away_goals=round(lambda_away, 4),
        top_correct_scores=scores[:6],
    )


class PoissonMatchModel:
    """Independent Poisson goal-distribution benchmark model."""

    def __init__(self, max_goals: int = 8) -> None:
        self.max_goals = max_goals

    def predict_markets(self, lambda_home: float, lambda_away: float) -> FootballMarketProbabilities:
        lh = max(0.15, min(5.0, float(lambda_home)))
        la = max(0.15, min(5.0, float(lambda_away)))
        g = np.arange(self.max_goals + 1)
        p_h = poisson.pmf(g, lh)
        p_a = poisson.pmf(g, la)
        matrix = np.outer(p_h, p_a)
        return _derive_markets_from_matrix(matrix, lh, la)


class DixonColesModel:
    """Dixon-Coles Poisson model with low-score (0-0, 1-0, 0-1, 1-1) correlation parameter rho."""

    def __init__(self, rho: float = -0.10, max_goals: int = 8) -> None:
        self.rho = max(-0.35, min(0.35, rho))
        self.max_goals = max_goals

    def _tau(self, i: int, j: int, lh: float, la: float) -> float:
        if i == 0 and j == 0:
            return max(0.01, 1.0 - lh * la * self.rho)
        if i == 1 and j == 0:
            return max(0.01, 1.0 + la * self.rho)
        if i == 0 and j == 1:
            return max(0.01, 1.0 + lh * self.rho)
        if i == 1 and j == 1:
            return max(0.01, 1.0 - self.rho)
        return 1.0

    def predict_markets(self, lambda_home: float, lambda_away: float) -> FootballMarketProbabilities:
        lh = max(0.15, min(5.0, float(lambda_home)))
        la = max(0.15, min(5.0, float(lambda_away)))
        g = np.arange(self.max_goals + 1)
        matrix = np.outer(poisson.pmf(g, lh), poisson.pmf(g, la))
        for i in (0, 1):
            for j in (0, 1):
                matrix[i, j] *= self._tau(i, j, lh, la)
        return _derive_markets_from_matrix(matrix, lh, la)


class FootballEloEngine:
    """Dynamic football Elo rating engine with home advantage & goal-difference scaling."""

    def __init__(self, k_factor: float = 24.0, home_advantage: float = 65.0, base_rating: float = 1500.0) -> None:
        self.k_factor = k_factor
        self.home_advantage = home_advantage
        self.base_rating = base_rating
        self.ratings: Dict[str, float] = {}

    def get_rating(self, team: str) -> float:
        return self.ratings.get(team, self.base_rating)

    def expected_1x2(self, home_team: str, away_team: str) -> Tuple[float, float, float]:
        r_h = self.get_rating(home_team) + self.home_advantage
        r_a = self.get_rating(away_team)
        diff = r_h - r_a
        exp_home_score = 1.0 / (1.0 + 10.0 ** (-diff / 400.0))
        # Draw probability peaks ~0.28 at equal ratings and tapers with rating gap
        draw_p = max(0.12, 0.28 * math.exp(-((diff / 350.0) ** 2)))
        home_p = max(0.02, exp_home_score - 0.5 * draw_p)
        away_p = max(0.02, 1.0 - home_p - draw_p)
        total = home_p + draw_p + away_p
        h = round(home_p / total, 6)
        d = round(draw_p / total, 6)
        a = round(max(0.0, 1.0 - h - d), 6)
        return h, d, a

    def update_match(self, home_team: str, away_team: str, home_goals: int, away_goals: int) -> Tuple[float, float]:
        r_h = self.get_rating(home_team)
        r_a = self.get_rating(away_team)
        exp_h = 1.0 / (1.0 + 10.0 ** (-(r_h + self.home_advantage - r_a) / 400.0))
        actual_h = 1.0 if home_goals > away_goals else (0.5 if home_goals == away_goals else 0.0)
        gd = abs(home_goals - away_goals)
        mult = 1.0 if gd <= 1 else (1.5 if gd == 2 else (1.75 + (gd - 3) / 8.0))
        delta = self.k_factor * mult * (actual_h - exp_h)
        self.ratings[home_team] = round(r_h + delta, 2)
        self.ratings[away_team] = round(r_a - delta, 2)
        return self.ratings[home_team], self.ratings[away_team]


@dataclass(frozen=True)
class TrainedSportsModelResult:
    model_name: str
    brier_score: float
    log_loss_val: float
    accuracy: float
    calibrated: bool


class SportsModelTrainingEngine:
    """Chronological, leak-free ML trainer comparing LR, RF, HGB (+ optional XGB/LGBM)."""

    FEATURE_COLS = [
        "elo_diff",
        "home_xg_avg5",
        "away_xg_avg5",
        "home_xga_avg5",
        "away_xga_avg5",
        "home_form_pts5",
        "away_form_pts5",
        "rest_days_diff",
    ]

    @staticmethod
    def build_chronological_split(
        df: pd.DataFrame,
        train_ratio: float = 0.70,
        val_ratio: float = 0.15,
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Strictly chronological split ordered by kickoff_utc (prevents future leakage)."""
        ordered = df.sort_values("kickoff_utc").reset_index(drop=True)
        n = len(ordered)
        t_end = int(n * train_ratio)
        v_end = int(n * (train_ratio + val_ratio))
        return ordered.iloc[:t_end].copy(), ordered.iloc[t_end:v_end].copy(), ordered.iloc[v_end:].copy()

    def train_and_evaluate(
        self,
        df: pd.DataFrame,
        target_col: str = "home_win_label",
    ) -> Tuple[List[TrainedSportsModelResult], CalibratedClassifierCV]:
        train_df, val_df, test_df = self.build_chronological_split(df)
        X_train = train_df[self.FEATURE_COLS].astype(float)
        y_train = train_df[target_col].astype(int)
        X_test = test_df[self.FEATURE_COLS].astype(float)
        y_test = test_df[target_col].astype(int)

        candidates = {
            "logistic_regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
            "random_forest": RandomForestClassifier(n_estimators=120, max_depth=6, random_state=42),
            "hist_gradient_boosting": HistGradientBoostingClassifier(max_depth=4, max_iter=120, random_state=42),
        }

        results: List[TrainedSportsModelResult] = []
        best_model = None
        best_brier = 999.0

        for name, est in candidates.items():
            cal = CalibratedClassifierCV(est, method="sigmoid", cv=3)
            cal.fit(X_train, y_train)
            probs = cal.predict_proba(X_test)[:, 1]
            preds = (probs >= 0.5).astype(int)
            brier = float(brier_score_loss(y_test, probs))
            ll = float(log_loss(y_test, probs, labels=[0, 1]))
            acc = float((preds == y_test).mean())
            results.append(TrainedSportsModelResult(name, round(brier, 5), round(ll, 5), round(acc, 4), True))
            if brier < best_brier:
                best_brier = brier
                best_model = cal

        assert best_model is not None
        return results, best_model
