from dataclasses import dataclass
from enum import Enum

from app.regimes.classifier import MarketRegime
from app.strategies.base import SignalType, StrategyDecision


class RejectionCode(str, Enum):
    MARKET_REGIME_UNFAVORABLE = "MARKET_REGIME_UNFAVORABLE"
    INSUFFICIENT_AI_CONFIDENCE = "INSUFFICIENT_AI_CONFIDENCE"
    NEGATIVE_EXPECTANCY = "NEGATIVE_EXPECTANCY"
    SIGNAL_SCORE_TOO_LOW = "SIGNAL_SCORE_TOO_LOW"
    INSUFFICIENT_BALANCE = "INSUFFICIENT_BALANCE"
    MAXIMUM_EXPOSURE_REACHED = "MAXIMUM_EXPOSURE_REACHED"
    HIGH_SPREAD = "HIGH_SPREAD"
    LOW_LIQUIDITY = "LOW_LIQUIDITY"
    EXCESSIVE_VOLATILITY = "EXCESSIVE_VOLATILITY"
    COOLDOWN_ACTIVE = "COOLDOWN_ACTIVE"
    DAILY_LOSS_LIMIT_REACHED = "DAILY_LOSS_LIMIT_REACHED"
    STALE_MARKET_DATA = "STALE_MARKET_DATA"
    DUPLICATE_SIGNAL = "DUPLICATE_SIGNAL"
    EXCHANGE_MINIMUM_NOTIONAL = "EXCHANGE_MINIMUM_NOTIONAL"
    STRATEGY_DISABLED = "STRATEGY_DISABLED"
    MODEL_DEGRADATION = "MODEL_DEGRADATION"
    EXCHANGE_UNAVAILABLE = "EXCHANGE_UNAVAILABLE"
    SIGNAL_EXPIRED = "SIGNAL_EXPIRED"


@dataclass(frozen=True)
class OpportunityScoreResult:
    total_score: float
    passed: bool
    threshold: float
    breakdown: dict[str, float]
    reason: str


class EntryOpportunityScore:
    """
    Experimental 0-100 opportunity scoring engine (NOT a calibrated probability of profit):
    - Trend alignment: 20
    - AI-estimated opportunity quality: 20
    - Momentum confirmation: 15
    - Volume confirmation: 10
    - Market regime compatibility: 10
    - Support & resistance quality: 10
    - Liquidity & spread quality: 5
    - Entry timing quality: 10
    """

    def __init__(self, threshold: float = 70.0) -> None:
        self.threshold = threshold

    def score(
        self,
        decision: StrategyDecision,
        regime: MarketRegime,
        mtf_aligned: bool = True,
        adx: float = 22.0,
        volume_ratio: float = 1.2,
        spread_bps: float = 5.0,
        depth_usdt: float = 100_000.0,
        sr_quality: float = 0.8,
        timing_quality: float = 0.85,
        ai_probability: float = 0.56,
    ) -> OpportunityScoreResult:
        if decision.signal != SignalType.BUY:
            return OpportunityScoreResult(0.0, False, self.threshold, {}, "Non-BUY signal.")

        trend_pts = 20.0 if mtf_aligned and adx >= 22.0 else (12.0 if mtf_aligned else 4.0)
        ai_pts = min(20.0, max(0.0, ((ai_probability - 0.45) / 0.35) * 20.0))
        mom_pts = min(15.0, max(0.0, float(decision.confidence) * 18.0))
        vol_pts = min(10.0, max(0.0, (volume_ratio / 1.5) * 10.0))
        reg_pts = (
            10.0 if regime in (MarketRegime.STRONG_BULL, MarketRegime.WEAK_BULL)
            else (7.0 if regime == MarketRegime.SIDEWAYS else 0.0)
        )
        sr_pts = min(10.0, max(0.0, sr_quality * 10.0))
        liq_pts = 5.0 if spread_bps <= 15.0 and depth_usdt >= 25_000.0 else (2.5 if spread_bps <= 25.0 else 0.0)
        timing_pts = min(10.0, max(0.0, timing_quality * 10.0))

        total = round(trend_pts + ai_pts + mom_pts + vol_pts + reg_pts + sr_pts + liq_pts + timing_pts, 2)
        passed = total >= self.threshold
        breakdown = {
            "trend_alignment": trend_pts,
            "ai_quality": round(ai_pts, 2),
            "momentum": round(mom_pts, 2),
            "volume": round(vol_pts, 2),
            "regime_compatibility": reg_pts,
            "support_resistance": sr_pts,
            "liquidity_spread": liq_pts,
            "entry_timing": timing_pts,
        }
        reason = f"Opportunity score {total:.1f}/100 ({'PASS' if passed else 'BELOW_THRESHOLD'} {self.threshold:.1f})."
        return OpportunityScoreResult(total, passed, self.threshold, breakdown, reason)
