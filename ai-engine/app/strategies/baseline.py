from dataclasses import dataclass
from decimal import Decimal
import pandas as pd

from app.regimes.classifier import MarketRegime
from app.strategies.base import BaseStrategy, SignalType, StrategyDecision


class TrendFollowingStrategy(BaseStrategy):
    """Strategy A: AI-assisted trend following (EMA + MACD + RSI + ADX + ATR)."""

    code = "trend_following"
    allowed_regimes = {MarketRegime.STRONG_BULL, MarketRegime.WEAK_BULL}

    def evaluate(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: MarketRegime,
        ml_prob_positive: float | None = None,
        estimated_cost_pct: Decimal = Decimal("0.0025"),
    ) -> StrategyDecision:
        last = df.iloc[-1]
        price = Decimal(str(round(float(last["close"]), 8)))

        if not self.is_eligible(regime):
            return self._hold(symbol, self.code, regime, price, f"Regime {regime.value} ineligible for trend following")

        ema9 = float(last["ema_9"])
        ema21 = float(last["ema_21"])
        ema50 = float(last["ema_50"])
        macd_hist = float(last["macd_hist"])
        rsi_val = float(last["rsi_14"])
        adx_val = float(last["adx_14"])
        atr_val = float(last["atr_14"])
        vol_z = float(last.get("volume_zscore_20", 0.0) or 0.0)

        indicators = {
            "ema_9": round(ema9, 4),
            "ema_21": round(ema21, 4),
            "ema_50": round(ema50, 4),
            "macd_hist": round(macd_hist, 4),
            "rsi_14": round(rsi_val, 2),
            "adx_14": round(adx_val, 2),
            "atr_14": round(atr_val, 4),
        }

        if atr_val <= 0:
            return self._hold(symbol, self.code, regime, price, "Invalid ATR", indicators)

        prob = ml_prob_positive if ml_prob_positive is not None else 0.60
        trend_ok = ema9 > ema21 > ema50 and macd_hist > 0 and 45.0 <= rsi_val <= 70.0 and adx_val >= 20.0
        if not trend_ok or prob < 0.55:
            return self._hold(symbol, self.code, regime, price, "Trend/ML confirmation criteria not met", indicators)

        sl = price - Decimal("2.0") * Decimal(str(round(atr_val, 8)))
        tp = price + Decimal("4.5") * Decimal(str(round(atr_val, 8)))
        expected_gross = (tp - price) / price
        expected_net = expected_gross - estimated_cost_pct
        downside_risk = (price - sl) / price

        if expected_net <= Decimal("0.002"):
            return self._hold(symbol, self.code, regime, price, "Expected net return does not clear cost + safety margin", indicators)

        conf = min(0.95, 0.50 + 0.3 * prob + (0.1 if vol_z > 0.5 else 0.0))
        return StrategyDecision(
            symbol=symbol,
            signal=SignalType.BUY,
            strategy_code=self.code,
            market_regime=regime,
            confidence=Decimal(str(round(conf, 4))),
            expected_net_return=expected_net.quantize(Decimal("0.000001")),
            estimated_downside_risk=downside_risk.quantize(Decimal("0.000001")),
            entry_price=price,
            stop_loss_price=sl.quantize(Decimal("0.00000001")),
            take_profit_price=tp.quantize(Decimal("0.00000001")),
            indicators=indicators,
            explanation=f"Trend BUY: EMA9>EMA21>EMA50, ADX={adx_val:.1f}, RSI={rsi_val:.1f}, ML_P+={prob:.2f}",
        )


