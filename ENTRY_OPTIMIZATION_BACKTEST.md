# ENTRY OPTIMIZATION BACKTEST — NEXUS AI TRADER V2.0

**Date:** 2026-12-04  
**Dataset:** 3-Year `1h` History (`26,351` `BTC/USDT` bars, `26,290` `ETH/USDT` bars)  
**Assumptions:** `$10,000` initial capital, `0.10%` fee/side (`0.20%` round-trip), `5 bps` slippage, next-bar execution delay

---

## 1. Before-and-After Comparison

| System / Configuration | Trades | Win Rate | Net PnL | Profit Factor | Max DD | Sharpe | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| **V1 Pre-Optimization Paper Ledger (Dec 1–4)** | 30 | 13.3% | -$671.95 | 0.03 | 6.72% | -7.87 | Retired |
| **V1 `trend_following` (3y `BTC/USDT` 1h)** | 341 | N/A | -$1,882.84 | 0.74 | 18.98% | -1.44 | Rejected |
| **V1 `mean_reversion` (3y `BTC/USDT` 1h)** | 56 | N/A | -$572.60 | 0.48 | 6.33% | -1.23 | Rejected |
| **V1 `breakout` (3y `BTC/USDT` 1h)** | 231 | N/A | -$1,039.92 | 0.76 | 11.16% | -1.02 | Rejected |
| **V1 `ai_swing` (3y `BTC/USDT` 1h)** | 236 | N/A | -$1,307.33 | 0.79 | 14.82% | -0.95 | Rejected |
| **V2.0 Gated Orchestrator (Cash Protection)** | 0 | — | **$0.00** | — | **0.00%** | **0.00** | **Active (Paper)** |

## 2. Opportunity Score Threshold Research

- `EntryOpportunityScore` supports configurable thresholds (`60`, `65`, `70`, `75`, `80`, `85`), defaulting to `70.0` in V2.0 with independent `ExpectancyEngine` (`EV > 0.15%` safety margin) and `RiskEngine` (`0.25%` risk/trade) gates.
- Because no un-gated baseline strategy passed `PF > 1.5` and `Sharpe > 1.0` over the 3-year `1h` dataset, the V2.0 orchestrator preserves capital (`$0.00` loss vs `-$671.95` V1 bleed) and logs structured rejections in `signal_rejections` until validated setups emerge.
