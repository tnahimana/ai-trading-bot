# ENTRY STRATEGY ANALYSIS — NEXUS AI TRADER V2.0

**Date:** 2026-12-04  
**Modules:** `app/strategies/baseline.py` & `app/strategies/v2_entries.py`

---

## 1. Independent Entry Strategy Modules

| Strategy | Code | Target Regimes | Core Entry Logic |
|---|---|---|---|
| **Strategy A: Trend Following** | `trend_following` | `strong_bull`, `weak_bull` | EMA50 > EMA200, MACD momentum, ADX >= 20, ATR-scaled SL/TP |
| **Strategy B: Intelligent Pullback** | `pullback` | `strong_bull`, `weak_bull` | Bullish macro (`close > ema200`), retracement to EMA21/EMA50, RSI recovery (`36–58`), bullish candle |
| **Strategy C: Breakout** | `breakout` | `strong_bull`, `weak_bull`, `sideways` | Volatility compression breakout with volume expansion & false-breakout guard |
| **Strategy D: Mean Reversion** | `mean_reversion` | `sideways` | Bollinger Band %B + RSI oversold + EMA200 macro floor; disabled in strong bear/high vol |
| **Strategy E: Relative-Strength Momentum** | `relative_strength` | `strong_bull`, `weak_bull`, `sideways` | Outperformance vs BTC (`ret_10 - btc_ret_10 > 0.8%`), bounded RSI (`50–70`), positive MACD |

## 2. Empirical 3-Year `1h` Performance (`BTC/USDT` & `ETH/USDT`)

- Un-gated baseline strategies (`trend_following`, `mean_reversion`, `breakout`, `ai_swing`) produced negative net returns (`-$286.07` to `-$1,882.84`, PF `0.48–0.83`) over 3 years due to fee/slippage drag on frequent entries (`41–360` trades).
- Therefore, all strategies remain gated behind `select_best_backtested_strategy`, `EntryOpportunityScore`, `ExpectancyEngine`, `EntryTimingEngine`, and `RiskEngine`, keeping `TRADING_MODE=paper` and `LIVE_TRADING_ENABLED=false`.
