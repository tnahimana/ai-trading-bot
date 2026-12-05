"""Modular Forex trading strategies and Currency Strength Calculator for Nexus AI Trader 3.0."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence
import numpy as np
import pandas as pd

from app.forex.regime_and_sizing import ForexRegime
from app.forex.sessions_and_calendar import ForexSession

MAJOR_CURRENCIES: tuple[str, ...] = ("USD", "EUR", "GBP", "JPY", "CHF", "AUD", "CAD", "NZD")


@dataclass(frozen=True)
class ForexSignal:
    """Standardized Forex trading signal emitted by modular strategies."""

    symbol: str
    strategy: str
    side: str  # "buy" or "sell"
    confidence: float  # 0.0 - 1.0
    entry_price: float
    stop_loss: float
    take_profit: float
    regime: str
    reason: str
    metadata: Dict[str, float | str] = field(default_factory=dict)

    @property
    def risk_reward_ratio(self) -> float:
        risk = abs(self.entry_price - self.stop_loss)
        if risk <= 0:
            return 0.0
        reward = abs(self.take_profit - self.entry_price)
        return round(reward / risk, 3)


def _compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Compute EMA, RSI, ATR, Bollinger Bands, and Donchian levels on OHLCV DataFrame."""
    data = df.copy()
    close = data["close"].astype(float)
    high = data["high"].astype(float)
    low = data["low"].astype(float)

    data["ema_fast"] = close.ewm(span=9, adjust=False).mean()
    data["ema_mid"] = close.ewm(span=21, adjust=False).mean()
    data["ema_slow"] = close.ewm(span=50, adjust=False).mean()

    delta = close.diff()
    gain = delta.clip(lower=0.0).rolling(window=14, min_periods=14).mean()
    loss = (-delta.clip(upper=0.0)).rolling(window=14, min_periods=14).mean()
    rs = gain / loss.replace(0.0, np.nan)
    data["rsi"] = 100.0 - (100.0 / (1.0 + rs))
    data["rsi"] = data["rsi"].fillna(50.0)

    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    data["atr"] = tr.rolling(window=14, min_periods=1).mean()

    sma_20 = close.rolling(window=20, min_periods=20).mean()
    std_20 = close.rolling(window=20, min_periods=20).std(ddof=0)
    data["bb_mid"] = sma_20
    data["bb_upper"] = sma_20 + 2.0 * std_20
    data["bb_lower"] = sma_20 - 2.0 * std_20

    data["donchian_high"] = high.rolling(window=20, min_periods=20).max().shift(1)
    data["donchian_low"] = low.rolling(window=20, min_periods=20).min().shift(1)
    return data


class CurrencyStrengthCalculator:
    """Calculates relative strength scores (0-100) across the 8 major currencies."""

    def __init__(self, lookback_bars: int = 24) -> None:
        self.lookback_bars = max(4, lookback_bars)

    def calculate(self, pair_frames: Dict[str, pd.DataFrame]) -> Dict[str, float]:
        """Compute normalized 0-100 strength for USD, EUR, GBP, JPY, CHF, AUD, CAD, NZD."""
        raw_scores: Dict[str, List[float]] = {ccy: [] for ccy in MAJOR_CURRENCIES}

        for symbol, df in pair_frames.items():
            if df is None or len(df) < 2 or "/" not in symbol:
                continue
            base, quote = symbol.split("/", 1)
            if base not in raw_scores or quote not in raw_scores:
                continue

            closes = df["close"].astype(float)
            window = min(self.lookback_bars, len(closes) - 1)
            if window < 1:
                continue

            start_price = float(closes.iloc[-1 - window])
            end_price = float(closes.iloc[-1])
            if start_price <= 0:
                continue

            pct_return = (end_price - start_price) / start_price
            raw_scores[base].append(pct_return)
            raw_scores[quote].append(-pct_return)

        avg_scores: Dict[str, float] = {}
        for ccy, values in raw_scores.items():
            avg_scores[ccy] = float(np.mean(values)) if values else 0.0

        vals = list(avg_scores.values())
        min_v = min(vals) if vals else 0.0
        max_v = max(vals) if vals else 0.0
        span = max_v - min_v

        normalized: Dict[str, float] = {}
        for ccy, val in avg_scores.items():
            if span <= 1e-12:
                normalized[ccy] = 50.0
            else:
                normalized[ccy] = round(((val - min_v) / span) * 100.0, 2)
        return normalized

    @staticmethod
    def pair_bias(symbol: str, strengths: Dict[str, float]) -> float:
        """Return base minus quote strength (-100 to +100)."""
        if "/" not in symbol:
            return 0.0
        base, quote = symbol.split("/", 1)
        return round(strengths.get(base, 50.0) - strengths.get(quote, 50.0), 2)


