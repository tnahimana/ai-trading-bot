# NEXUS BET AI — Before-and-After Prediction Performance Report

**Dataset:** `760` real English Premier League matches (`2023–24` & `2024–25` from `football-data.co.uk/mmz4281/{2324,2425}/E0.csv`) with real Bet365 (`B365H/D/A`) and Pinnacle closing (`PSCH/D/A`) decimal odds.  
**Evaluation Split:** Strictly causal rolling features (`last 10` matches + Elo); ML trained on matches `[100:570]`, evaluated on **untouched final holdout** `[570:760]` (`190` matches).  
**Real-Money Betting:** `SPORTS_REAL_MONEY_BETTING_ENABLED=false` (strictly locked off).

---

## 1. Untouched Holdout Model Comparison (`190` Real EPL Matches)

| Model | Accuracy | Log Loss | Brier (Home) | ECE (Home) | Bets (`EV>=4%`) | Sim ROI | Max DD | Avg CLV |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bookmaker_devigged` (Benchmark) | **57.4%** | **0.9550** | **0.1985** | 0.0704 | 0 | +0.00% | 0.00% | +0.00% |
| `calibrated_ensemble` | **55.8%** | 0.9816 | 0.2083 | 0.0642 | 114 | -14.79% | 34.36% | -3.43% |
| `calibrated_lr` | 54.2% | **0.9766** | 0.2072 | **0.0382** | 139 | -17.56% | 44.44% | -2.54% |
| `elo` | 54.2% | 0.9837 | **0.2052** | 0.0542 | 107 | -14.16% | 25.65% | -3.88% |
| `poisson` | 53.7% | 0.9985 | 0.2168 | 0.0873 | 141 | -14.92% | 24.74% | -2.95% |
| `dixon_coles` | 53.7% | 1.0005 | 0.2157 | 0.0724 | 133 | -16.46% | 21.89% | -2.50% |
| `calibrated_rf` | 52.6% | 0.9920 | 0.2092 | 0.0504 | 156 | -20.63% | 47.48% | -3.53% |
| `calibrated_gbdt` | 49.5% | 1.0092 | 0.2185 | 0.0718 | 168 | -16.18% | 42.60% | -4.97% |

---

## 2. Audit Findings & Implemented Fixes (Before vs. After)

1. **Overconfident Value-Bet Firing (`-14.79%` to `-20.63%` ROI, `-2.5%` to `-4.9%` CLV)**:
   - **Before**: Un-gated `EV >= 4%` fired `107–168` bets even though every model's OOS `LogLoss` (`0.9766–1.0092`) trailed the sharp de-vigged Bet365 benchmark (`0.9550`), causing `-14.16%` to `-20.63%` simulated ROI and `21.89%–47.48%` drawdown.
   - **After**: Implemented `MarketReliabilityGuard` (`ai-engine/app/sports/champion_challenger.py`) which automatically disables value-betting on any competition/market whose OOS `LogLoss` does not beat `bookmaker_devigged` (`0.9550`) or whose `ECE > 0.08`. This enforces the **no-betting baseline (`0.00%` ROI, `0.00%` Max Drawdown)** until richer features (lineups, injuries, multi-season xG) beat market LogLoss.
2. **Feature Scaling & Convergence**: Wrapped `LogisticRegression` in `StandardScaler` (`make_pipeline`) in `SportsModelTrainingEngine` (`ai-engine/app/sports/models.py`), eliminating `lbfgs` convergence warnings.
3. **Champion-vs-Challenger & Daily Performance Reports**: Added `SportsChampionChallengerEngine` (promotes `calibrated_ensemble` over `dixon_coles_v1` on improved `LogLoss` `0.9816 < 1.0005` and `Brier` `0.2083 < 0.2157`, subject to admin approval) and `DailyPerformanceReportGenerator`.
