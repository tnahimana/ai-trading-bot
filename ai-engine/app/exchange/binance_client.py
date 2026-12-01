import asyncio
import time
from decimal import Decimal
from typing import Any, Callable, TypeVar

import ccxt.async_support as ccxt_async

from app.core.config import TradingMode, settings
from app.core.logging import logger
from app.exchange.filters import ExchangeFilter, ExchangeFilterValidator

T = TypeVar("T")


class BinanceSpotClient:
    """
    Binance Spot & Spot Testnet client using CCXT.
    Strictly disables futures, margin, leverage, and withdrawals.
    """

    def __init__(
        self,
        mode: TradingMode = TradingMode.PAPER,
        api_key: str | None = None,
        api_secret: str | None = None,
        exchange_factory: Callable[..., Any] | None = None,
    ) -> None:
        if mode == TradingMode.LIVE and not settings.is_live_allowed:
            raise PermissionError(
                "Live trading is disabled. Explicit admin unlock is required."
            )

        self.mode = mode
        self.time_offset_ms: int = 0
        self.filter_validator = ExchangeFilterValidator()

        config: dict[str, Any] = {
            "enableRateLimit": True,
            "options": {
                "defaultType": "spot",
                "adjustForTimeDifference": True,
                "fetchMarkets": ["spot"],
            },
        }

        if mode in (TradingMode.TESTNET, TradingMode.LIVE) and api_key and api_secret:
            config["apiKey"] = api_key
            config["secret"] = api_secret

        factory = exchange_factory or ccxt_async.binance
        self._exchange = factory(config)

        if mode == TradingMode.TESTNET:
            self._exchange.set_sandbox_mode(True)

    async def close(self) -> None:
        await self._exchange.close()

    async def _with_backoff(
        self, fn: Callable[..., Any], *args: Any, max_retries: int = 4, **kwargs: Any
    ) -> Any:
        delay = 1.0
        for attempt in range(max_retries + 1):
            try:
                return await fn(*args, **kwargs)
            except (
                ccxt_async.RateLimitExceeded,
                ccxt_async.DDoSProtection,
                ccxt_async.NetworkError,
                ccxt_async.ExchangeNotAvailable,
            ) as exc:
                if attempt >= max_retries:
                    logger.error("binance_request_exhausted", error=str(exc))
                    raise
                logger.warning(
                    "binance_request_retrying",
                    attempt=attempt + 1,
                    delay_seconds=delay,
                    error=str(exc),
                )
                await asyncio.sleep(delay)
                delay = min(delay * 2.0, 30.0)

    async def sync_server_time(self) -> int:
        server_time_ms = await self._with_backoff(self._exchange.fetch_time)
        local_time_ms = int(time.time() * 1000)
        self.time_offset_ms = int(server_time_ms) - local_time_ms
        logger.info("binance_time_synced", offset_ms=self.time_offset_ms)
        return self.time_offset_ms

    async def load_spot_filters(self, symbols: list[str]) -> dict[str, ExchangeFilter]:
        markets = await self._with_backoff(self._exchange.load_markets)
        loaded: dict[str, ExchangeFilter] = {}
        for symbol in symbols:
            market = markets.get(symbol)
            if not market or not market.get("spot", False):
                logger.warning("non_spot_or_missing_market_skipped", symbol=symbol)
                continue
            flt = ExchangeFilterValidator.from_ccxt_market(market)
            self.filter_validator.register(flt)
            loaded[symbol] = flt
        return loaded

    async def fetch_ticker(self, symbol: str) -> dict[str, Any]:
        ticker = await self._with_backoff(self._exchange.fetch_ticker, symbol)
        return {
            "symbol": symbol,
            "last": Decimal(str(ticker.get("last") or 0)),
            "bid": Decimal(str(ticker.get("bid") or 0)),
            "ask": Decimal(str(ticker.get("ask") or 0)),
            "quote_volume": Decimal(str(ticker.get("quoteVolume") or 0)),
            "timestamp": ticker.get("timestamp"),
        }

    async def fetch_order_book_metrics(self, symbol: str, limit: int = 20) -> dict[str, Any]:
        ob = await self._with_backoff(self._exchange.fetch_order_book, symbol, limit)
        bids = ob.get("bids") or []
        asks = ob.get("asks") or []

        best_bid = Decimal(str(bids[0][0])) if bids else Decimal("0")
        best_ask = Decimal(str(asks[0][0])) if asks else Decimal("0")
        mid = (best_bid + best_ask) / Decimal("2") if (best_bid > 0 and best_ask > 0) else Decimal("0")
        spread_bps = ((best_ask - best_bid) / mid * Decimal("10000")) if mid > 0 else Decimal("0")

        bid_vol = sum(Decimal(str(level[1])) for level in bids[:limit])
        ask_vol = sum(Decimal(str(level[1])) for level in asks[:limit])
        total_vol = bid_vol + ask_vol
        imbalance = ((bid_vol - ask_vol) / total_vol) if total_vol > 0 else Decimal("0")

        return {
            "symbol": symbol,
            "best_bid": best_bid,
            "best_ask": best_ask,
            "spread_bps": spread_bps.quantize(Decimal("0.0001")),
            "orderbook_imbalance": imbalance.quantize(Decimal("0.000001")),
        }

    async def fetch_ohlcv(
        self, symbol: str, timeframe: str = "1h", since: int | None = None, limit: int = 1000
    ) -> list[list[Any]]:
        return await self._with_backoff(
            self._exchange.fetch_ohlcv, symbol, timeframe=timeframe, since=since, limit=limit
        )