class MeanReversionStrategy(BaseStrategy):
    """Strategy B: Mean reversion (Bollinger Bands + RSI), strictly active in sideways markets."""

    code = "mean_reversion"
    allowed_regimes = {MarketRegime.SIDEWAYS}

    def evaluate(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: MarketRegime,
        ml_prob_positive: float | None = None,
        estimated_cost_pct: Decimal = Decimal("0.0025"),
    ) -> StrategyDecision:
        last = df.iloc[-1]
        price = Decimal(str(round(float(last["close"]), 8)))

        if not self.is_eligible(regime):
            return self._hold(symbol, self.code, regime, price, f"Mean reversion disabled in {regime.value} regime")

        pct_b = float(last["bb_pct_b"])
        rsi_val = float(last["rsi_14"])
        atr_val = float(last["atr_14"])
        bb_upper = float(last["bb_upper"])
        ema_200 = float(last["ema_200"]) if pd.notna(last.get("ema_200")) else None

        indicators = {"bb_pct_b": round(pct_b, 4), "rsi_14": round(rsi_val, 2), "atr_14": round(atr_val, 4)}
        prob = ml_prob_positive if ml_prob_positive is not None else 0.60

        if ema_200 is not None and float(price) < ema_200:
            return self._hold(symbol, self.code, regime, price, "Macro filter: price below EMA200", indicators)

        if atr_val <= 0 or pct_b > 0.15 or rsi_val > 35.0 or prob < 0.55:
            return self._hold(symbol, self.code, regime, price, "Mean reversion oversold criteria not met", indicators)

        sl = price - Decimal("1.5") * Decimal(str(round(atr_val, 8)))
        tp = max(Decimal(str(round(bb_upper, 8))), price + Decimal("3.2") * Decimal(str(round(atr_val, 8))))
        expected_net = ((tp - price) / price) - estimated_cost_pct
        downside_risk = (price - sl) / price

        if expected_net <= Decimal("0.002"):
            return self._hold(symbol, self.code, regime, price, "Expected net return below safety margin", indicators)

        return StrategyDecision(
            symbol=symbol,
            signal=SignalType.BUY,
            strategy_code=self.code,
            market_regime=regime,
            confidence=Decimal(str(round(min(0.90, 0.5 + 0.3 * prob), 4))),
            expected_net_return=expected_net.quantize(Decimal("0.000001")),
            estimated_downside_risk=downside_risk.quantize(Decimal("0.000001")),
            entry_price=price,
            stop_loss_price=sl.quantize(Decimal("0.00000001")),
            take_profit_price=tp.quantize(Decimal("0.00000001")),
            indicators=indicators,
            explanation=f"Mean Reversion BUY: BB %B={pct_b:.2f}, RSI={rsi_val:.1f} in sideways regime",
        )


class BreakoutStrategy(BaseStrategy):
    """Strategy C: Consolidation breakout with volume expansion confirmation."""

    code = "breakout"
    allowed_regimes = {MarketRegime.SIDEWAYS, MarketRegime.WEAK_BULL, MarketRegime.STRONG_BULL}

    def evaluate(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: MarketRegime,
        ml_prob_positive: float | None = None,
        estimated_cost_pct: Decimal = Decimal("0.0025"),
    ) -> StrategyDecision:
        last = df.iloc[-1]
        price = Decimal(str(round(float(last["close"]), 8)))

        if not self.is_eligible(regime):
            return self._hold(symbol, self.code, regime, price, f"Breakout disabled in {regime.value}")

        resistance = float(last.get("resistance_50", 0.0) or 0.0)
        vol_z = float(last.get("volume_zscore_20", 0.0) or 0.0)
        atr_val = float(last["atr_14"])
        macd_hist = float(last["macd_hist"])
        ema_200 = float(last["ema_200"]) if pd.notna(last.get("ema_200")) else None

        indicators = {"resistance_50": round(resistance, 4), "volume_zscore_20": round(vol_z, 2), "macd_hist": round(macd_hist, 4)}
        if ema_200 is not None and float(price) < ema_200:
            return self._hold(symbol, self.code, regime, price, "Macro filter: price below EMA200", indicators)
        if atr_val <= 0 or resistance <= 0 or float(price) <= resistance or vol_z < 1.5 or macd_hist <= 0:
            return self._hold(symbol, self.code, regime, price, "Breakout + volume expansion not confirmed", indicators)

        sl = price - Decimal("1.8") * Decimal(str(round(atr_val, 8)))
        tp = price + Decimal("4.0") * Decimal(str(round(atr_val, 8)))
        expected_net = ((tp - price) / price) - estimated_cost_pct
        downside_risk = (price - sl) / price

        if expected_net <= Decimal("0.002"):
            return self._hold(symbol, self.code, regime, price, "Net return insufficient after costs", indicators)

        return StrategyDecision(
            symbol=symbol,
            signal=SignalType.BUY,
            strategy_code=self.code,
            market_regime=regime,
            confidence=Decimal("0.75"),
            expected_net_return=expected_net.quantize(Decimal("0.000001")),
            estimated_downside_risk=downside_risk.quantize(Decimal("0.000001")),
            entry_price=price,
            stop_loss_price=sl.quantize(Decimal("0.00000001")),
            take_profit_price=tp.quantize(Decimal("0.00000001")),
            indicators=indicators,
            explanation=f"Breakout BUY above resistance {resistance:.2f} with volume z-score {vol_z:.2f}",
        )