class BaseForexStrategy:
    """Base interface for all modular Forex strategies."""

    name: str = "base"

    def generate_signal(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: ForexRegime,
        session: Optional[ForexSession] = None,
        currency_strengths: Optional[Dict[str, float]] = None,
    ) -> Optional[ForexSignal]:
        raise NotImplementedError


class FxTrendFollowingStrategy(BaseForexStrategy):
    """Dual-direction EMA alignment + momentum trend-following strategy."""

    name = "fx_trend_following"

    def generate_signal(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: ForexRegime,
        session: Optional[ForexSession] = None,
        currency_strengths: Optional[Dict[str, float]] = None,
    ) -> Optional[ForexSignal]:
        if len(df) < 55:
            return None
        if regime not in {
            ForexRegime.STRONG_BULL,
            ForexRegime.WEAK_BULL,
            ForexRegime.STRONG_BEAR,
            ForexRegime.WEAK_BEAR,
            ForexRegime.HIGH_VOLATILITY,
        }:
            return None

        ind = _compute_indicators(df)
        last = ind.iloc[-1]
        atr = float(last["atr"])
        price = float(last["close"])
        if atr <= 0 or price <= 0:
            return None

        if (
            last["ema_fast"] > last["ema_mid"] > last["ema_slow"]
            and price > last["ema_fast"]
            and 50.0 <= last["rsi"] <= 72.0
        ):
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="buy",
                confidence=0.74,
                entry_price=price,
                stop_loss=round(price - 1.5 * atr, 5),
                take_profit=round(price + 3.0 * atr, 5),
                regime=regime.value,
                reason="Bullish EMA 9>21>50 alignment with healthy RSI momentum",
                metadata={"atr": round(atr, 5), "rsi": round(float(last["rsi"]), 2)},
            )

        if (
            last["ema_fast"] < last["ema_mid"] < last["ema_slow"]
            and price < last["ema_fast"]
            and 28.0 <= last["rsi"] <= 50.0
        ):
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="sell",
                confidence=0.74,
                entry_price=price,
                stop_loss=round(price + 1.5 * atr, 5),
                take_profit=round(price - 3.0 * atr, 5),
                regime=regime.value,
                reason="Bearish EMA 9<21<50 alignment with downward RSI momentum",
                metadata={"atr": round(atr, 5), "rsi": round(float(last["rsi"]), 2)},
            )
        return None


class FxPullbackStrategy(BaseForexStrategy):
    """Pullback entry into EMA21 inside an established macro trend."""

    name = "fx_pullback"

    def generate_signal(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: ForexRegime,
        session: Optional[ForexSession] = None,
        currency_strengths: Optional[Dict[str, float]] = None,
    ) -> Optional[ForexSignal]:
        if len(df) < 55:
            return None
        if regime not in {
            ForexRegime.STRONG_BULL,
            ForexRegime.WEAK_BULL,
            ForexRegime.STRONG_BEAR,
            ForexRegime.WEAK_BEAR,
        }:
            return None

        ind = _compute_indicators(df)
        prev = ind.iloc[-2]
        last = ind.iloc[-1]
        atr = float(last["atr"])
        price = float(last["close"])
        if atr <= 0:
            return None

        # Bullish pullback: uptrend EMA21 > EMA50, prior bar dipped near/below EMA21, current closes above EMA21
        if (
            last["ema_mid"] > last["ema_slow"]
            and prev["low"] <= prev["ema_mid"] * 1.001
            and price > last["ema_mid"]
            and last["rsi"] < 65.0
        ):
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="buy",
                confidence=0.72,
                entry_price=price,
                stop_loss=round(min(float(prev["low"]), price - 1.3 * atr), 5),
                take_profit=round(price + 2.6 * atr, 5),
                regime=regime.value,
                reason="Bullish pullback bounce off EMA21 in uptrend",
            )

        # Bearish pullback: downtrend EMA21 < EMA50, prior bar rallied to EMA21, current closes below EMA21
        if (
            last["ema_mid"] < last["ema_slow"]
            and prev["high"] >= prev["ema_mid"] * 0.999
            and price < last["ema_mid"]
            and last["rsi"] > 35.0
        ):
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="sell",
                confidence=0.72,
                entry_price=price,
                stop_loss=round(max(float(prev["high"]), price + 1.3 * atr), 5),
                take_profit=round(price - 2.6 * atr, 5),
                regime=regime.value,
                reason="Bearish pullback rejection at EMA21 in downtrend",
            )
        return None


