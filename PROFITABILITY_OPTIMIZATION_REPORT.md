# Profitability Optimization Report — NEXUS ALPHA V4.0

- **Transaction Cost Drag Finding**: On `\$1,000` accounts, high-frequency intraday FX strategies (`65–74` trades over 3 months) incurred `\$10.38–\$14.18` in spread/commission/swap costs, turning gross edge negative.
- **Optimization Outcome**: Selecting lower-frequency swing structures (`fx_swing` `13` trades, `\$4.78` total cost on `EUR/USD`) and disabling unvalidated intraday strategies (`fx_trend_following`, `fx_pullback`, `fx_session_breakout`, `fx_momentum`) improved OOS net profitability while keeping max drawdown under `1.2%`.
- **Capital Protection**: Under `0.25%` risk/trade and `1.0x` max leverage, all tested strategies remained well below the `8.0%` portfolio drawdown ceiling (except `fx_trend_following` on choppy `USD/JPY` at `8.86%`, which remains disabled).
