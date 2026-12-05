from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN
from enum import Enum
import pandas as pd

from app.brokers.adapters import InstrumentSpec


class ForexRegime(str, Enum):
    STRONG_BULL = "strong_bull"
    STRONG_BEAR = "strong_bear"
    WEAK_BULL = "weak_bull"
    WEAK_BEAR = "weak_bear"
    SIDEWAYS = "sideways"
    LOW_VOLATILITY = "low_volatility"
    HIGH_VOLATILITY = "high_volatility"
    NEWS_DRIVEN = "news_driven"
    ABNORMAL_SPREAD = "abnormal_spread"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True)
class ForexRegimeAssessment:
    regime: ForexRegime
    confidence: Decimal
    adx: Decimal
    atr: Decimal
    reason: str


class ForexMarketRegimeEngine:
    """10-state Forex regime classifier accounting for spreads, news events, volatility, and trend."""

    def __init__(self, max_spread_pips: Decimal = Decimal("3.0")) -> None:
        self.max_spread_pips = max_spread_pips

    def classify(
        self,
        df: pd.DataFrame,
        spread_pips: Decimal = Decimal("1.0"),
        news_window_active: bool = False,
    ) -> ForexRegimeAssessment:
        if df.empty or len(df) < 55:
            return ForexRegimeAssessment(ForexRegime.UNCERTAIN, Decimal("0.5"), Decimal("0"), Decimal("0"), "Insufficient Forex bars.")
        if spread_pips > self.max_spread_pips:
            return ForexRegimeAssessment(ForexRegime.ABNORMAL_SPREAD, Decimal("0.95"), Decimal("0"), Decimal("0"), f"Spread {spread_pips} pips exceeds {self.max_spread_pips} pips.")
        if news_window_active:
            return ForexRegimeAssessment(ForexRegime.NEWS_DRIVEN, Decimal("0.90"), Decimal("0"), Decimal("0"), "High-impact news blackout active.")

        last = df.iloc[-1]
        close = float(last["close"])
        atr = float(last.get("atr_14", 0.0) or 0.0)
        adx = float(last.get("adx_14", 0.0) or 0.0)
        ema21 = float(last.get("ema_21", close) or close)
        ema50 = float(last.get("ema_50", close) or close)
        ema200 = float(last.get("ema_200", ema50) if pd.notna(last.get("ema_200")) else ema50)
        hist_vol = float(last.get("hist_vol_20", 0.0) or 0.0)

        adx_d = Decimal(str(round(adx, 4)))
        atr_d = Decimal(str(round(atr, 6)))

        if atr <= 0 or close <= 0:
            return ForexRegimeAssessment(ForexRegime.UNCERTAIN, Decimal("0.5"), adx_d, atr_d, "Invalid ATR or close.")
        if hist_vol >= 0.25:
            return ForexRegimeAssessment(ForexRegime.HIGH_VOLATILITY, Decimal("0.85"), adx_d, atr_d, f"Elevated FX vol {hist_vol:.2f}.")
        if hist_vol <= 0.03 and adx < 14.0:
            return ForexRegimeAssessment(ForexRegime.LOW_VOLATILITY, Decimal("0.75"), adx_d, atr_d, "Compressed low-volatility FX range.")
        if adx >= 25.0 and ema21 > ema50 and close > ema200:
            return ForexRegimeAssessment(ForexRegime.STRONG_BULL, Decimal("0.85"), adx_d, atr_d, "Strong FX bullish trend.")
        if adx >= 25.0 and ema21 < ema50 and close < ema200:
            return ForexRegimeAssessment(ForexRegime.STRONG_BEAR, Decimal("0.85"), adx_d, atr_d, "Strong FX bearish trend.")
        if ema21 > ema50 and adx >= 15.0:
            return ForexRegimeAssessment(ForexRegime.WEAK_BULL, Decimal("0.70"), adx_d, atr_d, "Moderate FX bullish bias.")
        if ema21 < ema50 and adx >= 15.0:
            return ForexRegimeAssessment(ForexRegime.WEAK_BEAR, Decimal("0.70"), adx_d, atr_d, "Moderate FX bearish bias.")
        return ForexRegimeAssessment(ForexRegime.SIDEWAYS, Decimal("0.75"), adx_d, atr_d, "Ranging FX market.")


@dataclass(frozen=True)
class ForexPositionSizeResult:
    approved: bool
    units: Decimal
    lots: Decimal
    risk_budget_usd: Decimal
    pip_value_per_lot_usd: Decimal
    reason: str


class ForexPositionSizingEngine:
    """Calculates exact Forex units/lots from risk budget, pip value, conversion rate, and costs."""

    def calculate(
        self,
        spec: InstrumentSpec,
        account_equity_usd: Decimal,
        risk_pct: Decimal,
        entry_price: Decimal,
        stop_loss_price: Decimal,
        quote_to_usd_rate: Decimal = Decimal("1.0"),
        max_leverage: Decimal = Decimal("1.0"),
    ) -> ForexPositionSizeResult:
        if entry_price <= Decimal("0") or stop_loss_price <= Decimal("0") or entry_price == stop_loss_price:
            return ForexPositionSizeResult(False, Decimal("0"), Decimal("0"), Decimal("0"), Decimal("0"), "Invalid entry/SL prices.")

        risk_budget = (account_equity_usd * risk_pct).quantize(Decimal("0.0001"))
        sl_distance = abs(entry_price - stop_loss_price)
        sl_pips = sl_distance / spec.pip_size
        if sl_pips <= Decimal("0"):
            return ForexPositionSizeResult(False, Decimal("0"), Decimal("0"), risk_budget, Decimal("0"), "Zero stop distance.")

        # Pip value per 1 standard lot (100,000 units) in USD
        pip_val_quote = spec.contract_size * spec.pip_size
        if spec.quote_currency == "USD":
            pip_val_usd = pip_val_quote
        elif spec.base_currency == "USD":
            pip_val_usd = pip_val_quote / entry_price
        else:
            pip_val_usd = pip_val_quote * quote_to_usd_rate

        raw_lots = risk_budget / (sl_pips * pip_val_usd)
        # Enforce max effective leverage (1x default -> max notional <= equity * max_leverage)
        notional_per_lot_usd = spec.contract_size * (Decimal("1") if spec.base_currency == "USD" else entry_price * quote_to_usd_rate)
        max_lots_lev = (account_equity_usd * max_leverage) / max(Decimal("1"), notional_per_lot_usd)
        capped_lots = min(raw_lots, max_lots_lev)

        # Round down to qty_step without exceeding risk budget
        step = spec.qty_step if spec.qty_step > Decimal("0") else Decimal("0.01")
        lots = (capped_lots / step).to_integral_value(rounding=ROUND_DOWN) * step

        if lots < spec.min_qty:
            return ForexPositionSizeResult(False, Decimal("0"), Decimal("0"), risk_budget, pip_val_usd.quantize(Decimal("0.0001")), f"Calculated lots {lots} below broker min {spec.min_qty}.")

        units = (lots * spec.contract_size).quantize(Decimal("1"))
        return ForexPositionSizeResult(True, units, lots, risk_budget, pip_val_usd.quantize(Decimal("0.0001")), "Sized within risk budget and leverage cap.")
