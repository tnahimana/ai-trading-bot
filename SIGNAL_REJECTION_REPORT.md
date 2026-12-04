# SIGNAL REJECTION REPORT — NEXUS AI TRADER V2.0

**Date:** 2026-12-04  
**Module:** `app/initiation/scoring.py` (`RejectionCode`) & `signal_rejections` table

---

## 1. Structured Rejection Taxonomy (18 Codes)

Every rejected opportunity is persisted with `symbol`, `strategy_code`, `market_regime`, `opportunity_score`, `ai_probability`, `expected_net_return`, `entry_state`, `rejection_code`, `rejection_reason`, `threshold_value`, `observed_value`, and `evaluated_at`:

- `MARKET_REGIME_UNFAVORABLE` (e.g. `strong_bear`, `high_volatility`, `low_liquidity`, `abnormal`, or MTF `4h`/`1d` downtrend)
- `INSUFFICIENT_AI_CONFIDENCE`, `NEGATIVE_EXPECTANCY`, `SIGNAL_SCORE_TOO_LOW`
- `INSUFFICIENT_BALANCE`, `MAXIMUM_EXPOSURE_REACHED`, `DAILY_LOSS_LIMIT_REACHED`, `COOLDOWN_ACTIVE`
- `HIGH_SPREAD`, `LOW_LIQUIDITY`, `EXCESSIVE_VOLATILITY`, `STALE_MARKET_DATA`
- `DUPLICATE_SIGNAL`, `EXCHANGE_MINIMUM_NOTIONAL`, `STRATEGY_DISABLED`, `MODEL_DEGRADATION`, `EXCHANGE_UNAVAILABLE`, `SIGNAL_EXPIRED`

## 2. Live Rejection Observations (Current Market)

During the `2026-12-04 10:40 UTC` server audit across all 5 active pairs (`BTC/USDT`, `ETH/USDT`, `BNB/USDT`, `SOL/USDT`, `XRP/USDT`), `100%` of candidate cycles were legitimately rejected due to:
1. **`MARKET_REGIME_UNFAVORABLE`**: `BNB/USDT` and `XRP/USDT` in `strong_bear` (`1h`); `BTC/USDT` in `high_volatility` (`mean_reversion` disabled).
2. **`NEGATIVE_EXPECTANCY`**: `ETH/USDT`, `SOL/USDT`, `BTC/USDT 15m` in `sideways` consolidation where all candidate backtests yielded `<= $0.00` net profit.
