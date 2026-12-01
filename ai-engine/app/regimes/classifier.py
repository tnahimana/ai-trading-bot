from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
import pandas as pd


class MarketRegime(str, Enum):
    STRONG_BULL = "strong_bull"
    WEAK_BULL = "weak_bull"
    STRONG_BEAR = "strong_bear"
    SIDEWAYS = "sideways"
    HIGH_VOLATILITY = "high_volatility"
    LOW_LIQUIDITY = "low_liquidity"
    ABNORMAL = "abnormal"


@dataclass(frozen=True)
class RegimeAssessment:
    regime: MarketRegime
    confidence: Decimal
    volatility_score: Decimal
    trend_strength: Decimal
    reason: str


class RegimeClassifier:
    """Deterministic market regime classifier using trend, volatility, and liquidity metrics."""

    def __init__(
        self,
        max_normal_spread_bps: Decimal = Decimal("50.0"),
        min_orderbook_depth_usdt: Decimal = Decimal("10000.0"),
        high_volatility_ann: float = 1.20,
        abnormal_atr_multiple: float = 4.0,
    ) -> None:
        self.max_normal_spread_bps = max_normal_spread_bps
        self.min_orderbook_depth_usdt = min_orderbook_depth_usdt
        self.high_volatility_ann = high_volatility_ann
        self.abnormal_atr_multiple = abnormal_atr_multiple

    def classify(
        self,
        df: pd.DataFrame,
        spread_bps: Decimal = Decimal("5.0"),
        orderbook_depth_usdt: Decimal = Decimal("100000.0"),
    ) -> RegimeAssessment:
        if df.empty or len(df) < 50:
            return RegimeAssessment(
                regime=MarketRegime.ABNORMAL,
                confidence=Decimal("1.0"),
                volatility_score=Decimal("0"),
                trend_strength=Decimal("0"),
                reason="Insufficient candle history for regime classification",
            )

        last = df.iloc[-1]
        close = float(last["close"])
        atr_val = float(last.get("atr_14", 0.0) or 0.0)
        adx_val = float(last.get("adx_14", 0.0) or 0.0)
        hist_vol = float(last.get("hist_vol_20", 0.0) or 0.0)
        ema_21 = float(last.get("ema_21", close) or close)
        ema_50 = float(last.get("ema_50", close) or close)
        ema_200 = float(last.get("ema_200", ema_50) if pd.notna(last.get("ema_200")) else ema_50)

        candle_range = float(last["high"]) - float(last["low"])
        if atr_val <= 0 or close <= 0 or candle_range > self.abnormal_atr_multiple * atr_val:
            return RegimeAssessment(
                regime=MarketRegime.ABNORMAL,
                confidence=Decimal("0.95"),
                volatility_score=Decimal(str(round(hist_vol, 4))),
                trend_strength=Decimal(str(round(adx_val, 4))),
                reason="Abnormal price spike or invalid ATR detected",
            )

        if spread_bps > self.max_normal_spread_bps or orderbook_depth_usdt < self.min_orderbook_depth_usdt:
            return RegimeAssessment(
                regime=MarketRegime.LOW_LIQUIDITY,
                confidence=Decimal("0.90"),
                volatility_score=Decimal(str(round(hist_vol, 4))),
                trend_strength=Decimal(str(round(adx_val, 4))),
                reason=f"Spread {spread_bps} bps or depth {orderbook_depth_usdt} outside normal bounds",
            )

        if hist_vol >= self.high_volatility_ann:
            return RegimeAssessment(
                regime=MarketRegime.HIGH_VOLATILITY,
                confidence=Decimal("0.85"),
                volatility_score=Decimal(str(round(hist_vol, 4))),
                trend_strength=Decimal(str(round(adx_val, 4))),
                reason=f"Annualized volatility {hist_vol:.2f} exceeds threshold",
            )

        vol_dec = Decimal(str(round(hist_vol, 4)))
        adx_dec = Decimal(str(round(adx_val, 4)))

        if adx_val >= 25.0 and ema_21 > ema_50 and close > ema_200:
            return RegimeAssessment(
                regime=MarketRegime.STRONG_BULL,
                confidence=Decimal("0.85"),
                volatility_score=vol_dec,
                trend_strength=adx_dec,
                reason="Strong bullish alignment (ADX >= 25, EMA21 > EMA50, Close > EMA200)",
            )

        if adx_val >= 25.0 and ema_21 < ema_50 and close < ema_200:
            return RegimeAssessment(
                regime=MarketRegime.STRONG_BEAR,
                confidence=Decimal("0.85"),
                volatility_score=vol_dec,
                trend_strength=adx_dec,
                reason="Strong bearish alignment (ADX >= 25, EMA21 < EMA50, Close < EMA200)",
            )

        if ema_21 > ema_50 and adx_val >= 15.0:
            return RegimeAssessment(
                regime=MarketRegime.WEAK_BULL,
                confidence=Decimal("0.70"),
                volatility_score=vol_dec,
                trend_strength=adx_dec,
                reason="Moderate bullish bias (EMA21 > EMA50)",
            )

        return RegimeAssessment(
            regime=MarketRegime.SIDEWAYS,
            confidence=Decimal("0.75"),
            volatility_score=vol_dec,
            trend_strength=adx_dec,
            reason="Range-bound market with low directional ADX",
        )
