from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN
from typing import Any


@dataclass(frozen=True)
class ExchangeFilter:
    symbol: str
    min_qty: Decimal
    max_qty: Decimal
    step_size: Decimal
    tick_size: Decimal
    min_notional: Decimal
    maker_fee_rate: Decimal = Decimal("0.001")
    taker_fee_rate: Decimal = Decimal("0.001")


@dataclass(frozen=True)
class FilterValidationResult:
    is_valid: bool
    reason: str | None
    rounded_price: Decimal
    rounded_qty: Decimal
    notional: Decimal


class ExchangeFilterValidator:
    """Deterministic validator and quantizer for Binance Spot trading filters."""

    def __init__(self) -> None:
        self._filters: dict[str, ExchangeFilter] = {}

    def register(self, exchange_filter: ExchangeFilter) -> None:
        self._filters[exchange_filter.symbol] = exchange_filter

    def get(self, symbol: str) -> ExchangeFilter | None:
        return self._filters.get(symbol)

    @staticmethod
    def quantize_down(value: Decimal, step: Decimal) -> Decimal:
        if step <= Decimal("0"):
            return value
        return (value / step).to_integral_value(rounding=ROUND_DOWN) * step

    def validate_order(
        self, symbol: str, price: Decimal, quantity: Decimal
    ) -> FilterValidationResult:
        flt = self._filters.get(symbol)
        if flt is None:
            return FilterValidationResult(
                is_valid=False,
                reason=f"No exchange filter registered for {symbol}",
                rounded_price=price,
                rounded_qty=quantity,
                notional=Decimal("0"),
            )

        if price <= Decimal("0") or quantity <= Decimal("0"):
            return FilterValidationResult(
                is_valid=False,
                reason="Price and quantity must be strictly positive",
                rounded_price=Decimal("0"),
                rounded_qty=Decimal("0"),
                notional=Decimal("0"),
            )

        rounded_price = self.quantize_down(price, flt.tick_size)
        rounded_qty = self.quantize_down(quantity, flt.step_size)
        notional = rounded_price * rounded_qty

        if rounded_qty < flt.min_qty:
            return FilterValidationResult(
                is_valid=False,
                reason=f"Quantity {rounded_qty} is below min_qty {flt.min_qty}",
                rounded_price=rounded_price,
                rounded_qty=rounded_qty,
                notional=notional,
            )

        if flt.max_qty > Decimal("0") and rounded_qty > flt.max_qty:
            return FilterValidationResult(
                is_valid=False,
                reason=f"Quantity {rounded_qty} exceeds max_qty {flt.max_qty}",
                rounded_price=rounded_price,
                rounded_qty=rounded_qty,
                notional=notional,
            )

        if notional < flt.min_notional:
            return FilterValidationResult(
                is_valid=False,
                reason=f"Order notional {notional} is below min_notional {flt.min_notional}",
                rounded_price=rounded_price,
                rounded_qty=rounded_qty,
                notional=notional,
            )

        return FilterValidationResult(
            is_valid=True,
            reason=None,
            rounded_price=rounded_price,
            rounded_qty=rounded_qty,
            notional=notional,
        )

    @classmethod
    def from_ccxt_market(cls, market: dict[str, Any]) -> ExchangeFilter:
        limits = market.get("limits", {})
        amount_limits = limits.get("amount", {})
        cost_limits = limits.get("cost", {})
        precision = market.get("precision", {})

        info_filters = {
            f.get("filterType"): f for f in market.get("info", {}).get("filters", [])
        }
        lot_size = info_filters.get("LOT_SIZE", {})
        price_filter = info_filters.get("PRICE_FILTER", {})
        notional_filter = info_filters.get("NOTIONAL", info_filters.get("MIN_NOTIONAL", {}))

        step_size = Decimal(
            str(lot_size.get("stepSize") or precision.get("amount") or "0.000001")
        )
        tick_size = Decimal(
            str(price_filter.get("tickSize") or precision.get("price") or "0.01")
        )
        min_qty = Decimal(
            str(lot_size.get("minQty") or amount_limits.get("min") or "0.00001")
        )
        max_qty = Decimal(
            str(lot_size.get("maxQty") or amount_limits.get("max") or "9000000")
        )
        min_notional = Decimal(
            str(notional_filter.get("minNotional") or cost_limits.get("min") or "10")
        )

        return ExchangeFilter(
            symbol=str(market["symbol"]),
            min_qty=min_qty,
            max_qty=max_qty,
            step_size=step_size,
            tick_size=tick_size,
            min_notional=min_notional,
            maker_fee_rate=Decimal(str(market.get("maker", "0.001"))),
            taker_fee_rate=Decimal(str(market.get("taker", "0.001"))),
        )
