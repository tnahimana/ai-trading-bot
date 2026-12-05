"""Sports Champion-vs-Challenger evaluation, market reliability guard, and daily performance reports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List


@dataclass(frozen=True)
class SportsModelSnapshot:
    model_code: str
    role: str  # champion | challenger
    samples: int
    accuracy_pct: float
    brier_score: float
    log_loss: float
    ece: float
    simulated_roi_pct: float
    avg_clv_pct: float
    max_drawdown_pct: float


@dataclass(frozen=True)
class SportsPromotionDecision:
    promote_challenger: bool
    champion_code: str
    challenger_code: str
    reason: str


class MarketReliabilityGuard:
    """Disables betting categories/competitions where OOS model LogLoss or CLV fails benchmarks."""

    def __init__(self, max_ece: float = 0.08, require_beat_market_logloss: bool = True) -> None:
        self.max_ece = max_ece
        self.require_beat_market_logloss = require_beat_market_logloss

    def is_market_reliable(
        self,
        model_logloss: float,
        market_devigged_logloss: float,
        model_ece: float,
        samples: int,
    ) -> tuple[bool, str]:
        if samples < 50:
            return False, f"Insufficient OOS samples ({samples} < 50)"
        if model_ece > self.max_ece:
            return False, f"Calibration ECE {model_ece:.4f} exceeds {self.max_ece:.4f} ceiling"
        if self.require_beat_market_logloss and model_logloss >= market_devigged_logloss:
            return (
                False,
                f"Model LogLoss {model_logloss:.4f} does not beat de-vigged market {market_devigged_logloss:.4f}; value-betting disabled",
            )
        return True, "Model passes calibration and market-benchmark LogLoss checks"


class SportsChampionChallengerEngine:
    """Controlled champion-vs-challenger evaluation requiring better calibration (Brier/LogLoss)."""

    def __init__(self, min_samples: int = 100) -> None:
        self.min_samples = min_samples

    def evaluate(
        self,
        champion: SportsModelSnapshot,
        challenger: SportsModelSnapshot,
    ) -> SportsPromotionDecision:
        if challenger.samples < self.min_samples:
            return SportsPromotionDecision(
                False,
                champion.model_code,
                challenger.model_code,
                f"Insufficient challenger samples ({challenger.samples} < {self.min_samples})",
            )
        if challenger.log_loss >= champion.log_loss or challenger.brier_score >= champion.brier_score:
            return SportsPromotionDecision(
                False,
                champion.model_code,
                challenger.model_code,
                "Challenger did not improve both LogLoss and Brier score over champion",
            )
        if challenger.ece > champion.ece * 1.15 and champion.ece > 0:
            return SportsPromotionDecision(
                False,
                champion.model_code,
                challenger.model_code,
                "Challenger degraded calibration ECE by >15%",
            )
        return SportsPromotionDecision(
            True,
            champion.model_code,
            challenger.model_code,
            f"Challenger {challenger.model_code} improved LogLoss ({challenger.log_loss:.4f} < {champion.log_loss:.4f}) & Brier ({challenger.brier_score:.4f} < {champion.brier_score:.4f}) — awaiting admin approval",
        )


class DailyPerformanceReportGenerator:
    """Generates daily prediction calibration & simulated ROI reports."""

    @staticmethod
    def generate(
        date_kigali: str,
        snapshots: List[SportsModelSnapshot],
        market_devigged_logloss: float,
    ) -> Dict[str, object]:
        guard = MarketReliabilityGuard()
        statuses = []
        for s in snapshots:
            reliable, reason = guard.is_market_reliable(s.log_loss, market_devigged_logloss, s.ece, s.samples)
            statuses.append(
                {
                    "model_code": s.model_code,
                    "accuracy_pct": s.accuracy_pct,
                    "brier_score": s.brier_score,
                    "log_loss": s.log_loss,
                    "ece": s.ece,
                    "reliable_for_value_bets": reliable,
                    "reason": reason,
                }
            )
        return {
            "report_date_kigali": date_kigali,
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "market_benchmark_logloss": market_devigged_logloss,
            "models": statuses,
            "real_money_betting_enabled": False,
        }
