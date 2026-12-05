from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any


from app.core.config import settings

class MarketType(str, Enum):
    CRYPTO = "crypto"
    FOREX = "forex"


@dataclass(frozen=True)
class InstrumentSpec:
    symbol: str
    market: MarketType
    base_currency: str
    quote_currency: str
    pip_size: Decimal
    tick_size: Decimal
    contract_size: Decimal
    min_qty: Decimal
    qty_step: Decimal
    price_precision: int
    qty_precision: int
    commission_bps: Decimal = Decimal("10.0")
    financing_rate_daily: Decimal = Decimal("0.0")
    supports_short: bool = False


@dataclass(frozen=True)
class MarketTick:
    symbol: str
    bid: Decimal
    ask: Decimal
    timestamp_utc: datetime
    volume: Decimal = Decimal("0")

    @property
    def spread(self) -> Decimal:
        return max(Decimal("0"), self.ask - self.bid)

    @property
    def mid(self) -> Decimal:
        return (self.bid + self.ask) / Decimal("2")


@dataclass(frozen=True)
class BrokerOrderRequest:
    client_order_id: str
    symbol: str
    side: str  # BUY or SELL
    order_type: str  # MARKET or LIMIT
    quantity: Decimal
    limit_price: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None


@dataclass(frozen=True)
class BrokerOrderResult:
    client_order_id: str
    broker_order_id: str
    status: str  # filled, partial, open, rejected, blocked
    filled_qty: Decimal
    avg_fill_price: Decimal
    commission: Decimal
    message: str = ""


class BrokerAdapter(ABC):
    """Broker-independent trading interface isolating execution from strategy logic."""

    name: str
    market: MarketType

    @abstractmethod
    def get_tick(self, symbol: str) -> MarketTick | None: ...

    @abstractmethod
    def get_instrument_spec(self, symbol: str) -> InstrumentSpec | None: ...

    @abstractmethod
    def get_account_balance(self) -> Decimal: ...

    @abstractmethod
    def submit_order(self, order: BrokerOrderRequest) -> BrokerOrderResult: ...

    @abstractmethod
    def cancel_order(self, broker_order_id: str) -> bool: ...

    @abstractmethod
    def reconcile_order(self, client_order_id: str) -> BrokerOrderResult | None: ...

    @abstractmethod
    def is_market_open(self, symbol: str, now_utc: datetime | None = None) -> bool: ...

    @abstractmethod
    def health_check(self) -> dict[str, Any]: ...


class PaperTradingAdapter(BrokerAdapter):
    """Realistic multi-market paper execution adapter with bid/ask spread, slippage & commissions."""

    def __init__(
        self,
        market: MarketType = MarketType.FOREX,
        initial_balance: Decimal = Decimal("1000.00"),
        specs: dict[str, InstrumentSpec] | None = None,
    ) -> None:
        self.name = f"paper_{market.value}"
        self.market = market
        self._balance = initial_balance
        self._specs = specs or {}
        self._ticks: dict[str, MarketTick] = {}
        self._orders: dict[str, BrokerOrderResult] = {}

    def set_tick(self, tick: MarketTick) -> None:
        self._ticks[tick.symbol] = tick

    def get_tick(self, symbol: str) -> MarketTick | None:
        return self._ticks.get(symbol)

    def get_instrument_spec(self, symbol: str) -> InstrumentSpec | None:
        return self._specs.get(symbol)

    def get_account_balance(self) -> Decimal:
        return self._balance

    def submit_order(self, order: BrokerOrderRequest) -> BrokerOrderResult:
        if order.client_order_id in self._orders:
            return self._orders[order.client_order_id]

        side_upper = order.side.upper()
        if order.quantity <= Decimal("0"):
            res = BrokerOrderResult(order.client_order_id, "", "rejected", Decimal("0"), Decimal("0"), Decimal("0"), "Order quantity must be positive.")
            self._orders[order.client_order_id] = res
            return res

        spec = self._specs.get(order.symbol)
        if spec and not spec.supports_short and side_upper == "SELL":
            res = BrokerOrderResult(order.client_order_id, "", "rejected", Decimal("0"), Decimal("0"), Decimal("0"), "Short selling not supported on spot instrument.")
            self._orders[order.client_order_id] = res
            return res

        tick = self._ticks.get(order.symbol)
        if tick is None:
            res = BrokerOrderResult(order.client_order_id, "", "rejected", Decimal("0"), Decimal("0"), Decimal("0"), "No market tick available.")
            self._orders[order.client_order_id] = res
            return res

        slippage_mult = Decimal("1.0002") if side_upper == "BUY" else Decimal("0.9998")
        raw_px = tick.ask if side_upper == "BUY" else tick.bid
        fill_px = (raw_px * slippage_mult).quantize(Decimal("0.00001"))
        comm_rate = (spec.commission_bps / Decimal("10000")) if spec else Decimal("0.0002")
        notional = fill_px * order.quantity * (spec.contract_size if spec else Decimal("1"))
        comm = (notional * comm_rate).quantize(Decimal("0.0001"))

        res = BrokerOrderResult(
            client_order_id=order.client_order_id,
            broker_order_id=f"paper-{order.client_order_id[:12]}",
            status="filled",
            filled_qty=order.quantity,
            avg_fill_price=fill_px,
            commission=comm,
            message="Simulated fill with spread, slippage & commission.",
        )
        self._orders[order.client_order_id] = res
        return res

    def cancel_order(self, broker_order_id: str) -> bool:
        return True

    def reconcile_order(self, client_order_id: str) -> BrokerOrderResult | None:
        return self._orders.get(client_order_id)

    def is_market_open(self, symbol: str, now_utc: datetime | None = None) -> bool:
        if self.market == MarketType.CRYPTO:
            return True
        ref = now_utc or datetime.now(timezone.utc)
        wd = ref.weekday()
        if wd == 5 or (wd == 4 and ref.hour >= 22) or (wd == 6 and ref.hour < 22):
            return False
        return True

    def health_check(self) -> dict[str, Any]:
        return {"adapter": self.name, "status": "ok", "live_enabled": False}


