# Nexus AI Trader — Trading Risk, Limitations & Safeguards

> [!CAUTION]
> **NO STRATEGY IS GUARANTEED TO BE PROFITABLE.** Cryptocurrency markets are highly volatile, 24/7, and subject to sudden liquidity gaps, flash crashes, exchange outages, and regime shifts. Past backtest or paper-trading performance does not guarantee future live results.

## 1. Financial Risks

1. **Market & Gap Risk**: Stop-loss orders do not guarantee execution at the exact trigger price. During rapid sell-offs or low-liquidity events, slippage can exceed modeled expectations.
2. **Execution & Latency Risk**: Network interruptions, Binance API rate limits, or WebSocket disconnects can delay order placement or cancellation.
3. **Model & Regime-Shift Risk**: Machine learning models trained on historical regimes can degrade rapidly when macroeconomic or structural market dynamics change.
4. **Overfitting & Data Leakage Risk**: Even with chronological splits and walk-forward validation, repeated hypothesis testing can overfit historical noise.

## 2. Mandatory Deterministic Safeguards

The **Risk Management Engine** operates independently of all AI/ML models and LLM agents. AI cannot override these limits:

| Parameter | Conservative Default | Hard Cap / Enforcement |
| :--- | :--- | :--- |
| Trading Mode | `paper` (simulated) | `live` disabled by default; requires explicit 2FA admin unlock |
| Leverage / Margin / Futures | Disabled (`1x` Spot only) | Strictly prohibited in code and API scope |
| Withdrawals | Disabled | API keys with withdrawal permissions are rejected |
| Risk per Trade | `0.5%` of account equity | Hard cap `1.0%` |
| Max Daily Loss | `2.0%` of equity | Automatic trading suspension until next UTC day |
| Max Weekly Loss | `5.0%` of equity | Automatic trading suspension + admin review |
| Max Portfolio Drawdown | `10.0%` from peak equity | Circuit breaker halts all new entries |
| Max Simultaneous Positions | `3` | New entry signals rejected when at limit |
| Max Asset Allocation | `20.0%` per asset | Enforced before order sizing |
| Min Reward-to-Risk Ratio | `2.0 : 1` | Signals below `2.0` R:R are rejected |
| Consecutive Loss Cooldown | `3` losses → `4h` cooldown | Prevents revenge/cascade trading |
| Martingale / Averaging Down | Prohibited | Explicitly blocked |

## 3. Operational Safeguards

- **Stale Market Data Guard**: If ticker/candle data age exceeds threshold (default `15s` for real-time execution), all new orders are blocked.
- **Abnormal Price Movement Guard**: Sudden candle spikes exceeding `N × ATR` trigger temporary market pause.
- **Duplicate Order Prevention**: Every order requires a unique `client_order_id` enforced by MySQL `UNIQUE` constraint and Redis distributed lock.
- **Emergency Kill Switch**: Instant one-click shutdown in the dashboard halts the execution worker and optionally cancels open orders.
- **AI Isolation**: LLMs and ML models only output advisory signals and explanations; they never hold exchange credentials or submit orders directly.
