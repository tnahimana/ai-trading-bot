# MULTI-MARKET ARCHITECTURE — NEXUS AI TRADER 3.0

**Date:** 2026-12-05  
**Branch:** `feature/nexus-3-multi-market`

---

## 1. Universal Broker & Market Abstraction (`app/brokers/`)

- `BrokerAdapter` (ABC): Defines uniform contracts for `get_tick()`, `get_candles()`, `get_account_info()`, `get_instrument_spec()`, `submit_order()`, `modify_order()`, `cancel_order()`, `get_positions()`, `get_open_orders()`, `reconcile_order()`, `is_market_open()`, and `health_check()`.
- Concrete Adapters:
  - `BinanceSpotAdapter`: Spot-only crypto REST/WebSocket adapter (`HTTP 451` geo-restriction safe fallback).
  - `ForexBrokerAdapter` / `ForexDemoAdapter`: Broker-agnostic Forex REST & demo execution adapter.
  - `OandaAdapter`: Official OANDA v20 REST/practice adapter (eligible regions, no Windows dependency).
  - `MetaTrader5Adapter`: Optional adapter interface for dedicated Windows MT5 terminal worker (not required on Ubuntu when REST API is used).
  - `PaperTradingAdapter`: Realistic simulated multi-market execution (bid/ask spread, commissions, slippage, partial fills, financing).

## 2. Forex Intelligence & Strategy Stack (`app/forex/`)

- `ForexSessionEngine`: DST-aware (`zoneinfo`) Sydney, Tokyo, London, New York, London-NY overlap, weekend closure, and rollover detection.
- `EconomicIntelligenceEngine`: Tracks macro releases with strict `published_at <= decision_ts` anti-lookahead guard and configurable `15–30m` pre/post high-impact blackout windows.
- `ForexMarketRegimeEngine`: 10-state regime classifier (`strong_bull`, `strong_bear`, `weak_bull`, `weak_bear`, `sideways`, `low_volatility`, `high_volatility`, `news_driven`, `abnormal_spread`, `uncertain`).
- **7 Modular Strategies:** `fx_trend_following` (long/short), `fx_pullback`, `fx_session_breakout`, `fx_mean_reversion`, `fx_momentum`, `fx_swing`, and `fx_currency_strength`.
- `ForexPositionSizingEngine` & `PortfolioCorrelationEngine`: Pip-value sizing, USD/base/quote exposure aggregation, and anti-double-counting.
- `GlobalRiskManagementEngine` & `AdaptiveCapitalAllocationEngine`: Independent `$1,000` Forex + `$1,000` Crypto paper portfolios, `0.25%` risk/trade, `1%` daily / `3%` weekly / `8%` drawdown, `2` Forex + `2` Crypto max positions (`4` total), `1x` max effective leverage, and `LIVE_TRADING_ENABLED=false`.
