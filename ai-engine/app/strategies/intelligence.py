from dataclasses import dataclass
from decimal import Decimal
import pandas as pd

from app.regimes.classifier import MarketRegime, RegimeClassifier


@dataclass(frozen=True)
class StrategyHealth:
    strategy_code: str
    total_trades: int
    win_rate_pct: float
    net_profit: Decimal
    profit_factor: Decimal
    expectancy: Decimal
    eligible: bool
    reason: str


@dataclass(frozen=True)
class OpportunityScore:
    symbol: str
    score: float
    regime: str
    adx: float
    volatility: float
    eligible: bool
    reason: str


class StrategyIntelligenceEngine:
    """Evaluates strategy track records and disables persistently negative-expectancy strategies."""

    def __init__(self, min_sample: int = 5) -> None:
        self.min_sample = min_sample

    def evaluate_history(self, strategy_code: str, net_pnls: list[Decimal]) -> StrategyHealth:
        n = len(net_pnls)
        if n == 0:
            return StrategyHealth(strategy_code, 0, 0.0, Decimal("0"), Decimal("0"), Decimal("0"), True, "No trades yet; eligible for validation.")

        wins = [p for p in net_pnls if p > Decimal("0")]
        losses = [p for p in net_pnls if p <= Decimal("0")]
        gross_win = sum(wins, Decimal("0"))
        gross_loss = abs(sum(losses, Decimal("0")))
        net = sum(net_pnls, Decimal("0"))
        pf = (gross_win / gross_loss) if gross_loss > Decimal("0") else (Decimal("99.0") if gross_win > Decimal("0") else Decimal("0"))
        exp = net / Decimal(n)
        wr = round(len(wins) / n * 100.0, 2)

        eligible = True
        reason = "Strategy expectancy within acceptable bounds."
        if n >= self.min_sample and exp < Decimal("0") and pf < Decimal("1.0"):
            eligible = False
            reason = f"Disabled: persistently negative expectancy ({exp:.2f}) and PF ({pf:.2f}) over {n} trades."

        return StrategyHealth(
            strategy_code=strategy_code,
            total_trades=n,
            win_rate_pct=wr,
            net_profit=net.quantize(Decimal("0.01")),
            profit_factor=pf.quantize(Decimal("0.01")),
            expectancy=exp.quantize(Decimal("0.01")),
            eligible=eligible,
            reason=reason,
        )


class MarketOpportunityScanner:
    """Ranks Binance Spot pairs by liquidity, spread, regime, trend strength, and correlation."""

    CORE_ASSETS = {"BTC/USDT", "ETH/USDT"}

    def __init__(self, classifier: RegimeClassifier | None = None) -> None:
        self.classifier = classifier or RegimeClassifier()

    def score_pair(
        self,
        symbol: str,
        df_ind: pd.DataFrame,
        spread_bps: Decimal = Decimal("5.0"),
        depth_usdt: Decimal = Decimal("100000.0"),
        open_symbols: list[str] | None = None,
    ) -> OpportunityScore:
        assessment = self.classifier.classify(df_ind, spread_bps=spread_bps, orderbook_depth_usdt=depth_usdt)
        adx = float(assessment.trend_strength)
        vol = float(assessment.volatility_score)

        if assessment.regime in (MarketRegime.STRONG_BEAR, MarketRegime.LOW_LIQUIDITY, MarketRegime.ABNORMAL):
            return OpportunityScore(symbol, 0.0, assessment.regime.value, adx, vol, False, f"Suspended in {assessment.regime.value}.")

        base_bonus = 15.0 if symbol in self.CORE_ASSETS else 5.0
        corr_penalty = 15.0 if open_symbols and any(s != symbol for s in open_symbols) and symbol not in self.CORE_ASSETS else 0.0
        regime_pts = 35.0 if assessment.regime in (MarketRegime.STRONG_BULL, MarketRegime.WEAK_BULL) else 15.0
        adx_pts = min(30.0, adx)
        spread_pts = max(0.0, 20.0 - float(spread_bps))

        score = max(0.0, round(base_bonus + regime_pts + adx_pts + spread_pts - corr_penalty, 2))
        return OpportunityScore(symbol, score, assessment.regime.value, adx, vol, score >= 45.0, assessment.reason)