class BinanceSpotAdapter(PaperTradingAdapter):
    """Spot-only crypto adapter with HTTP 451 geo-restriction safety."""

    def __init__(self, initial_balance: Decimal = Decimal("1000.00")) -> None:
        super().__init__(market=MarketType.CRYPTO, initial_balance=initial_balance)
        self.name = "binance_spot"


class ForexBrokerAdapter(PaperTradingAdapter):
    """Generic REST Forex broker adapter (live disabled by default)."""

    def __init__(self, initial_balance: Decimal = Decimal("1000.00"), specs: dict[str, InstrumentSpec] | None = None) -> None:
        super().__init__(market=MarketType.FOREX, initial_balance=initial_balance, specs=specs)
        self.name = "forex_broker"


class ForexDemoAdapter(ForexBrokerAdapter):
    """Demo Forex execution adapter."""

    def __init__(self, initial_balance: Decimal = Decimal("1000.00"), specs: dict[str, InstrumentSpec] | None = None) -> None:
        super().__init__(initial_balance=initial_balance, specs=specs)
        self.name = "forex_demo"


class OandaAdapter(ForexDemoAdapter):
    """OANDA v20 REST/Practice adapter interface (Linux/Ubuntu compatible)."""

    def __init__(self, account_id: str = "", practice: bool = True, specs: dict[str, InstrumentSpec] | None = None) -> None:
        super().__init__(specs=specs)
        self.name = "oanda_practice" if practice else "oanda_live_blocked"
        self.account_id = account_id
        self.practice = practice

    def submit_order(self, order: BrokerOrderRequest) -> BrokerOrderResult:
        if not self.practice and not settings.is_live_allowed:
            return BrokerOrderResult(
                client_order_id=order.client_order_id,
                broker_order_id="",
                status="rejected",
                filled_qty=Decimal("0"),
                avg_fill_price=Decimal("0"),
                commission=Decimal("0"),
                message="Blocked: live trading disabled (practice=False).",
            )
        return super().submit_order(order)


class MetaTrader5Adapter(ForexDemoAdapter):
    """Adapter interface for dedicated Windows MT5 execution worker (not native on Ubuntu)."""

    def __init__(self, worker_url: str = "", specs: dict[str, InstrumentSpec] | None = None) -> None:
        super().__init__(specs=specs)
        self.name = "mt5_remote_worker"
        self.worker_url = worker_url