class FxSessionBreakoutStrategy(BaseForexStrategy):
    """London / NY / Overlap Donchian range breakout strategy."""

    name = "fx_session_breakout"

    def generate_signal(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: ForexRegime,
        session: Optional[ForexSession] = None,
        currency_strengths: Optional[Dict[str, float]] = None,
    ) -> Optional[ForexSignal]:
        if len(df) < 30:
            return None
        if session is not None and session not in {
            ForexSession.LONDON,
            ForexSession.NEW_YORK,
            ForexSession.LONDON_NY_OVERLAP,
        }:
            return None
        if regime in {ForexRegime.NEWS_DRIVEN, ForexRegime.ABNORMAL_SPREAD, ForexRegime.UNCERTAIN}:
            return None

        ind = _compute_indicators(df)
        last = ind.iloc[-1]
        atr = float(last["atr"])
        price = float(last["close"])
        d_high = last["donchian_high"]
        d_low = last["donchian_low"]
        if atr <= 0 or pd.isna(d_high) or pd.isna(d_low):
            return None

        if price > float(d_high):
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="buy",
                confidence=0.71,
                entry_price=price,
                stop_loss=round(price - 1.5 * atr, 5),
                take_profit=round(price + 3.0 * atr, 5),
                regime=regime.value,
                reason="Session upside breakout above 20-bar Donchian high",
            )
        if price < float(d_low):
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="sell",
                confidence=0.71,
                entry_price=price,
                stop_loss=round(price + 1.5 * atr, 5),
                take_profit=round(price - 3.0 * atr, 5),
                regime=regime.value,
                reason="Session downside breakout below 20-bar Donchian low",
            )
        return None


class FxMeanReversionStrategy(BaseForexStrategy):
    """Bollinger Band + RSI mean-reversion strategy for ranging FX regimes."""

    name = "fx_mean_reversion"

    def generate_signal(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: ForexRegime,
        session: Optional[ForexSession] = None,
        currency_strengths: Optional[Dict[str, float]] = None,
    ) -> Optional[ForexSignal]:
        if len(df) < 30:
            return None
        if regime not in {ForexRegime.SIDEWAYS, ForexRegime.LOW_VOLATILITY}:
            return None

        ind = _compute_indicators(df)
        last = ind.iloc[-1]
        atr = float(last["atr"])
        price = float(last["close"])
        bb_low = last["bb_lower"]
        bb_high = last["bb_upper"]
        bb_mid = last["bb_mid"]
        if atr <= 0 or pd.isna(bb_low) or pd.isna(bb_high) or pd.isna(bb_mid):
            return None

        if price <= float(bb_low) and float(last["rsi"]) <= 33.0:
            tp = max(float(bb_mid), price + 1.8 * atr)
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="buy",
                confidence=0.69,
                entry_price=price,
                stop_loss=round(price - 1.2 * atr, 5),
                take_profit=round(tp, 5),
                regime=regime.value,
                reason="Oversold mean-reversion bounce at lower Bollinger Band",
            )

        if price >= float(bb_high) and float(last["rsi"]) >= 67.0:
            tp = min(float(bb_mid), price - 1.8 * atr)
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="sell",
                confidence=0.69,
                entry_price=price,
                stop_loss=round(price + 1.2 * atr, 5),
                take_profit=round(tp, 5),
                regime=regime.value,
                reason="Overbought mean-reversion fade at upper Bollinger Band",
            )
        return None


class FxMomentumStrategy(BaseForexStrategy):
    """Short-horizon ROC + EMA crossover momentum strategy."""

    name = "fx_momentum"

    def generate_signal(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: ForexRegime,
        session: Optional[ForexSession] = None,
        currency_strengths: Optional[Dict[str, float]] = None,
    ) -> Optional[ForexSignal]:
        if len(df) < 30:
            return None
        if regime in {ForexRegime.NEWS_DRIVEN, ForexRegime.ABNORMAL_SPREAD, ForexRegime.UNCERTAIN}:
            return None

        ind = _compute_indicators(df)
        prev = ind.iloc[-2]
        last = ind.iloc[-1]
        atr = float(last["atr"])
        price = float(last["close"])
        roc = (price - float(ind["close"].iloc[-6])) / max(float(ind["close"].iloc[-6]), 1e-9)
        if atr <= 0:
            return None

        if prev["ema_fast"] <= prev["ema_mid"] and last["ema_fast"] > last["ema_mid"] and roc > 0.001:
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="buy",
                confidence=0.70,
                entry_price=price,
                stop_loss=round(price - 1.4 * atr, 5),
                take_profit=round(price + 2.8 * atr, 5),
                regime=regime.value,
                reason="Bullish EMA9/EMA21 momentum cross with positive 5-bar ROC",
            )

        if prev["ema_fast"] >= prev["ema_mid"] and last["ema_fast"] < last["ema_mid"] and roc < -0.001:
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="sell",
                confidence=0.70,
                entry_price=price,
                stop_loss=round(price + 1.4 * atr, 5),
                take_profit=round(price - 2.8 * atr, 5),
                regime=regime.value,
                reason="Bearish EMA9/EMA21 momentum cross with negative 5-bar ROC",
            )
        return None


