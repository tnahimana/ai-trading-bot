import asyncio
import signal
from app.core.config import settings
from app.core.logging import configure_logging, logger


async def main() -> None:
    configure_logging()
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop_event.set)

    logger.info(
        "trading_worker_started",
        trading_mode=settings.trading_mode.value,
        live_allowed=settings.is_live_allowed,
    )

    while not stop_event.is_set():
        await asyncio.sleep(5)

    logger.info("trading_worker_graceful_shutdown")


if __name__ == "__main__":
    asyncio.run(main())
