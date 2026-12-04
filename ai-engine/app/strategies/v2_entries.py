from decimal import Decimal
import pandas as pd

from app.regimes.classifier import MarketRegime
from app.strategies.base import BaseStrategy, SignalType, StrategyDecision


class IntelligentPullbackStrategy(BaseStrategy):
    """Strategy B: Buys temporary retracements to EMA21/EMA50 inside confirmed bullish trends."""

    code = "pullback"
    allowed_regimes = {MarketRegime.STRONG_BULL, MarketRegime.WEAK_BULL}

    def evaluate(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: MarketRegime,
        ml_prob_positive: float = 0.55,
        estimated_cost_pct: Decimal = Decimal("0.0025"),
    ) -> StrategyDecision:
        if df.empty or len(df) < 60:
            return self._hold(symbol, self.code, regime, Decimal("0"), "Insufficient history for pullback strategy.")
        close_px = Decimal(str(round(float(df.iloc[-1]["close"]), 8)))
        if regime not in (MarketRegime.STRONG_BULL, MarketRegime.WEAK_BULL):
            return self._hold(symbol, self.code, regime, close_px, f"Pullback disabled in {regime.value} regime.")

        last = df.iloc[-1]
        prev = df.iloc[-2]
        close = Decimal(str(round(float(last["close"]), 8)))
        open_px = float(last["open"])
        low_px = float(last["low"])
        atr = Decimal(str(round(float(last.get("atr_14", 0) or 0), 8)))
        ema21 = float(last.get("ema_21", float(close)) or float(close))
        ema50 = float(last.get("ema_50", float(close)) or float(close))
        ema200 = float(last.get("ema_200", ema50) if pd.notna(last.get("ema_200")) else ema50)
        rsi = float(last.get("rsi_14", 50.0) or 50.0)
        prev_rsi = float(prev.get("rsi_14", 50.0) or 50.0)
        adx = float(last.get("adx_14", 0.0) or 0.0)
        vol = float(last.get("volume", 0.0) or 0.0)
        vol_sma = float(df["volume"].tail(20).mean()) if len(df) >= 20 else vol

        if atr <= Decimal("0"):
            return self._hold(symbol, self.code, regime, close, "Invalid ATR for pullback sizing.")

        macro_bull = float(close) > ema200 and ema21 > ema50
        near_ema = low_px <= ema21 * 1.006 or low_px <= ema50 * 1.008
        rsi_recovery = 36.0 <= rsi <= 58.0 and rsi > prev_rsi
        bullish_candle = float(close) > open_px
        vol_ok = vol >= vol_sma * 0.9

        if macro_bull and near_ema and rsi_recovery and bullish_candle and vol_ok and adx >= 18.0:
            sl = (close - Decimal("1.8") * atr).quantize(Decimal("0.00000001"))
            tp = (close + Decimal("4.0") * atr).quantize(Decimal("0.00000001"))
            conf = Decimal(str(round(min(0.90, max(0.55, 0.50 * ml_prob_positive + 0.35)), 6)))
            return StrategyDecision(
                symbol=symbol,
                strategy_code=self.code,
                signal=SignalType.BUY,
                confidence=conf,
                expected_net_return=Decimal("0.025"),
                estimated_downside_risk=Decimal("0.012"),
                entry_price=close,
                stop_loss_price=sl,
                take_profit_price=tp,
                market_regime=regime,
                indicators={"rsi_14": round(rsi, 2), "adx_14": round(adx, 2), "ema_21": round(ema21, 4)},
                explanation="Bullish pullback to EMA21/EMA50 with RSI & candle recovery.",
            )

        return self._hold(symbol, self.code, regime, close, "No qualified pullback setup.")


class RelativeStrengthMomentumStrategy(BaseStrategy):
    """Strategy E: Enters assets outperforming BTC/market without chasing extreme RSI peaks."""

    code = "relative_strength"
    allowed_regimes = {MarketRegime.STRONG_BULL, MarketRegime.WEAK_BULL, MarketRegime.SIDEWAYS}

    def evaluate(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: MarketRegime,
        ml_prob_positive: float = 0.55,
        estimated_cost_pct: Decimal = Decimal("0.0025"),
        benchmark_return_10: float = 0.0,
    ) -> StrategyDecision:
        if df.empty or len(df) < 60:
            return self._hold(symbol, self.code, regime, Decimal("0"), "Insufficient history for relative strength.")
        close_px = Decimal(str(round(float(df.iloc[-1]["close"]), 8)))
        if regime in (MarketRegime.STRONG_BEAR, MarketRegime.LOW_LIQUIDITY, MarketRegime.ABNORMAL):
            return self._hold(symbol, self.code, regime, close_px, f"Relative strength suspended in {regime.value}.")

        last = df.iloc[-1]
        close = Decimal(str(round(float(last["close"]), 8)))
        atr = Decimal(str(round(float(last.get("atr_14", 0) or 0), 8)))
        rsi = float(last.get("rsi_14", 50.0) or 50.0)
        adx = float(last.get("adx_14", 0.0) or 0.0)
        macd_hist = float(last.get("macd_hist", 0.0) or 0.0)
        ema50 = float(last.get("ema_50", float(close)) or float(close))

        ret_10 = (float(close) / float(df["close"].iloc[-11]) - 1.0) if len(df) >= 11 else 0.0
        rel_strength = ret_10 - benchmark_return_10

        if (
            atr > Decimal("0")
            and float(close) > ema50
            and rel_strength > 0.008
            and 50.0 <= rsi <= 70.0
            and macd_hist > 0.0
            and adx >= 20.0
        ):
            sl = (close - Decimal("2.0") * atr).quantize(Decimal("0.00000001"))
            tp = (close + Decimal("4.5") * atr).quantize(Decimal("0.00000001"))
            conf = Decimal(str(round(min(0.88, max(0.55, 0.50 * ml_prob_positive + 0.30)), 6)))
            return StrategyDecision(
                symbol=symbol,
                strategy_code=self.code,
                signal=SignalType.BUY,
                confidence=conf,
                expected_net_return=Decimal("0.028"),
                estimated_downside_risk=Decimal("0.013"),
                entry_price=close,
                stop_loss_price=sl,
                take_profit_price=tp,
                market_regime=regime,
                indicators={"rel_strength_10": round(rel_strength, 4), "rsi_14": round(rsi, 2), "adx_14": round(adx, 2)},
                explanation=f"Sustained relative strength (+{rel_strength * 100:.2f}% vs BTC) without RSI exhaustion.",
            )

        return self._hold(symbol, self.code, regime, close, "Insufficient relative strength or momentum.")
