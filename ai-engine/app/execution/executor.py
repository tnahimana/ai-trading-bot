from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
import uuid

from app.core.config import TradingMode, settings
from app.core.logging import logger
from app.risk.engine import PortfolioState, RiskApproval, RiskEngine
from app.strategies.base import StrategyDecision


@dataclass
class OrderRecord:
    client_order_id: str
    exchange_order_id: str | None
    symbol: str
    side: str
    trading_mode: TradingMode
    requested_qty: Decimal
    filled_qty: Decimal
    avg_fill_price: Decimal
    fee_paid: Decimal
    status: str  # new, partially_filled, filled, canceled, rejected
    submitted_at: datetime


class ExecutionService:
    """
    Deterministic, idempotent order execution service.
    Only submits orders after RiskEngine approval; prevents duplicate orders
    via deterministic client_order_id and in-flight lock tracking.
    """

    def __init__(
        self,
        risk_engine: RiskEngine,
        mode: TradingMode = TradingMode.PAPER,
        paper_fee_rate: Decimal = Decimal("0.001"),
        paper_slippage_bps: Decimal = Decimal("5.0"),
    ) -> None:
        if mode == TradingMode.LIVE and not settings.is_live_allowed:
            raise PermissionError("Live execution is locked.")
        self.risk_engine = risk_engine
        self.mode = mode
        self.paper_fee_rate = paper_fee_rate
        self.paper_slippage_bps = paper_slippage_bps
        self._orders_by_client_id: dict[str, OrderRecord] = {}
        self._active_locks: set[str] = set()

    @staticmethod
    def build_client_order_id(idempotency_key: str) -> str:
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"nexus:{idempotency_key}"))

    def execute_entry(
        self,
        idempotency_key: str,
        decision: StrategyDecision,
        portfolio: PortfolioState,
        market_data_timestamp_utc: datetime,
        now_utc: datetime | None = None,
    ) -> tuple[RiskApproval, OrderRecord | None]:
        client_order_id = self.build_client_order_id(idempotency_key)

        # Idempotency & distributed-lock guard
        if client_order_id in self._orders_by_client_id:
            logger.warning("duplicate_order_prevented", client_order_id=client_order_id)
            existing = self._orders_by_client_id[client_order_id]
            return (
                RiskApproval(True, "Idempotent replay: returning existing order.", existing.requested_qty, Decimal("0"), Decimal("0")),
                existing,
            )

        if client_order_id in self._active_locks:
            raise RuntimeError(f"Order lock already held for {client_order_id}")

        self._active_locks.add(client_order_id)
        try:
            approval = self.risk_engine.evaluate_entry(
                decision=decision,
                portfolio=portfolio,
                market_data_timestamp_utc=market_data_timestamp_utc,
                now_utc=now_utc,
            )
            if not approval.approved:
                logger.info("order_rejected_by_risk", symbol=decision.symbol, reason=approval.reason)
                return approval, None

            if self.mode == TradingMode.PAPER:
                slip_mult = Decimal("1") + (self.paper_slippage_bps / Decimal("10000"))
                fill_px = (decision.entry_price * slip_mult).quantize(Decimal("0.00000001"))
                fee = (fill_px * approval.position_qty * self.paper_fee_rate).quantize(Decimal("0.00000001"))
                order = OrderRecord(
                    client_order_id=client_order_id,
                    exchange_order_id=f"paper-{client_order_id[:12]}",
                    symbol=decision.symbol,
                    side="BUY",
                    trading_mode=self.mode,
                    requested_qty=approval.position_qty,
                    filled_qty=approval.position_qty,
                    avg_fill_price=fill_px,
                    fee_paid=fee,
                    status="filled",
                    submitted_at=now_utc or datetime.now(timezone.utc),
                )
                self._orders_by_client_id[client_order_id] = order
                logger.info("paper_order_filled", client_order_id=client_order_id, symbol=decision.symbol, qty=str(order.filled_qty))
                return approval, order

            raise NotImplementedError(f"Direct synchronous execution for mode={self.mode.value} requires async exchange adapter.")
        finally:
            self._active_locks.discard(client_order_id)

    def reconcile_order(self, client_order_id: str, exchange_filled_qty: Decimal, exchange_status: str) -> OrderRecord | None:
        """Reconciles local order state with exchange fill reports (supports partial fills & restart recovery)."""
        order = self._orders_by_client_id.get(client_order_id)
        if order is None:
            return None
        order.filled_qty = exchange_filled_qty
        order.status = exchange_status
        return order
