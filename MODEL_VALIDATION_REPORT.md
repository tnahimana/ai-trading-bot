# MODEL VALIDATION REPORT — NEXUS AI TRADER

**Date:** 2026-12-04  
**Training Dataset:** `BTC/USDT` `1h` (`26,286` feature rows from 3-year history)  
**Target Definition:** Binary probability of positive **fee-adjusted** net return over forward horizon  
**Validation Method:** Chronological train/validation/test split with purge gap + PSI drift check (`DriftDetector`)

---

## 1. Model Comparison: Before (Dec 1 Small Sample) vs. After (Dec 4 3-Year Retrain)

### 1.1 After 3-Year Retrain (`26,286` rows, `2026-12-04 00:24:05 UTC`)
| Model Name | Algorithm | OOS ROC-AUC | Brier Score | Drifted Features | Status |
|---|---|---:|---:|---:|---|
| `Nexus-ensemble-1h` | `ensemble` | **0.565646** | **0.200767** | 0 | Calibrated Candidate |
| `Nexus-random_forest-1h` | `random_forest` | 0.564852 | 0.200633 | 0 | Calibrated Candidate |
| `Nexus-logistic_regression-1h` | `logistic_regression` | 0.561767 | 0.200784 | 0 | Calibrated Candidate |
| `Nexus-lightgbm-1h` | `lightgbm` | 0.561259 | 0.201113 | 0 | Calibrated Candidate |
| `Nexus-xgboost-1h` | `xgboost` | 0.559727 | 0.201345 | 0 | Calibrated Candidate |

### 1.2 Previous Run (`2026-12-01 10:44:24 UTC`, Small Sample)
| Model Name | Algorithm | OOS ROC-AUC | Brier Score | Issue Identified |
|---|---|---:|---:|---|
| `Nexus-random_forest-1h` | `random_forest` | 0.824176 | **0.434882** | Severe overfit / miscalibration (`Brier > 0.25`) |
| `Nexus-xgboost-1h` | `xgboost` | 0.593407 | 0.282727 | Elevated Brier score |
| `Nexus-ensemble-1h` | `ensemble` | 0.478022 | 0.290319 | Worse than random on small sample |

---

## 2. Key Audit Fix

- **Champion Selection Defect Fixed:** `refresh_best_ai_champion()` in [worker.py](file:///Users/nahimana/Documents/workspace/ai-trading-bot/ai-engine/app/worker.py) previously allowed `brier_score <= 0.45`, which kept the poorly calibrated `2026-12-01` `random_forest` (`Brier 0.434882`) as `champion` over the `2026-12-04` 3-year `ensemble` (`Brier 0.200767`). Tightened the threshold to `brier_score <= 0.25`.
- **Economic Reality:** An OOS ROC-AUC of `0.5656` provides only a modest directional edge; therefore `ExpectancyEngine` subtracts an explicit `5%` uncertainty penalty before approving any trade.