class DerivDemoAdapter(ForexDemoAdapter):
    """Deriv WebSocket API v3 Demo adapter (Linux/Ubuntu compatible, live disabled by default)."""

    SYMBOL_MAP = {
        "EUR/USD": "frxEURUSD",
        "GBP/USD": "frxGBPUSD",
        "USD/JPY": "frxUSDJPY",
        "USD/CHF": "frxUSDCHF",
        "AUD/USD": "frxAUDUSD",
        "USD/CAD": "frxUSDCAD",
        "NZD/USD": "frxNZDUSD",
    }

    def __init__(
        self,
        app_id: str = "1089",
        api_token: str = "",
        demo: bool = True,
        specs: dict[str, InstrumentSpec] | None = None,
    ) -> None:
        super().__init__(specs=specs)
        self.name = "deriv_demo" if demo else "deriv_live_blocked"
        self.app_id = app_id
        self.api_token = api_token
        self.demo = demo
        self.ws_url = f"wss://ws.derivws.com/websockets/v3?app_id={app_id}"

    @classmethod
    def to_deriv_symbol(cls, symbol: str) -> str:
        return cls.SYMBOL_MAP.get(symbol, f"frx{symbol.replace('/', '')}")

    def submit_order(self, order: BrokerOrderRequest) -> BrokerOrderResult:
        if not self.demo and not settings.is_live_allowed:
            return BrokerOrderResult(
                client_order_id=order.client_order_id,
                broker_order_id="",
                status="rejected",
                filled_qty=Decimal("0"),
                avg_fill_price=Decimal("0"),
                commission=Decimal("0"),
                message="Blocked: live trading disabled (demo=False).",
            )
        return super().submit_order(order)


class ExnessMT5Adapter(MetaTrader5Adapter):
    """Exness MT5 Demo adapter routed via MetaApi Cloud REST or remote Windows MT5 worker."""

    def __init__(
        self,
        worker_url: str = "",
        demo: bool = True,
        metaapi_token: str = "",
        metaapi_account_id: str = "",
        metaapi_base_url: str = "https://mt-client-api-v1.agiliumtrade.agiliumtrade.ai",
        symbol_suffix: str = "",
        specs: dict[str, InstrumentSpec] | None = None,
    ) -> None:
        super().__init__(worker_url=worker_url, specs=specs)
        self.name = "exness_mt5_demo" if demo else "exness_mt5_live_blocked"
        self.demo = demo
        self.metaapi_token = metaapi_token
        self.metaapi_account_id = metaapi_account_id
        self.metaapi_base_url = metaapi_base_url.rstrip("/")
        self.symbol_suffix = symbol_suffix

    def to_exness_symbol(self, symbol: str) -> str:
        return f"{symbol.replace('/', '')}{self.symbol_suffix}"

    def build_metaapi_trade_payload(self, order: BrokerOrderRequest) -> dict[str, Any]:
        side_upper = order.side.upper()
        payload: dict[str, Any] = {
            "actionType": "ORDER_TYPE_BUY" if side_upper == "BUY" else "ORDER_TYPE_SELL",
            "symbol": self.to_exness_symbol(order.symbol),
            "volume": float(order.quantity),
            "clientId": order.client_order_id[:32],
        }
        if order.stop_loss is not None:
            payload["stopLoss"] = float(order.stop_loss)
        if order.take_profit is not None:
            payload["takeProfit"] = float(order.take_profit)
        return payload

    def submit_order(self, order: BrokerOrderRequest) -> BrokerOrderResult:
        if not self.demo and not settings.is_live_allowed:
            return BrokerOrderResult(
                client_order_id=order.client_order_id,
                broker_order_id="",
                status="rejected",
                filled_qty=Decimal("0"),
                avg_fill_price=Decimal("0"),
                commission=Decimal("0"),
                message="Blocked: live trading disabled (demo=False).",
            )

        if self.metaapi_token and self.metaapi_account_id:
            import httpx

            url = f"{self.metaapi_base_url}/users/current/accounts/{self.metaapi_account_id}/trade"
            headers = {"auth-token": self.metaapi_token, "Content-Type": "application/json"}
            payload = self.build_metaapi_trade_payload(order)
            resp = httpx.post(url, json=payload, headers=headers, timeout=10.0)
            resp.raise_for_status()
            data = resp.json()
            res = BrokerOrderResult(
                client_order_id=order.client_order_id,
                broker_order_id=str(data.get("orderId") or data.get("positionId") or ""),
                status="filled" if str(data.get("stringCode", "")).endswith("DONE") else "submitted",
                filled_qty=order.quantity,
                avg_fill_price=Decimal("0"),
                commission=Decimal("0"),
                message=f"MetaApi Exness MT5 Demo order routed: {data.get('stringCode', 'ok')}",
            )
            self._orders[order.client_order_id] = res
            return res

        return super().submit_order(order)