class AiSwingStrategy(BaseStrategy):
    """Strategy D: Multi-timeframe swing trading (1h/4h/1d alignment)."""

    code = "ai_swing"
    allowed_regimes = {MarketRegime.STRONG_BULL, MarketRegime.WEAK_BULL}

    def evaluate(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: MarketRegime,
        ml_prob_positive: float | None = None,
        estimated_cost_pct: Decimal = Decimal("0.0025"),
    ) -> StrategyDecision:
        last = df.iloc[-1]
        price = Decimal(str(round(float(last["close"]), 8)))

        if not self.is_eligible(regime):
            return self._hold(symbol, self.code, regime, price, f"Swing disabled in {regime.value}")

        ema50 = float(last["ema_50"])
        ema200 = float(last["ema_200"]) if pd.notna(last.get("ema_200")) else ema50
        atr_val = float(last["atr_14"])
        rsi_val = float(last["rsi_14"])
        prob = ml_prob_positive if ml_prob_positive is not None else 0.62

        indicators = {"ema_50": round(ema50, 4), "ema_200": round(ema200, 4), "rsi_14": round(rsi_val, 2)}
        if atr_val <= 0 or float(price) <= ema50 or ema50 <= ema200 or rsi_val > 68.0 or prob < 0.58:
            return self._hold(symbol, self.code, regime, price, "Swing macro alignment not met", indicators)

        sl = price - Decimal("2.5") * Decimal(str(round(atr_val, 8)))
        tp = price + Decimal("5.5") * Decimal(str(round(atr_val, 8)))
        expected_net = ((tp - price) / price) - estimated_cost_pct
        downside_risk = (price - sl) / price

        return StrategyDecision(
            symbol=symbol,
            signal=SignalType.BUY,
            strategy_code=self.code,
            market_regime=regime,
            confidence=Decimal(str(round(min(0.92, 0.55 + 0.35 * prob), 4))),
            expected_net_return=expected_net.quantize(Decimal("0.000001")),
            estimated_downside_risk=downside_risk.quantize(Decimal("0.000001")),
            entry_price=price,
            stop_loss_price=sl.quantize(Decimal("0.00000001")),
            take_profit_price=tp.quantize(Decimal("0.00000001")),
            indicators=indicators,
            explanation=f"Swing BUY: Price>EMA50>EMA200, RSI={rsi_val:.1f}, ML_P+={prob:.2f}",
        )


@dataclass(frozen=True)
class StrategyStats:
    profit_factor: float
    max_drawdown_pct: float
    oos_trades: int


class AdaptiveStrategySelector:
    """Strategy E: Selects best eligible strategy without forcing trades in unfavorable regimes."""

    def __init__(self, strategies: list[BaseStrategy] | None = None) -> None:
        self.strategies = strategies or [
            TrendFollowingStrategy(),
            MeanReversionStrategy(),
            BreakoutStrategy(),
            AiSwingStrategy(),
        ]

    def select(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: MarketRegime,
        stats_by_code: dict[str, StrategyStats] | None = None,
        ml_prob_positive: float | None = None,
    ) -> StrategyDecision:
        price = Decimal(str(round(float(df.iloc[-1]["close"]), 8)))

        if regime in (MarketRegime.STRONG_BEAR, MarketRegime.ABNORMAL, MarketRegime.LOW_LIQUIDITY, MarketRegime.HIGH_VOLATILITY):
            return BaseStrategy._hold(
                symbol, "adaptive", regime, price, f"Trading paused in unfavorable regime: {regime.value}"
            )

        best_decision: StrategyDecision | None = None
        best_score = -1.0

        for strat in self.strategies:
            if not strat.is_eligible(regime):
                continue
            if stats_by_code and strat.code in stats_by_code:
                st = stats_by_code[strat.code]
                if st.oos_trades >= 20 and (st.profit_factor < 1.1 or st.max_drawdown_pct > 10.0):
                    continue

            decision = strat.evaluate(symbol, df, regime, ml_prob_positive=ml_prob_positive)
            if decision.signal == SignalType.BUY:
                score = float(decision.confidence) * float(decision.expected_net_return)
                if score > best_score:
                    best_score = score
                    best_decision = decision

        if best_decision is None:
            return BaseStrategy._hold(
                symbol, "adaptive", regime, price, "No eligible strategy produced a qualified signal"
            )

        return best_decision
