from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.exchange.binance_client import BinanceSpotClient

TIMEFRAME_MS: dict[str, int] = {
    "1m": 60_000,
    "5m": 300_000,
    "15m": 900_000,
    "1h": 3_600_000,
    "4h": 14_400_000,
    "1d": 86_400_000,
}


@dataclass(frozen=True)
class CandleRecord:
    open_time_ms: int
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


class HistoricalCandleDownloader:
    """Downloads and validates chronological OHLCV candles without look-ahead or duplicates."""

    def __init__(self, client: BinanceSpotClient) -> None:
        self.client = client

    async def download_range(
        self,
        symbol: str,
        timeframe: str,
        start_ms: int,
        end_ms: int,
        batch_limit: int = 1000,
    ) -> list[CandleRecord]:
        if timeframe not in TIMEFRAME_MS:
            raise ValueError(f"Unsupported timeframe: {timeframe}")
        if end_ms <= start_ms:
            raise ValueError("end_ms must be strictly greater than start_ms")

        tf_ms = TIMEFRAME_MS[timeframe]
        cursor = start_ms
        seen_timestamps: set[int] = set()
        candles: list[CandleRecord] = []

        while cursor < end_ms:
            batch = await self.client.fetch_ohlcv(
                symbol=symbol, timeframe=timeframe, since=cursor, limit=batch_limit
            )
            if not batch:
                break

            last_ts = cursor
            for row in batch:
                ts = int(row[0])
                if ts >= end_ms or ts in seen_timestamps:
                    continue

                o, h, l, c, v = (Decimal(str(row[i])) for i in range(1, 6))
                if min(o, h, l, c) <= Decimal("0") or v < Decimal("0") or h < l:
                    continue

                seen_timestamps.add(ts)
                candles.append(
                    CandleRecord(
                        open_time_ms=ts,
                        open=o,
                        high=h,
                        low=l,
                        close=c,
                        volume=v,
                    )
                )
                last_ts = max(last_ts, ts)

            next_cursor = last_ts + tf_ms
            if next_cursor <= cursor:
                break
            cursor = next_cursor

            if len(batch) < batch_limit:
                break

        candles.sort(key=lambda c: c.open_time_ms)
        return candles
