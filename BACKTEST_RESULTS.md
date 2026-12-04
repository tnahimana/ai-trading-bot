# BACKTEST RESULTS — NEXUS AI TRADER

**Date:** 2026-12-04  
**Engine:** `RealisticBacktester` (`app/backtesting/simulator.py`)  
**Dataset:** 3-Year `1h` Binance Spot History (`26,351` bars `BTC/USDT`, `26,290` bars `ETH/USDT`, `warmup_bars=200`)  
**Execution Assumptions:** `initial_capital=$10,000`, `slippage=5.0 bps`, next-bar execution delay, `min_trades_for_validation=10`

---

## 1. 3-Year Strategy Results & Transaction-Cost Stress Test (`0.1%` vs `0.2%` Fee)

### 1.1 `BTC/USDT` (Buy & Hold Benchmark: `+16.69%`)
| Strategy | Fee Rate | Trades | Net Profit | ROI % | Max Drawdown | Profit Factor | Sharpe | Validated |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `trend_following` | 0.10% | 341 | -$1,882.84 | -18.83% | 18.98% | 0.74 | -1.44 | **False** |
| `trend_following` | 0.20% | 341 | -$2,909.71 | -29.10% | 29.22% | 0.62 | -2.36 | **False** |
| `mean_reversion` | 0.10% | 56 | -$572.60 | -5.73% | 6.33% | 0.48 | -1.23 | **False** |
| `mean_reversion` | 0.20% | 56 | -$781.33 | -7.81% | 8.21% | 0.38 | -1.65 | **False** |
| `breakout` | 0.10% | 231 | -$1,039.92 | -10.40% | 11.16% | 0.76 | -1.02 | **False** |
| `breakout` | 0.20% | 231 | -$1,830.78 | -18.31% | 18.47% | 0.61 | -1.87 | **False** |
| `ai_swing` | 0.10% | 236 | -$1,307.33 | -13.07% | 14.82% | 0.79 | -0.95 | **False** |
| `ai_swing` | 0.20% | 236 | -$2,070.24 | -20.70% | 21.05% | 0.68 | -1.57 | **False** |

### 1.2 `ETH/USDT` (Buy & Hold Benchmark: `-27.99%`)
| Strategy | Fee Rate | Trades | Net Profit | ROI % | Max Drawdown | Profit Factor | Sharpe | Validated |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `trend_following` | 0.10% | 360 | -$1,865.21 | -18.65% | 21.98% | 0.80 | -1.15 | **False** |
| `trend_following` | 0.20% | 360 | -$2,931.19 | -29.31% | 31.26% | 0.70 | -1.93 | **False** |
| `mean_reversion` | 0.10% | 41 | -$286.07 | -2.86% | 5.06% | 0.73 | -0.47 | **False** |
| `mean_reversion` | 0.20% | 41 | -$443.74 | -4.44% | 6.03% | 0.62 | -0.73 | **False** |
| `breakout` | 0.10% | 219 | -$1,555.98 | -15.56% | 17.18% | 0.71 | -1.40 | **False** |
| `breakout` | 0.20% | 219 | -$2,262.00 | -22.62% | 23.62% | 0.60 | -2.11 | **False** |
| `ai_swing` | 0.10% | 239 | -$1,305.31 | -13.05% | 16.11% | 0.83 | -0.82 | **False** |
| `ai_swing` | 0.20% | 239 | -$2,035.38 | -20.35% | 22.13% | 0.74 | -1.34 | **False** |

---

## 2. Diagnostic Findings

- **None of the 4 baseline strategies passed the acceptance criteria (`PF > 1.5`, `Sharpe > 1.0`, `Net Profit > 0`) on 3-year `1h` data.**
- Doubling fees from `0.10%` to `0.20%` caused an additional `-$760` to `-$1,066` drag on high-frequency strategies (`trend_following`, `breakout`, `ai_swing` with 219–360 trades).
- Consistent with Section 18 ("If no strategy passes the validation requirements, keep the bot in research mode"), **live trading remains disabled (`LIVE_TRADING_ENABLED=false`)** and the autonomous worker enforces `select_best_backtested_strategy` + `SignalQualityEngine` + `ExpectancyEngine` + `StrategyIntelligenceEngine` to stay in cash until a validated edge is established.
