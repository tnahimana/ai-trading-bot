# Market Intelligence & Strategy Validation Report

- **Market Regime Engine**: `MarketRegimeIntelligenceEngine` classifies markets into 11 states (`strong_bullish_trend`, `weak_bullish_trend`, `strong_bearish_trend`, `weak_bearish_trend`, `sideways_consolidation`, `volatility_compression`, `high_volatility_expansion`, `low_liquidity`, `news_driven`, `abnormal_market`, `uncertain`).
- **Multi-Timeframe Anti-Lookahead**: `MultiTimeframeIntelligenceEngine.filter_completed_candles()` restricts all W1/D1/H4/H1/M15/M5 evaluations to `timestamp <= decision_ts_utc`.
- **Validated Strategies (Observed 3mo 1h FX + 1000-bar 1h Crypto)**:
  - `fx_swing` (`rr=2.5`) on `EUR/USD`: `+$22.63 (+2.26%)`, `PF=2.60`, `Sharpe=1.65`, `MaxDD=1.16%`, 4-fold WF OOS `+$17.56` (`validated=True`).
  - `fx_swing` (`rr=2.0`) on `GBP/USD`: 4-fold WF OOS `+$11.49 (+1.15%)`, `MaxDD=0.83%`, `validated=True`.
  - High-frequency intraday FX (`fx_trend_following`, `fx_pullback`, `fx_session_breakout`, `fx_momentum`) and Spot Crypto (`trend_following`, `ai_swing`) remain research-only due to negative OOS expectancy after costs.
