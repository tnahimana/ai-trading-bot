from decimal import Decimal
import ccxt.async_support as ccxt_async
import pytest

from app.core.config import TradingMode
from app.exchange.binance_client import BinanceSpotClient
from app.exchange.filters import ExchangeFilter, ExchangeFilterValidator
from app.exchange.historical_downloader import HistoricalCandleDownloader
from app.exchange.websocket_stream import BinanceWebSocketStream


class FakeCcxtExchange:
    def __init__(self, config):
        self.config = config
        self.sandbox = False
        self.ohlcv_calls = 0
        self.time_calls = 0

    def set_sandbox_mode(self, enabled: bool):
        self.sandbox = enabled

    async def close(self):
        return None

    async def fetch_time(self):
        self.time_calls += 1
        if self.time_calls == 1:
            raise ccxt_async.NetworkError("transient timeout")
        return 1_700_000_000_000

    async def load_markets(self):
        return {
            "BTC/USDT": {
                "symbol": "BTC/USDT",
                "spot": True,
                "maker": 0.001,
                "taker": 0.001,
                "info": {
                    "filters": [
                        {"filterType": "LOT_SIZE", "minQty": "0.00001", "maxQty": "9000", "stepSize": "0.00001"},
                        {"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                        {"filterType": "NOTIONAL", "minNotional": "10.0"},
                    ]
                },
            },
            "BTC/USDT:USDT": {
                "symbol": "BTC/USDT:USDT",
                "spot": False,
                "future": True,
            },
        }

    async def fetch_order_book(self, symbol: str, limit: int = 20):
        return {
            "bids": [[50000.0, 2.0], [49990.0, 1.0]],
            "asks": [[50010.0, 1.0], [50020.0, 1.0]],
        }

    async def fetch_ohlcv(self, symbol: str, timeframe: str = "1h", since: int | None = None, limit: int = 1000):
        self.ohlcv_calls += 1
        if self.ohlcv_calls == 1:
            return [
                [1_700_000_000_000, 50000, 50500, 49900, 50200, 12.5],
                [1_700_003_600_000, 50200, 50600, 50100, 50400, 8.0],
                [1_700_003_600_000, 50200, 50600, 50100, 50400, 8.0],  # duplicate ts
                [1_700_007_200_000, -1, 50600, 50100, 50400, 8.0],     # invalid negative price
            ]
        return []


def test_live_mode_is_blocked_by_default():
    with pytest.raises(PermissionError, match="Live trading is disabled"):
        BinanceSpotClient(mode=TradingMode.LIVE)


def test_exchange_filter_quantization_and_min_notional():
    validator = ExchangeFilterValidator()
    validator.register(
        ExchangeFilter(
            symbol="BTC/USDT",
            min_qty=Decimal("0.00001"),
            max_qty=Decimal("100"),
            step_size=Decimal("0.00001"),
            tick_size=Decimal("0.01"),
            min_notional=Decimal("10"),
        )
    )

    valid = validator.validate_order("BTC/USDT", Decimal("50000.129"), Decimal("0.0012349"))
    assert valid.is_valid is True
    assert valid.rounded_price == Decimal("50000.12")
    assert valid.rounded_qty == Decimal("0.00123")

    too_small = validator.validate_order("BTC/USDT", Decimal("50000.00"), Decimal("0.0001"))
    assert too_small.is_valid is False
    assert "min_notional" in (too_small.reason or "")


async def test_client_backoff_spot_only_filters_and_orderbook_imbalance():
    client = BinanceSpotClient(mode=TradingMode.TESTNET, exchange_factory=FakeCcxtExchange)
    assert client._exchange.sandbox is True
    assert client._exchange.config["options"]["defaultType"] == "spot"

    offset = await client.sync_server_time()
    assert isinstance(offset, int)
    assert client._exchange.time_calls == 2  # Retried once on NetworkError

    filters = await client.load_spot_filters(["BTC/USDT", "BTC/USDT:USDT"])
    assert "BTC/USDT" in filters
    assert "BTC/USDT:USDT" not in filters

    ob = await client.fetch_order_book_metrics("BTC/USDT", limit=2)
    assert ob["best_bid"] == Decimal("50000.0")
    assert ob["best_ask"] == Decimal("50010.0")
    assert ob["orderbook_imbalance"] == Decimal("0.200000")  # (3 - 2) / 5 = 0.2
    await client.close()


async def test_historical_downloader_deduplicates_and_filters_invalid_candles():
    client = BinanceSpotClient(mode=TradingMode.PAPER, exchange_factory=FakeCcxtExchange)
    downloader = HistoricalCandleDownloader(client)

    candles = await downloader.download_range(
        symbol="BTC/USDT",
        timeframe="1h",
        start_ms=1_700_000_000_000,
        end_ms=1_700_010_800_000,
        batch_limit=2,
    )
    assert len(candles) == 2
    assert candles[0].open_time_ms < candles[1].open_time_ms
    await client.close()


def test_websocket_stream_url_and_staleness():
    stream = BinanceWebSocketStream(streams=["btcusdt@kline_1h"], mode=TradingMode.TESTNET)
    assert stream.build_url() == "wss://stream.testnet.binance.vision/stream?streams=btcusdt@kline_1h"
    assert stream.is_stale() is True
