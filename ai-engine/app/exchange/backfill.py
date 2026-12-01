import os
import sys
import time
from datetime import datetime, timedelta, timezone
import httpx
import pymysql

from app.core.config import settings


def backfill_symbol(
    symbol: str = "BTC/USDT",
    exchange_symbol: str = "BTCUSDT",
    timeframe: str = "1h",
    days: int = 1095,
) -> int:
    """Download up to `days` (default 3 years) of chronological Binance candles into MySQL."""
    conn = pymysql.connect(
        host=os.environ.get("DB_HOST", settings.db_host),
        port=int(os.environ.get("DB_PORT", settings.db_port)),
        user=os.environ.get("DB_USERNAME", settings.db_username),
        password=os.environ.get("DB_PASSWORD", settings.db_password),
        database=os.environ.get("DB_DATABASE", settings.db_database),
        autocommit=False,
    )
    cur = conn.cursor()
    cur.execute("SELECT id FROM trading_pairs WHERE symbol=%s LIMIT 1", (symbol,))
    row = cur.fetchone()
    if not row:
        raise RuntimeError(f"Trading pair {symbol} not found in trading_pairs.")
    pair_id = row[0]

    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=days)
    cursor_ms = int(start_dt.timestamp() * 1000)
    end_ms = int(end_dt.timestamp() * 1000)
    total_inserted = 0

    with httpx.Client(timeout=15.0) as http:
        while cursor_ms < end_ms:
            r = http.get(
                "https://data-api.binance.vision/api/v3/klines",
                params={"symbol": exchange_symbol, "interval": timeframe, "startTime": cursor_ms, "limit": 1000},
            )
            r.raise_for_status()
            batch = r.json()
            if not batch:
                break

            rows = [
                (
                    pair_id, timeframe,
                    datetime.fromtimestamp(int(k[0]) / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                    float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]), float(k[7]), int(k[8]),
                )
                for k in batch
            ]
            cur.executemany(
                """INSERT INTO market_candles
                   (trading_pair_id, timeframe, open_time, open, high, low, close, volume, quote_volume, trades_count)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                   ON DUPLICATE KEY UPDATE high=VALUES(high), low=VALUES(low), close=VALUES(close), volume=VALUES(volume)""",
                rows,
            )
            conn.commit()
            total_inserted += len(rows)

            last_open_ms = int(batch[-1][0])
            if last_open_ms <= cursor_ms or len(batch) < 1000:
                break
            cursor_ms = last_open_ms + 1
            time.sleep(0.15)

    cur.close()
    conn.close()
    return total_inserted


if __name__ == "__main__":
    sym = sys.argv[1] if len(sys.argv) > 1 else "BTC/USDT"
    ex_sym = sym.replace("/", "")
    tf = sys.argv[2] if len(sys.argv) > 2 else "1h"
    days_arg = int(sys.argv[3]) if len(sys.argv) > 3 else 1095
    count = backfill_symbol(sym, ex_sym, tf, days_arg)
    print(f"BACKFILLED {sym} ({tf}, {days_arg}d): {count} candles")
