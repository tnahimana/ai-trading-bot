# PAPER TRADING REPORT — NEXUS AI TRADER

**Date:** 2026-12-04  
**Configuration:** `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`  
**Exchange Data Source:** `https://data-api.binance.vision/api/v3` (Binance Spot Testnet order endpoints return HTTP `451` from the US Azure VM `168.62.10.203`)

---

## 1. Paper Execution Realism & Fixes Applied

- **Entry & Exit Slippage:** Simulated market `BUY` fills at `entry_price * 1.0005` (`+5 bps`) and `SELL` fills at `current_price * 0.9995` (`-5 bps`).
- **Commissions:** `0.10%` (`0.001`) applied on both entry and exit (`0.20%` round-trip).
- **Fee Accounting Fix:** Fixed `SELL` order `total_fee` in [PositionTerminationService.php](file:///Users/nahimana/Documents/workspace/ai-trading-bot/backend/app/Services/PositionTerminationService.php) and [worker.py](file:///Users/nahimana/Documents/workspace/ai-trading-bot/ai-engine/app/worker.py) so `trade_orders.total_fee` records only the `exit_fee` on `SELL` orders (preventing double-counting when summing `trade_orders.total_fee`), while `trades.total_fees` records `entry_fee + exit_fee` and `net_pnl = gross_pnl - total_fees`.
- **Decimal Arithmetic:** Migrated [PositionTerminationService.php](file:///Users/nahimana/Documents/workspace/ai-trading-bot/backend/app/Services/PositionTerminationService.php) to `bcmath` (scale `8`) matching Python's `Decimal` ledger.

---

## 2. Historical Paper Ledger Summary (Pre-Optimization Baseline)

- **Trades:** `30` (`4` wins / `26` losses, `13.3%` win rate)
- **Gross PnL:** `-$579.80` | **Total Fees:** `$92.15` | **Net PnL:** `-$671.95`
- **Current Open Positions:** `0` (`$9,328.05` paper equity)
- **Current Worker Behavior:** `trading-worker` is running `40` multi-timeframe backtests every 60 seconds and is currently holding in cash (`entries_opened: 0`) because `BTC/USDT`, `ETH/USDT`, `BNB/USDT`, `SOL/USDT`, and `XRP/USDT` are in `sideways` / `strong_bear` / `high_volatility` conditions with no validated positive-expectancy setup.
