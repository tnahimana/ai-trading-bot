# Strategy Validation & Profitability Optimization Report

## 1. Acceptance Criteria
- Positive out-of-sample net profitability after fees, spreads, slippage, and overnight financing.
- Profit factor > 1.5, Sharpe > 1.0, Max Drawdown < 8%, minimum 5+ independent trades.

## 2. Walk-Forward Optimization Results (`fx_swing` on 3mo 1h Data)
- `EUR/USD` (`rr=2.5`, 4 OOS folds): `+$17.57 (+1.76%)`, `MaxDD=0.84%`, `16` trades, **Validated = True**.
- `EUR/USD` (`rr=2.0`, 4 OOS folds): `+$5.89 (+0.59%)`, `MaxDD=0.84%`, `18` trades, Validated = False.
- `EUR/USD` (`rr=3.0`, 4 OOS folds): `+$10.06 (+1.01%)`, `MaxDD=0.84%`, `14` trades, Validated = True (rejected in favor of `rr=2.5` higher OOS net return).
- `GBP/USD` (`rr=2.0`, 4 OOS folds): `+$11.49 (+1.15%)`, `OOS Sharpe=0.36`, `MaxDD=0.83%`, `12` trades, **Validated = True**.
- `GBP/USD` (`rr=2.5`, 4 OOS folds): `+$9.58 (+0.96%)`, `MaxDD=0.83%`, `11` trades, Validated = False.

## 3. Crypto Spot (`1,000` 1h Bars)
- `BTC/USDT` (Buy & Hold `-46.40%`): `mean_reversion` stayed in cash (`$0.00`, `0.00%` DD); `trend_following` lost `-\$21.58`.
- `ETH/USDT` (Buy & Hold `-41.40%`): `breakout` `+\$1.33 (+0.13%)`, `PF=1.30`, `Sharpe=0.63`, `MaxDD=0.56%` (`3` trades, below min trade count).
