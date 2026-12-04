# STRATEGY COMPARISON — NEXUS AI TRADER

**Date:** 2026-12-04  
**Dataset:** 3-Year `1h` Binance Spot History (`26,351` bars `BTC/USDT`, `26,290` bars `ETH/USDT`)  
**Initial Capital:** `$10,000.00` | **Slippage:** `5 bps` | **Fee:** `0.10%` per side (`0.20%` round-trip)

---

## 1. Before-and-After Comparison (Paper Ledger vs. 3-Year Benchmarks vs. Gated Baseline)

| Strategy / Portfolio | Trades | Win Rate | Net PnL | Profit Factor | Avg Win | Avg Loss | Expectancy / Trade | Total Fees | Max DD | Sharpe | Sortino |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Pre-Optimization Live Paper Ledger (Dec 1–4)** | 30 | 13.3% | -$671.95 | 0.03 | $4.96 | -$26.61 | -$22.40 | $92.15 | 6.72% | -7.87 | -4.22 |
| **BTC/USDT — `trend_following` (3y 1h)** | 341 | N/A* | -$1,882.84 | 0.74 | N/A* | N/A* | -$5.52 | incl. | 18.98% | -1.44 | N/A* |
| **BTC/USDT — `mean_reversion` (3y 1h)** | 56 | N/A* | -$572.60 | 0.48 | N/A* | N/A* | -$10.23 | incl. | 6.33% | -1.23 | N/A* |
| **BTC/USDT — `breakout` (3y 1h)** | 231 | N/A* | -$1,039.92 | 0.76 | N/A* | N/A* | -$4.50 | incl. | 11.16% | -1.02 | N/A* |
| **BTC/USDT — `ai_swing` (3y 1h)** | 236 | N/A* | -$1,307.33 | 0.79 | N/A* | N/A* | -$5.54 | incl. | 14.82% | -0.95 | N/A* |
| **ETH/USDT — `trend_following` (3y 1h)** | 360 | N/A* | -$1,865.21 | 0.80 | N/A* | N/A* | -$5.18 | incl. | 21.98% | -1.15 | N/A* |
| **ETH/USDT — `mean_reversion` (3y 1h)** | 41 | N/A* | -$286.07 | 0.73 | N/A* | N/A* | -$6.98 | incl. | 5.06% | -0.47 | N/A* |
| **ETH/USDT — `breakout` (3y 1h)** | 219 | N/A* | -$1,555.98 | 0.71 | N/A* | N/A* | -$7.10 | incl. | 17.18% | -1.40 | N/A* |
| **ETH/USDT — `ai_swing` (3y 1h)** | 239 | N/A* | -$1,305.31 | 0.83 | N/A* | N/A* | -$5.46 | incl. | 16.11% | -0.82 | N/A* |
| **BTC/USDT Buy & Hold (3y)** | 1 | 100.0% | +$1,669.00 | — | — | — | — | — | — | — | — |
| **ETH/USDT Buy & Hold (3y)** | 1 | 0.0% | -$2,799.00 | — | — | — | — | — | — | — | — |
| **Cash / No-Trading Baseline (Post-Gate)** | 0 | — | **$0.00** | — | — | — | **$0.00** | **$0.00** | **0.00%** | **0.00** | **0.00** |

*\*`N/A`: `RealisticBacktester` aggregate output reports `total_trades`, `net_profit`, `roi_pct`, `max_drawdown_pct`, `profit_factor`, and `sharpe_ratio`; per-trade win-rate and Sortino breakdown were not persisted by the batch summary runner.*

---

## 2. Key Conclusions

1. **Every un-gated baseline strategy has negative expectancy over 3 years** (`-$4.50` to `-$10.23` per trade on `1h` bars) primarily due to overtrading (`219–360` trades) and transaction-cost drag (`0.20%` round-trip fee + `0.10%` slippage).
2. **After enabling `StrategyIntelligenceEngine`, `SignalQualityEngine` (`>=80`), `ExpectancyEngine`, and MTF gating**, the system defaults to the **Cash / No-Trading Baseline (`$0.00` loss, `0.00%` drawdown)** whenever no strategy passes validation — eliminating the `-$671.95` bleed observed in the first 72 hours.
3. **Post-optimization live paper trading metrics** will be populated once sufficient gated paper trades accumulate under the new rules.
