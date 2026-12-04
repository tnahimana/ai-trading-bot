import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
import pandas as pd

from app.exchange.filters import ExchangeFilterValidator
from app.initiation.scoring import RejectionCode


class EntryState(str, Enum):
    DISCOVERED = "DISCOVERED"
    ANALYZING = "ANALYZING"
    WATCHLIST = "WATCHLIST"
    WAITING_FOR_CONFIRMATION = "WAITING_FOR_CONFIRMATION"
    READY_TO_ENTER = "READY_TO_ENTER"
    RISK_APPROVED = "RISK_APPROVED"
    ORDER_SUBMITTED = "ORDER_SUBMITTED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class TimingEvaluation:
    state: EntryState
    timing_quality: float
    ready: bool
    rejection_code: RejectionCode | None
    reason: str
    expires_at: datetime


class EntryTimingEngine:
    """Evaluates whether an opportunity is at an appropriate execution moment and prevents peak-chasing."""

    def __init__(self, max_ema21_extension_pct: float = 0.035, max_spread_bps: float = 25.0, signal_ttl_seconds: int = 180) -> None:
        self.max_ema21_extension_pct = max_ema21_extension_pct
        self.max_spread_bps = max_spread_bps
        self.signal_ttl_seconds = signal_ttl_seconds

    def evaluate(
        self,
        df_ind: pd.DataFrame,
        spread_bps: float = 5.0,
        depth_usdt: float = 100_000.0,
        is_breakout: bool = False,
        now_utc: datetime | None = None,
    ) -> TimingEvaluation:
        now = now_utc or datetime.now(timezone.utc)
        exp = now + timedelta(seconds=self.signal_ttl_seconds)

        if spread_bps > self.max_spread_bps:
            return TimingEvaluation(EntryState.REJECTED, 0.0, False, RejectionCode.HIGH_SPREAD, f"Spread {spread_bps:.1f} bps exceeds limit.", exp)
        if depth_usdt < 10_000.0:
            return TimingEvaluation(EntryState.REJECTED, 0.0, False, RejectionCode.LOW_LIQUIDITY, "Insufficient orderbook depth.", exp)
        if df_ind.empty or len(df_ind) < 25:
            return TimingEvaluation(EntryState.REJECTED, 0.0, False, RejectionCode.STALE_MARKET_DATA, "Insufficient candles for timing.", exp)

        last = df_ind.iloc[-1]
        close = float(last["close"])
        open_px = float(last["open"])
        ema21 = float(last.get("ema_21", close) or close)
        atr = float(last.get("atr_14", 0.0) or 0.0)

        extension = (close - ema21) / ema21 if ema21 > 0 else 0.0
        candle_body = abs(close - open_px)

        # Reject buying extended temporary peaks unless confirmed breakout
        if extension > self.max_ema21_extension_pct and not is_breakout:
            return TimingEvaluation(
                EntryState.WAITING_FOR_CONFIRMATION,
                0.35,
                False,
                None,
                f"Price extended +{extension * 100:.2f}% above EMA21; waiting for pullback.",
                exp,
            )

        if atr > 0 and candle_body > 2.5 * atr and not is_breakout:
            return TimingEvaluation(
                EntryState.WAITING_FOR_CONFIRMATION,
                0.40,
                False,
                None,
                "Candle expansion > 2.5x ATR; avoiding exhaustion chase.",
                exp,
            )

        quality = max(0.5, min(1.0, 1.0 - max(0.0, extension) * 10.0))
        return TimingEvaluation(EntryState.READY_TO_ENTER, round(quality, 3), True, None, "Entry timing optimal.", exp)

    @staticmethod
    def is_expired(expires_at: datetime, now_utc: datetime | None = None) -> bool:
        now = now_utc or datetime.now(timezone.utc)
        exp = expires_at.replace(tzinfo=timezone.utc) if expires_at.tzinfo is None else expires_at
        return now >= exp


class CapitalAllocationEngine:
    """Atomic capital reservation preventing concurrent workers from overspending available balance."""

    def __init__(self, available_balance_usdt: Decimal, max_total_exposure_usdt: Decimal) -> None:
        self._available = available_balance_usdt
        self._max_exposure = max_total_exposure_usdt
        self._reserved: dict[str, Decimal] = {}
        self._lock = asyncio.Lock()

    async def reserve(self, signal_id: str, notional_usdt: Decimal) -> bool:
        async with self._lock:
            if notional_usdt <= Decimal("0"):
                return False
            total_reserved = sum(self._reserved.values(), Decimal("0"))
            if notional_usdt > self._available or (total_reserved + notional_usdt) > self._max_exposure:
                return False
            self._available -= notional_usdt
            self._reserved[signal_id] = notional_usdt
            return True

    async def release(self, signal_id: str) -> None:
        async with self._lock:
            amt = self._reserved.pop(signal_id, Decimal("0"))
            self._available += amt

    @property
    def available_balance(self) -> Decimal:
        return self._available


@dataclass(frozen=True)
class OrderExecutionPlan:
    order_type: str
    limit_price: Decimal | None
    quantity: Decimal
    approved: bool
    reason: str


class OrderExecutionEngine:
    """Selects Market vs Limit execution, enforces precision/min-notional, and reconciles client IDs."""

    def __init__(self, filter_validator: ExchangeFilterValidator | None = None) -> None:
        self.filter_validator = filter_validator
        self._submitted_orders: dict[str, str] = {}

    def plan_order(
        self,
        symbol: str,
        entry_price: Decimal,
        quantity: Decimal,
        spread_bps: Decimal,
        urgent: bool = True,
    ) -> OrderExecutionPlan:
        qty = quantity.quantize(Decimal("0.00000001"))
        if self.filter_validator is not None and self.filter_validator.get(symbol) is not None:
            res = self.filter_validator.validate_order(symbol, entry_price, qty)
            if not res.is_valid:
                return OrderExecutionPlan("MARKET", None, Decimal("0"), False, res.reason)
            qty = res.rounded_qty

        if not urgent and spread_bps > Decimal("12"):
            limit_px = (entry_price * Decimal("0.9995")).quantize(Decimal("0.00000001"))
            return OrderExecutionPlan("LIMIT", limit_px, qty, True, "Wide spread; using passive LIMIT.")
        return OrderExecutionPlan("MARKET", None, qty, True, "Sufficient liquidity; using MARKET.")

    def register_client_order(self, client_order_id: str, status: str) -> bool:
        if client_order_id in self._submitted_orders:
            return False  # Idempotent guard: already submitted, must reconcile before retry
        self._submitted_orders[client_order_id] = status
        return True

    def get_order_status(self, client_order_id: str) -> str | None:
        return self._submitted_orders.get(client_order_id)
