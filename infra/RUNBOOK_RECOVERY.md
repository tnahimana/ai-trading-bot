# Nexus AI Trader — Disaster Recovery & Operations Runbook

## 1. Unexpected Server Restart Recovery
1. **Execution Lock & Idempotency**: All orders use deterministic UUIDv5 `client_order_id` values backed by a MySQL `UNIQUE` constraint on `trade_orders.client_order_id`.
2. **Startup Reconciliation**: Before resuming signal evaluation, the Python `trading-worker` queries Binance Spot (`fetch_open_orders` / `fetch_my_trades`) and reconciles `trade_orders` and `positions` via `ExecutionService.reconcile_order()`.
3. **Emergency Halt**: If reconciliation detects an unresolvable discrepancy, set `risk_settings.emergency_stop_active = 1` and dispatch a critical Telegram/Email alert.

## 2. Database Backup & Verification
- Daily automated backups run via [backup-db.sh](file:///Users/nahimana/Documents/workspace/ai-trading-bot/infra/scripts/backup-db.sh) (retains 14 days).
- Verify backups weekly by restoring into an isolated staging database using [restore-db.sh](file:///Users/nahimana/Documents/workspace/ai-trading-bot/infra/scripts/restore-db.sh).

## 3. Incident Response: API Outage / Stale Feed
- If WebSocket feed age exceeds `15s`, `BinanceWebSocketStream.is_stale()` and `RiskEngine.evaluate_entry()` automatically block all new entries.
- Open positions retain exchange-side stop-loss orders where supported.
