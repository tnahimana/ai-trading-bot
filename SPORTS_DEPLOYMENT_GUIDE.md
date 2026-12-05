# NEXUS BET AI — Backtest, Performance, Cost & Deployment Summary

- **Backtesting (`SportsPredictionBacktestingEngine`)**: Tracks Brier score, ROI %, total staked, net profit, and max drawdown on chronological historical odds/results. No historical live-provider backtest is fabricated while external API keys (`SPORTS_DATA_API_KEY`, `SPORTS_ODDS_API_KEY`) are unconfigured.
- **AI Cost Optimization**: Statistical & ML probability calculations execute locally (`\$0.00` LLM cost); `SportsNewsAgent` sanitizes untrusted headlines via `SentimentSanitizer.sanitize`.
- **Deployment (`SPORTS_DEPLOYMENT_GUIDE.md` notes)**:
  1. Run `php artisan migrate` to create all 32 `sports_*` tables.
  2. Run `npm run build`.
  3. Keep `SPORTS_REAL_MONEY_BETTING_ENABLED=false`.
  4. Configure `SPORTS_DATA_API_KEY` and `SPORTS_ODDS_API_KEY` in `/sports` → Data Providers.
