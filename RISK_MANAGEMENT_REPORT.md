# RISK MANAGEMENT REPORT — NEXUS AI TRADER

**Date:** 2026-12-04  
**Engine:** `RiskEngine` ([engine.py](file:///Users/nahimana/Documents/workspace/ai-trading-bot/ai-engine/app/risk/engine.py))  
**Mode:** Deterministic, Independent of AI/LLM Agents (`LIVE_TRADING_ENABLED=false`)

---

## 1. Risk Policy: Before vs. After Optimization

| Parameter | Before (Production DB) | After (Research & Protection Policy) | Rationale |
|---|---:|---:|---|
| `risk_per_trade_pct` | 1.00% | **0.25%** | Limits single-trade loss to ~$25 on $10k equity |
| `max_risk_per_trade_pct` | 1.50% | **0.50%** | Hard cap against oversized stops |
| `max_daily_loss_pct` | 3.00% | **1.00%** | Halts new entries early on adverse days (includes unrealized PnL) |
| `max_weekly_loss_pct` | 7.00% | **3.00%** | Prevents multi-day drawdown spirals (includes unrealized PnL) |
| `max_portfolio_drawdown_pct` | 10.00% | **8.00%** | Tighter capital preservation circuit breaker |
| `max_simultaneous_positions` | 3 | **2** | Reduces correlated crypto beta exposure |
| `max_asset_allocation_pct` | 25.00% | **20.00%** | Caps single-asset concentration |
| `max_total_exposure_pct` | Unbounded | **40.00%** | Enforces minimum 60% cash reserve |
| `consecutive_loss_limit` | 3 | **2** | Triggers temporary cooldown after 2 losses |
| `strategy_suspension_loss_limit` | None | **3** | Suspends losing strategy pending review |
| `max_daily_trades` | Unlimited | **6** | Prevents overtrading & fee erosion |
| `min_minutes_between_entries` | 0 | **15** | Blocks same-second re-entry cascades |

---

## 2. Capital Protection Rules Enforced

- **No Martingale / Averaging Down:** `RiskEngine` rejects any entry if `decision.symbol in portfolio.open_positions_symbols`.
- **Exchange Filter Compliance:** If calculated quantity violates Binance `LOT_SIZE` / `MIN_NOTIONAL`, the trade is skipped rather than rounded up above the risk cap.
- **Persistent Circuit Breakers & Monitoring:** Existing open positions continue to be monitored (trailing stop, SL, TP, expiry) even when new entries are suspended.
- **Read-Only AI Separation:** AI/LLM agents (`TradingLossAnalystAgent`, `RiskIntelligenceAgent`, etc.) return `advisory_only=True` `AgentReport` objects and cannot execute orders or alter risk limits.
