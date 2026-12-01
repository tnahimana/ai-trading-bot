from dataclasses import dataclass
import numpy as np
import pandas as pd

from app.ml.trainer import ModelEvalResult


@dataclass(frozen=True)
class PromotionDecision:
    approved_for_shadow: bool
    reason: str


class ChampionChallengerEvaluator:
    """
    Gates model promotion strictly on out-of-sample generalization and calibration.
    Never promotes solely on training accuracy.
    """

    def __init__(
        self,
        min_oos_roc_auc: float = 0.52,
        max_oos_brier_score: float = 0.25,
    ) -> None:
        self.min_oos_roc_auc = min_oos_roc_auc
        self.max_oos_brier_score = max_oos_brier_score

    def evaluate_challenger(
        self,
        challenger: ModelEvalResult,
        champion: ModelEvalResult | None = None,
    ) -> PromotionDecision:
        if challenger.oos_roc_auc < self.min_oos_roc_auc:
            return PromotionDecision(
                approved_for_shadow=False,
                reason=f"OOS ROC-AUC {challenger.oos_roc_auc:.4f} below minimum {self.min_oos_roc_auc:.4f}",
            )

        if challenger.oos_brier_score > self.max_oos_brier_score:
            return PromotionDecision(
                approved_for_shadow=False,
                reason=f"OOS Brier score {challenger.oos_brier_score:.4f} exceeds maximum {self.max_oos_brier_score:.4f}",
            )

        if champion is not None:
            if challenger.oos_roc_auc <= champion.oos_roc_auc and challenger.oos_brier_score >= champion.oos_brier_score:
                return PromotionDecision(
                    approved_for_shadow=False,
                    reason="Challenger did not outperform current champion on OOS ROC-AUC or Brier score",
                )

        return PromotionDecision(
            approved_for_shadow=True,
            reason="Challenger passed OOS validation; eligible for shadow-mode deployment",
        )


class DriftDetector:
    """Population Stability Index (PSI) feature drift detector."""

    @staticmethod
    def calculate_psi(
        baseline: np.ndarray, current: np.ndarray, bins: int = 10
    ) -> float:
        if len(baseline) < bins or len(current) < bins:
            return 0.0

        quantiles = np.linspace(0, 100, bins + 1)
        edges = np.unique(np.percentile(baseline, quantiles))
        if len(edges) < 3:
            return 0.0

        edges[0] = -np.inf
        edges[-1] = np.inf

        base_counts, _ = np.histogram(baseline, bins=edges)
        curr_counts, _ = np.histogram(current, bins=edges)

        base_pct = np.clip(base_counts / max(len(baseline), 1), 1e-4, 1.0)
        curr_pct = np.clip(curr_counts / max(len(current), 1), 1e-4, 1.0)

        psi = float(np.sum((curr_pct - base_pct) * np.log(curr_pct / base_pct)))
        return round(psi, 6)

    def detect_feature_drift(
        self,
        train_df: pd.DataFrame,
        live_df: pd.DataFrame,
        psi_threshold: float = 0.25,
    ) -> dict[str, float]:
        drifted: dict[str, float] = {}
        for col in train_df.columns:
            if col not in live_df.columns:
                continue
            psi = self.calculate_psi(
                train_df[col].dropna().to_numpy(),
                live_df[col].dropna().to_numpy(),
            )
            if psi >= psi_threshold:
                drifted[col] = psi
        return drifted
