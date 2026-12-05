"""Bookmaker odds analysis, expected value, quality scoring, and accumulator analysis."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional


@dataclass(frozen=True)
class DeViggedOddsComparison:
    market: str
    bookmaker: str
    implied_probs: Dict[str, float]
    bookmaker_margin: float
    margin_adjusted_probs: Dict[str, float]
    fair_odds: Dict[str, float]
    available_odds: Dict[str, float]
    is_stale: bool


class OddsIntelligenceEngine:
    """Computes implied probabilities, bookmaker margin, de-vigged probabilities, and fair odds."""

    def __init__(self, max_odds_age_minutes: int = 45) -> None:
        self.max_odds_age_minutes = max_odds_age_minutes

    @staticmethod
    def implied_probability(decimal_odds: float) -> float:
        if decimal_odds <= 1.0:
            raise ValueError("Decimal odds must be strictly greater than 1.0")
        return round(1.0 / decimal_odds, 6)

    @staticmethod
    def fair_odds(calibrated_probability: float) -> float:
        p = max(0.005, min(0.995, calibrated_probability))
        return round(1.0 / p, 4)

    def analyze_market(
        self,
        market: str,
        bookmaker: str,
        decimal_odds_map: Dict[str, float],
        model_probs: Dict[str, float],
        captured_utc: datetime,
        now_utc: Optional[datetime] = None,
    ) -> DeViggedOddsComparison:
        now = now_utc or datetime.now(timezone.utc)
        cap = captured_utc if captured_utc.tzinfo else captured_utc.replace(tzinfo=timezone.utc)
        is_stale = (now - cap) > timedelta(minutes=self.max_odds_age_minutes)

        implied = {k: self.implied_probability(v) for k, v in decimal_odds_map.items()}
        sum_imp = sum(implied.values())
        margin = round(sum_imp - 1.0, 6)
        de_vigged = {k: round(p / max(sum_imp, 1e-9), 6) for k, p in implied.items()}
        fair = {k: self.fair_odds(model_probs.get(k, de_vigged[k])) for k in decimal_odds_map}

        return DeViggedOddsComparison(
            market=market,
            bookmaker=bookmaker,
            implied_probs=implied,
            bookmaker_margin=margin,
            margin_adjusted_probs=de_vigged,
            fair_odds=fair,
            available_odds=dict(decimal_odds_map),
            is_stale=is_stale,
        )


@dataclass(frozen=True)
class ValueBetAssessment:
    qualifies: bool
    outcome: str
    expected_value: float
    model_probability: float
    decimal_odds: float
    fair_odds: float
    reason: str


class ValueBetDetectionEngine:
    """Evaluates EV after uncertainty, margin, and freshness; supports pushes/voids."""

    def __init__(
        self,
        min_ev: float = 0.04,
        max_uncertainty: float = 0.25,
        max_margin: float = 0.12,
        max_odds_for_unverified: float = 8.0,
    ) -> None:
        self.min_ev = min_ev
        self.max_uncertainty = max_uncertainty
        self.max_margin = max_margin
        self.max_odds_for_unverified = max_odds_for_unverified

    @staticmethod
    def calculate_ev(model_probability: float, decimal_odds: float, push_probability: float = 0.0) -> float:
        """EV = P(win) * (odds - 1) - P(loss) * 1 (handles pushes/voids where stake returns)."""
        p_win = max(0.0, min(1.0, model_probability))
        p_push = max(0.0, min(1.0 - p_win, push_probability))
        p_loss = max(0.0, 1.0 - p_win - p_push)
        ev = (p_win * (decimal_odds - 1.0)) - p_loss
        return round(ev, 6)

    def evaluate(
        self,
        outcome: str,
        model_probability: float,
        decimal_odds: float,
        bookmaker_margin: float,
        uncertainty: float,
        is_stale: bool,
        push_probability: float = 0.0,
    ) -> ValueBetAssessment:
        fair = OddsIntelligenceEngine.fair_odds(model_probability)
        ev = self.calculate_ev(model_probability, decimal_odds, push_probability=push_probability)

        if is_stale:
            return ValueBetAssessment(False, outcome, ev, model_probability, decimal_odds, fair, "Bookmaker odds are stale")
        if bookmaker_margin > self.max_margin:
            return ValueBetAssessment(False, outcome, ev, model_probability, decimal_odds, fair, f"Bookmaker margin {bookmaker_margin:.2%} exceeds limit")
        if uncertainty > self.max_uncertainty:
            return ValueBetAssessment(False, outcome, ev, model_probability, decimal_odds, fair, f"Prediction uncertainty {uncertainty:.2f} too high")
        if decimal_odds > self.max_odds_for_unverified and model_probability < 0.20:
            return ValueBetAssessment(False, outcome, ev, model_probability, decimal_odds, fair, "Rejected longshot odds with low calibrated probability")

        # Conservative uncertainty-adjusted EV check
        conservative_prob = max(0.0, model_probability - (uncertainty * 0.20))
        conservative_ev = self.calculate_ev(conservative_prob, decimal_odds, push_probability=push_probability)
        if conservative_ev < self.min_ev:
            return ValueBetAssessment(
                False,
                outcome,
                ev,
                model_probability,
                decimal_odds,
                fair,
                f"Uncertainty-adjusted EV {conservative_ev:.2%} below minimum {self.min_ev:.2%}",
            )

        return ValueBetAssessment(
            True,
            outcome,
            ev,
            model_probability,
            decimal_odds,
            fair,
            f"Theoretical positive EV {ev:.2%} (fair odds {fair:.2f} vs {decimal_odds:.2f})",
        )


@dataclass(frozen=True)
class QualityScoreResult:
    score: float
    classification: str  # high_quality | moderate_quality | low_quality | insufficient_data | no_qualifying_opportunity


class PredictionQualityEngine:
    """0-100 analytical quality scoring kept strictly separate from outcome probability."""

    @staticmethod
    def evaluate(
        data_completeness: float,
        sample_size: int,
        lineup_confirmed: bool,
        model_agreement: float,
        odds_available: bool,
        uncertainty: float,
    ) -> QualityScoreResult:
        if data_completeness < 0.50 or sample_size < 10:
            return QualityScoreResult(round(data_completeness * 40.0, 1), "insufficient_data")

        pts = 0.0
        pts += max(0.0, min(1.0, data_completeness)) * 30.0
        pts += min(1.0, sample_size / 50.0) * 20.0
        pts += (15.0 if lineup_confirmed else 6.0)
        pts += max(0.0, min(1.0, model_agreement)) * 20.0
        pts += (10.0 if odds_available else 0.0)
        pts += max(0.0, 1.0 - uncertainty) * 5.0
        score = round(min(100.0, max(0.0, pts)), 2)

        if score >= 75.0:
            cls = "high_quality"
        elif score >= 55.0:
            cls = "moderate_quality"
        elif score >= 35.0:
            cls = "low_quality"
        else:
            cls = "no_qualifying_opportunity"
        return QualityScoreResult(score, cls)


@dataclass(frozen=True)
class AccumulatorLeg:
    fixture_uid: str
    outcome: str
    decimal_odds: float
    model_probability: float


@dataclass(frozen=True)
class AccumulatorAnalysisResult:
    combined_odds: float
    joint_probability: float
    loss_probability: float
    expected_value: float
    correlation_penalty_applied: float
    disclosure: str


class AccumulatorAnalysisEngine:
    """Educational accumulator analyzer with correlation penalty & explicit risk disclosure."""

    @staticmethod
    def analyze(legs: List[AccumulatorLeg], stake: float = 10.0) -> AccumulatorAnalysisResult:
        if not legs:
            return AccumulatorAnalysisResult(1.0, 0.0, 1.0, -1.0, 0.0, "No selections provided.")

        combined_odds = 1.0
        indep_prob = 1.0
        seen_fixtures: set[str] = set()
        same_fixture_count = 0

        for leg in legs:
            combined_odds *= max(1.01, leg.decimal_odds)
            indep_prob *= max(0.001, min(0.999, leg.model_probability))
            if leg.fixture_uid in seen_fixtures:
                same_fixture_count += 1
            seen_fixtures.add(leg.fixture_uid)

        # Apply conservative correlation penalty when legs share a fixture or have >=3 legs
        corr_penalty = 0.0
        if same_fixture_count > 0:
            corr_penalty = min(0.35, 0.15 * same_fixture_count)
        elif len(legs) >= 3:
            corr_penalty = 0.05

        joint_prob = round(max(0.0, indep_prob * (1.0 - corr_penalty)), 6)
        combined_odds = round(combined_odds, 4)
        ev = round((joint_prob * combined_odds) - 1.0, 6)
        loss_prob = round(1.0 - joint_prob, 6)

        return AccumulatorAnalysisResult(
            combined_odds=combined_odds,
            joint_probability=joint_prob,
            loss_probability=loss_prob,
            expected_value=ev,
            correlation_penalty_applied=corr_penalty,
            disclosure="Educational analysis only: accumulators carry higher loss probability than single selections and should never be used to recover losses.",
        )
