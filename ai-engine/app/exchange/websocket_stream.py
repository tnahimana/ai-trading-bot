import asyncio
import json
import random
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

import websockets

from app.core.config import TradingMode
from app.core.logging import logger


class BinanceWebSocketStream:
    """Resilient Binance Spot WebSocket stream with exponential backoff reconnect."""

    SPOT_WS_URL = "wss://stream.binance.com:9443/stream"
    TESTNET_WS_URL = "wss://stream.testnet.binance.vision/stream"

    def __init__(
        self,
        streams: list[str],
        mode: TradingMode = TradingMode.PAPER,
        on_message: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
    ) -> None:
        self.streams = streams
        self.mode = mode
        self.on_message = on_message
        self.is_connected: bool = False
        self.last_message_utc: datetime | None = None
        self._stop_event = asyncio.Event()

    def build_url(self) -> str:
        base = self.TESTNET_WS_URL if self.mode == TradingMode.TESTNET else self.SPOT_WS_URL
        joined = "/".join(self.streams)
        return f"{base}?streams={joined}"

    def is_stale(self, max_age_seconds: int = 15) -> bool:
        if self.last_message_utc is None:
            return True
        age = (datetime.now(timezone.utc) - self.last_message_utc).total_seconds()
        return age > max_age_seconds

    def stop(self) -> None:
        self._stop_event.set()

    async def run(self) -> None:
        delay = 1.0
        url = self.build_url()

        while not self._stop_event.is_set():
            try:
                async with websockets.connect(url, ping_interval=20, ping_timeout=10) as ws:
                    self.is_connected = True
                    delay = 1.0
                    logger.info("binance_ws_connected", streams=len(self.streams))

                    async for raw in ws:
                        if self._stop_event.is_set():
                            break
                        self.last_message_utc = datetime.now(timezone.utc)
                        payload = json.loads(raw)
                        if self.on_message is not None:
                            await self.on_message(payload)
            except Exception as exc:
                self.is_connected = False
                jitter = random.uniform(0, 0.5)
                sleep_for = min(delay + jitter, 60.0)
                logger.warning("binance_ws_reconnecting", sleep_seconds=sleep_for, error=str(exc))
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=sleep_for)
                except asyncio.TimeoutError:
                    pass
                delay = min(delay * 2.0, 60.0)
