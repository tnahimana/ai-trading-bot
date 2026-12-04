from dataclasses import dataclass
from decimal import Decimal

from app.regimes.classifier import MarketRegime
from app.strategies.base import SignalType, StrategyDecision


@dataclass(frozen=True)
class SignalQualityResult:
    score: float
    passed: bool
    threshold: float
    reason: str
    components: dict[str, float]


@dataclass(frozen=True)
class ExpectancyResult:
    approved: bool
    probability_of_profit: float
    expected_gross_return: Decimal
    expected_net_return: Decimal
    expected_downside: Decimal
    estimated_fees: Decimal
    estimated_slippage: Decimal
    confidence_low: Decimal
    confidence_high: Decimal
    reason: str


class SignalQualityEngine:
    """
    Composite heuristic signal quality scorer (0-100).
    Score is a filtering heuristic, NOT a calibrated probability of profit.
    """

    def __init__(self, threshold: float = 80.0, max_spread_bps: float = 25.0) -> None:
        self.threshold = threshold
        self.max_spread_bps = max_spread_bps

    def evaluate(
        self,
        decision: StrategyDecision,
        regime: MarketRegime,
        adx: float = 20.0,
        volume_ratio: float = 1.0,
        spread_bps: float = 5.0,
        orderbook_depth_usdt: float = 100_000.0,
        stale_seconds: float = 0.0,
        mtf_confirmed: bool = True,
    ) -> SignalQualityResult:
        if decision.signal != SignalType.BUY:
            return SignalQualityResult(0.0, False, self.threshold, f"Signal is {decision.signal.value}, not BUY.", {})
        if stale_seconds > 15.0:
            return SignalQualityResult(0.0, False, self.threshold, "Market data is stale.", {})
        if spread_bps > self.max_spread_bps or orderbook_depth_usdt < 10_000.0:
            return SignalQualityResult(0.0, False, self.threshold, "Spread excessive or liquidity insufficient.", {})
        if regime in (MarketRegime.STRONG_BEAR, MarketRegime.LOW_LIQUIDITY, MarketRegime.ABNORMAL):
            return SignalQualityResult(0.0, False, self.threshold, f"Regime {regime.value} unsuitable for long entry.", {})

        regime_pts = 20.0 if regime in (MarketRegime.STRONG_BULL, MarketRegime.WEAK_BULL) else (14.0 if regime == MarketRegime.SIDEWAYS else 5.0)
        trend_pts = min(20.0, max(0.0, (adx / 30.0) * 20.0)) if mtf_confirmed else 5.0
        vol_pts = min(15.0, max(0.0, (volume_ratio / 1.5) * 15.0))
        conf_pts = min(25.0, max(0.0, float(decision.confidence) * 25.0))
        rr = float((decision.take_profit_price - decision.entry_price) / max(Decimal("0.00000001"), decision.entry_price - decision.stop_loss_price))
        rr_pts = min(20.0, max(0.0, (rr / 2.5) * 20.0))

        total = round(regime_pts + trend_pts + vol_pts + conf_pts + rr_pts, 2)
        passed = total >= self.threshold and mtf_confirmed
        reason = "Signal quality passed." if passed else f"Signal quality {total:.1f} below threshold {self.threshold:.1f}."
        return SignalQualityResult(
            score=total,
            passed=passed,
            threshold=self.threshold,
            reason=reason,
            components={
                "regime": regime_pts,
                "trend_mtf": trend_pts,
                "volume": vol_pts,
                "confidence": conf_pts,
                "reward_risk": rr_pts,
            },
        )


class ExpectancyEngine:
    """
    Positive expectancy gate:
    EV = P(win) * AvgWin - P(loss) * AvgLoss - EstimatedExecutionCosts - SafetyMargin
    """

    def __init__(
        self,
        fee_round_trip: Decimal = Decimal("0.0020"),
        slippage_round_trip: Decimal = Decimal("0.0010"),
        safety_margin: Decimal = Decimal("0.0015"),
    ) -> None:
        self.fee_round_trip = fee_round_trip
        self.slippage_round_trip = slippage_round_trip
        self.safety_margin = safety_margin

    def evaluate(
        self,
        decision: StrategyDecision,
        calibrated_prob_win: float | None = None,
        uncertainty_penalty: float = 0.05,
    ) -> ExpectancyResult:
        entry = decision.entry_price
        if entry <= Decimal("0") or decision.signal != SignalType.BUY:
            return ExpectancyResult(False, 0.0, Decimal("0"), Decimal("0"), Decimal("0"), self.fee_round_trip, self.slippage_round_trip, Decimal("0"), Decimal("0"), "Not a valid BUY entry.")

        avg_win = max(Decimal("0"), (decision.take_profit_price - entry) / entry)
        avg_loss = max(Decimal("0"), (entry - decision.stop_loss_price) / entry)

        raw_p = float(calibrated_prob_win if calibrated_prob_win is not None else decision.confidence)
        p_win = max(0.05, min(0.95, raw_p - uncertainty_penalty))
        p_loss = 1.0 - p_win

        gross_ev = Decimal(str(p_win)) * avg_win - Decimal(str(p_loss)) * avg_loss
        total_costs = self.fee_round_trip + self.slippage_round_trip
        net_ev = gross_ev - total_costs

        conf_low = net_ev - Decimal(str(uncertainty_penalty)) * (avg_win + avg_loss)
        conf_high = net_ev + Decimal(str(uncertainty_penalty)) * (avg_win + avg_loss)

        approved = net_ev > self.safety_margin
        reason = (
            f"Positive net expectancy ({net_ev * 100:.2f}% > {self.safety_margin * 100:.2f}% margin)."
            if approved
            else f"Rejected: net expectancy {net_ev * 100:.2f}% below safety margin {self.safety_margin * 100:.2f}%."
        )
        return ExpectancyResult(
            approved=approved,
            probability_of_profit=round(p_win, 4),
            expected_gross_return=gross_ev.quantize(Decimal("0.000001")),
            expected_net_return=net_ev.quantize(Decimal("0.000001")),
            expected_downside=avg_loss.quantize(Decimal("0.000001")),
            estimated_fees=self.fee_round_trip,
            estimated_slippage=self.slippage_round_trip,
            confidence_low=conf_low.quantize(Decimal("0.000001")),
            confidence_high=conf_high.quantize(Decimal("0.000001")),
            reason=reason,
        )
