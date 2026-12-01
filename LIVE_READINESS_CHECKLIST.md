# Nexus AI Trader — Live-Trading Readiness Checklist

> [!CAUTION]
> **Live trading is currently LOCKED (`TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`).**
> Do not unlock live trading until every item below is verified and signed off by an Administrator with 2FA.

## 1. Quantitative & Backtest Validation
- [ ] Minimum 3 years of historical Binance Spot candles ingested and validated for target pairs.
- [ ] Walk-forward out-of-sample backtest achieves positive net profit after fees, spread, and slippage.
- [ ] Out-of-sample Profit Factor > 1.5, Sharpe Ratio > 1.0, Max Drawdown < 10.0%.
- [ ] Monte Carlo 95th-percentile drawdown remains within risk tolerance.

## 2. Paper Trading & Spot Testnet Verification
- [ ] Minimum 14–30 days continuous paper trading and Binance Spot Testnet operation without critical risk violations.
- [ ] Zero duplicate orders, zero unhandled partial-fill discrepancies, and verified restart reconciliation.

## 3. Security & Risk Controls
- [ ] Binance Spot API key configured with **withdrawals disabled**, **futures/margin disabled**, and **IP allowlist** enabled.
- [ ] `CREDENTIAL_ENCRYPTION_KEY` rotated and stored securely outside source control.
- [ ] Admin 2FA enabled and verified; Emergency Stop button tested.
- [ ] Daily (`2%`), weekly (`5%`), and max drawdown (`10%`) circuit breakers verified.
