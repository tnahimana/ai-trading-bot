"""AutonomousAlphaExecutionService: atomic reservation, expiration recheck, idempotency, reconciliation, and live-lock."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import threading
from typing import Dict, Optional

from app.brokers.adapters import BrokerAdapter, BrokerOrderRequest, BrokerOrderResult, MarketType
from app.nexus_alpha.schemas import NexusAlphaConfig, NexusAlphaDecision, SupportedAction


@dataclass(frozen=True)
class ExecutionOutcome:
    executed: bool
    status: str  # filled | rejected | suspended_451 | expired | live_blocked | observation_only
    client_order_id: str
    broker_order_id: str
    filled_qty: Decimal
    avg_fill_price: Decimal
    commission: Decimal
    message: str


class AutonomousAlphaExecutionService:
    """Executes only validated, risk-approved, non-expired paper/demo proposals."""

    def __init__(self, config: Optional[NexusAlphaConfig] = None) -> None:
        self.config = config or NexusAlphaConfig()
        self._lock = threading.Lock()
        self._reserved_capital: Dict[str, Decimal] = {}
        self._submitted_keys: Dict[str, ExecutionOutcome] = {}
        self.suspended_brokers: set[str] = set()

    def available_capital(self, market: MarketType, total_balance: Decimal) -> Decimal:
        with self._lock:
            reserved = sum(
                amt for key, amt in self._reserved_capital.items() if key.startswith(f"{market.value}:")
            )
            return max(Decimal("0"), total_balance - reserved)

    @staticmethod
    def build_client_order_id(decision: NexusAlphaDecision) -> str:
        raw = f"{decision.decision_id}:{decision.instrument}:{decision.strategy_identifier}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]

    def execute_decision(
        self,
        decision: NexusAlphaDecision,
        adapter: BrokerAdapter,
        available_balance_usd: Decimal,
        quote_to_usd_rate: Decimal = Decimal("1.0"),
        now_utc: Optional[datetime] = None,
        is_live_broker: bool = False,
    ) -> ExecutionOutcome:
        now = now_utc or datetime.now(timezone.utc)
        c_oid = self.build_client_order_id(decision)

        if decision.broker in self.suspended_brokers:
            return ExecutionOutcome(False, "suspended_451", c_oid, "", Decimal("0"), Decimal("0"), Decimal("0"), f"Broker {decision.broker} suspended after HTTP 451")

        if is_live_broker or self.config.global_live_trading_enabled:
            if not (self.config.global_live_trading_enabled and (
                (decision.market_type == MarketType.FOREX and self.config.forex_live_trading_enabled)
                or (decision.market_type == MarketType.CRYPTO and self.config.crypto_live_trading_enabled)
            )):
                return ExecutionOutcome(False, "live_blocked", c_oid, "", Decimal("0"), Decimal("0"), Decimal("0"), "Blocked: real-money trading is disabled")

        if self.config.mode == "observation" or not self.config.auto_execution:
            return ExecutionOutcome(False, "observation_only", c_oid, "", Decimal("0"), Decimal("0"), Decimal("0"), "Observation mode: no order submitted")

        if decision.trading_direction in {SupportedAction.WAIT, SupportedAction.HOLD, SupportedAction.REJECT}:
            return ExecutionOutcome(False, "rejected", c_oid, "", Decimal("0"), Decimal("0"), Decimal("0"), decision.decision_explanation)

        if not decision.risk_approved or decision.position_size_proposal <= Decimal("0"):
            return ExecutionOutcome(False, "rejected", c_oid, "", Decimal("0"), Decimal("0"), Decimal("0"), "Decision lacks deterministic risk approval")

        if decision.is_expired(now):
            return ExecutionOutcome(False, "expired", c_oid, "", Decimal("0"), Decimal("0"), Decimal("0"), "Signal expired prior to execution")

        # Reconcile existing order before ever submitting again
        existing = adapter.reconcile_order(c_oid)
        if existing is not None:
            return ExecutionOutcome(
                existing.status == "filled",
                existing.status,
                c_oid,
                existing.broker_order_id,
                existing.filled_qty,
                existing.avg_fill_price,
                existing.commission,
                "Reconciled existing idempotent order",
            )

        required_usd = (decision.position_size_proposal * decision.proposed_entry_price * quote_to_usd_rate).quantize(Decimal("0.01"))
        res_key = f"{decision.market_type.value}:{c_oid}"

        with self._lock:
            if c_oid in self._submitted_keys:
                return self._submitted_keys[c_oid]
            currently_reserved = sum(
                amt for k, amt in self._reserved_capital.items() if k.startswith(f"{decision.market_type.value}:")
            )
            if (available_balance_usd - currently_reserved) < required_usd:
                return ExecutionOutcome(False, "rejected", c_oid, "", Decimal("0"), Decimal("0"), Decimal("0"), "Insufficient atomic capital reservation")
            self._reserved_capital[res_key] = required_usd

        side = "BUY" if decision.trading_direction in {SupportedAction.BUY, SupportedAction.OPEN_LONG} else "SELL"
        req = BrokerOrderRequest(
            client_order_id=c_oid,
            symbol=decision.instrument,
            side=side,
            order_type="MARKET",
            quantity=decision.position_size_proposal,
            stop_loss=decision.proposed_stop_loss,
            take_profit=decision.proposed_take_profit,
        )

        try:
            res: BrokerOrderResult = adapter.submit_order(req)
        except Exception as exc:
            msg = str(exc)
            if "451" in msg:
                self.suspended_brokers.add(decision.broker)
                with self._lock:
                    self._reserved_capital.pop(res_key, None)
                return ExecutionOutcome(False, "suspended_451", c_oid, "", Decimal("0"), Decimal("0"), Decimal("0"), "HTTP 451 legal/geo restriction: integration suspended")
            reconciled = adapter.reconcile_order(c_oid)
            if reconciled is not None:
                return ExecutionOutcome(
                    reconciled.status == "filled",
                    reconciled.status,
                    c_oid,
                    reconciled.broker_order_id,
                    reconciled.filled_qty,
                    reconciled.avg_fill_price,
                    reconciled.commission,
                    "Recovered order state via broker reconciliation",
                )
            with self._lock:
                self._reserved_capital.pop(res_key, None)
            return ExecutionOutcome(False, "rejected", c_oid, "", Decimal("0"), Decimal("0"), Decimal("0"), f"Broker submission error: {msg}")

        outcome = ExecutionOutcome(
            executed=res.status == "filled",
            status=res.status,
            client_order_id=c_oid,
            broker_order_id=res.broker_order_id,
            filled_qty=res.filled_qty,
            avg_fill_price=res.avg_fill_price,
            commission=res.commission,
            message=res.message,
        )
        with self._lock:
            self._submitted_keys[c_oid] = outcome
            if not outcome.executed:
                self._reserved_capital.pop(res_key, None)
        return outcome
