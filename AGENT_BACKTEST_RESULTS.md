# Agent Backtest Results — NEXUS ALPHA V4.0

## Forex (`ForexBacktester`, 3mo 1h, `\$1,000` Capital, `0.25%` Risk, `1.0x` Leverage)
- `EUR/USD`: `fx_swing` (`+\$22.63`, `PF=2.60`, `Sharpe=1.65`, `DD=1.16%`, `WF=+\$17.56`, **Validated**); `fx_mean_reversion` (`+\$3.56`, `DD=0.17%`); `fx_trend_following` (`-\$5.72`); `fx_pullback` (`-\$10.12`); `fx_momentum` (`-\$17.09`); `fx_session_breakout` (`-\$30.55`).
- `GBP/USD`: `fx_swing` (`+\$8.32`, `PF=2.29`, `DD=0.36%`, `WF(rr=2.0)=+\$11.49` **Validated**); `fx_momentum` (`-\$6.12`); `fx_pullback` (`-\$12.72`); `fx_trend_following` (`-\$16.76`); `fx_session_breakout` (`-\$29.15`).
- `USD/JPY`: `fx_mean_reversion` (`+\$8.23`, `PF=3.91`, `Sharpe=1.84`, `DD=0.28%`); `fx_momentum` (`-\$15.53`); `fx_swing` (`-\$19.75`); `fx_pullback` (`-\$60.49`); `fx_session_breakout` (`-\$71.81`); `fx_trend_following` (`-\$88.65`).

## Cryptocurrency (`RealisticBacktester`, 1000x 1h, `\$1,000` Capital, `0.10%` Fee, `5 bps` Slippage)
- `BTC/USDT` (Buy & Hold `-46.40%`): `mean_reversion` `\$0.00`; `ai_swing` `-\$3.80`; `breakout` `-\$5.04`; `trend_following` `-\$21.58`.
- `ETH/USDT` (Buy & Hold `-41.40%`): `breakout` `+\$1.33` (`PF=1.30`, `Sharpe=0.63`, `DD=0.56%`); `mean_reversion` `\$0.00`; `ai_swing` `-\$5.28`; `trend_following` `-\$16.22`.