class FxSwingStrategy(BaseForexStrategy):
    """Multi-day swing structure strategy targeting 2.5R+ moves."""

    name = "fx_swing"

    def generate_signal(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: ForexRegime,
        session: Optional[ForexSession] = None,
        currency_strengths: Optional[Dict[str, float]] = None,
    ) -> Optional[ForexSignal]:
        if len(df) < 60:
            return None
        if regime not in {
            ForexRegime.STRONG_BULL,
            ForexRegime.WEAK_BULL,
            ForexRegime.STRONG_BEAR,
            ForexRegime.WEAK_BEAR,
            ForexRegime.SIDEWAYS,
        }:
            return None

        ind = _compute_indicators(df)
        last = ind.iloc[-1]
        atr = float(last["atr"])
        price = float(last["close"])
        swing_low = float(ind["low"].iloc[-24:-1].min())
        swing_high = float(ind["high"].iloc[-24:-1].max())
        if atr <= 0:
            return None

        if last["ema_mid"] > last["ema_slow"] and price > float(ind["ema_mid"].iloc[-1]) and 45.0 <= last["rsi"] <= 62.0:
            stop = min(swing_low, price - 2.0 * atr)
            risk = max(price - stop, atr)
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="buy",
                confidence=0.73,
                entry_price=price,
                stop_loss=round(price - risk, 5),
                take_profit=round(price + 2.5 * risk, 5),
                regime=regime.value,
                reason="Higher-timeframe bullish swing structure above EMA50",
            )

        if last["ema_mid"] < last["ema_slow"] and price < float(ind["ema_mid"].iloc[-1]) and 38.0 <= last["rsi"] <= 55.0:
            stop = max(swing_high, price + 2.0 * atr)
            risk = max(stop - price, atr)
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="sell",
                confidence=0.73,
                entry_price=price,
                stop_loss=round(price + risk, 5),
                take_profit=round(price - 2.5 * risk, 5),
                regime=regime.value,
                reason="Higher-timeframe bearish swing structure below EMA50",
            )
        return None


class FxCurrencyStrengthStrategy(BaseForexStrategy):
    """Pairs strongest currency against weakest currency when divergence >= 35 points."""

    name = "fx_currency_strength"

    def __init__(self, min_divergence: float = 35.0) -> None:
        self.min_divergence = min_divergence

    def generate_signal(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: ForexRegime,
        session: Optional[ForexSession] = None,
        currency_strengths: Optional[Dict[str, float]] = None,
    ) -> Optional[ForexSignal]:
        if len(df) < 20 or not currency_strengths:
            return None
        if regime in {ForexRegime.NEWS_DRIVEN, ForexRegime.ABNORMAL_SPREAD, ForexRegime.UNCERTAIN}:
            return None

        bias = CurrencyStrengthCalculator.pair_bias(symbol, currency_strengths)
        if abs(bias) < self.min_divergence:
            return None

        ind = _compute_indicators(df)
        last = ind.iloc[-1]
        atr = float(last["atr"])
        price = float(last["close"])
        if atr <= 0:
            return None

        confidence = round(min(0.88, 0.65 + (abs(bias) - self.min_divergence) / 200.0), 3)
        if bias >= self.min_divergence:
            return ForexSignal(
                symbol=symbol,
                strategy=self.name,
                side="buy",
                confidence=confidence,
                entry_price=price,
                stop_loss=round(price - 1.5 * atr, 5),
                take_profit=round(price + 3.0 * atr, 5),
                regime=regime.value,
                reason=f"Strong base vs weak quote currency divergence (+{bias:.1f})",
                metadata={"strength_divergence": bias},
            )

        return ForexSignal(
            symbol=symbol,
            strategy=self.name,
            side="sell",
            confidence=confidence,
            entry_price=price,
            stop_loss=round(price + 1.5 * atr, 5),
            take_profit=round(price - 3.0 * atr, 5),
            regime=regime.value,
            reason=f"Weak base vs strong quote currency divergence ({bias:.1f})",
            metadata={"strength_divergence": bias},
        )


def build_default_forex_strategies() -> Sequence[BaseForexStrategy]:
    """Return all 7 modular Forex strategies."""
    return (
        FxTrendFollowingStrategy(),
        FxPullbackStrategy(),
        FxSessionBreakoutStrategy(),
        FxMeanReversionStrategy(),
        FxMomentumStrategy(),
        FxSwingStrategy(),
        FxCurrencyStrengthStrategy(),
    )
