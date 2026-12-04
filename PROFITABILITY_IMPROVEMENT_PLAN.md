# PROFITABILITY IMPROVEMENT PLAN — NEXUS AI TRADER

**Date:** 2026-12-04  
**Branch:** `feat/profitability-optimization`  
**Current Posture:** `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false` (Research & Validation Mode)

---

## 1. Strategic Objective

Eliminate structural losses (`-$671.95` across 30 baseline trades) by fixing financial accounting precision, enforcing conservative deterministic risk controls, gating entries with multi-timeframe (`1d` / `4h` / `1h` / `15m`) regime confirmation, `SignalQualityEngine` (`0–100`), `ExpectancyEngine` (`EV > safety_margin`), and `StrategyIntelligenceEngine` (disabling persistently negative-expectancy strategies).

---

## 2. Implemented Improvements (Prioritized Order)

| Priority | Area | Implementation | Status |
|---|---|---|---|
| 1 | **Financial Calculation Accuracy** | `bcmath` decimal arithmetic in [PositionTerminationService.php](file:///Users/nahimana/Documents/workspace/ai-trading-bot/backend/app/Services/PositionTerminationService.php); fixed `SELL` order `total_fee` double-counting in both Laravel and [worker.py](file:///Users/nahimana/Documents/workspace/ai-trading-bot/ai-engine/app/worker.py). | Implemented & tested |
| 2 | **Capital Protection & Position Sizing** | Tightened `RiskPolicy` (`0.25%` risk/trade, `0.50%` cap, `1%` daily loss, `3%` weekly loss, `8%` max drawdown, `2` max positions, `40%` max total exposure, `2`-loss cooldown, `3`-loss strategy suspension, `6` max daily trades, `15m` min entry spacing, unrealized PnL included in loss limits). | Implemented & tested |
| 3 | **Market Regime & MTF Confirmation** | Added `WEAK_BEAR` regime and `confirm_multi_timeframe(df_4h, df_1d, btc_df_1h)` using completed candles only (`iloc[-2]`) in [classifier.py](file:///Users/nahimana/Documents/workspace/ai-trading-bot/ai-engine/app/regimes/classifier.py). | Implemented & tested |
| 4 | **Signal Quality Gate** | Added `SignalQualityEngine` (`threshold=80.0`) scoring regime, trend/MTF, volume, confidence, and R:R in [quality.py](file:///Users/nahimana/Documents/workspace/ai-trading-bot/ai-engine/app/strategies/quality.py). | Implemented & tested |
| 5 | **Positive Expectancy Gate** | Added `ExpectancyEngine` (`EV = P(win)*AvgWin - P(loss)*AvgLoss - Costs > 0.15%` safety margin) in [quality.py](file:///Users/nahimana/Documents/workspace/ai-trading-bot/ai-engine/app/strategies/quality.py). | Implemented & tested |
| 6 | **Exit & Trailing Stop Logic** | Added fee-adjusted break-even floor (`entry * 1.0035`) to `compute_trailing_stop()` and restricted `profit_lock` (`+0.30%`) to explicit short-term scalps (`short_exp is not None`). | Implemented & tested |
| 7 | **Strategy Intelligence & Opportunity Scanner** | Added `StrategyIntelligenceEngine` (disables strategies with negative expectancy over `>=5` trades) and `MarketOpportunityScanner` in [intelligence.py](file:///Users/nahimana/Documents/workspace/ai-trading-bot/ai-engine/app/strategies/intelligence.py). | Implemented & tested |
| 8 | **ML Calibration Gate** | Tightened champion selection to `brier_score <= 0.25` so uncalibrated overfit models (`Brier 0.435`) cannot remain champion over calibrated 3-year models (`Brier 0.201`). | Implemented |
| 9 | **AI Intelligence Agents & Dashboard** | Added 7 specialized read-only agents in [advisory.py](file:///Users/nahimana/Documents/workspace/ai-trading-bot/ai-engine/app/agents/advisory.py) and Loss Analysis / Capital Protection / Decision Transparency panels in [AiIntelligenceCenter.php](file:///Users/nahimana/Documents/workspace/ai-trading-bot/backend/app/Livewire/AiIntelligenceCenter.php). | Implemented & tested |

---

## 3. Acceptance Criteria Before Any Live Promotion

No strategy may leave `paper` mode until it achieves **all** targets out-of-sample over >=3 years:
- Positive net profit & positive expectancy after fees (`0.1%`–`0.2%`) + slippage (`5 bps`).
- Profit Factor `> 1.5`, Sharpe Ratio `> 1.0`, Max Drawdown `< 8%`.
- Outperforms Cash (`$0.00`), Simple EMA Crossover, and Buy-and-Hold risk-adjusted benchmarks.

**Current Recommendation:** Keep `TRADING_MODE=paper` and `LIVE_TRADING_ENABLED=false` because baseline strategies failed 3-year OOS validation (`PF 0.48–0.83`).
