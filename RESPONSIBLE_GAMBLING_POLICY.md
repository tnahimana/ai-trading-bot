# Odds Analysis, Daily Prediction & Responsible Gambling Policy

- **Odds & EV (`ai-engine/app/sports/odds_and_ev.py`)**:
  - `Implied probability = 1 / Decimal odds`
  - `Bookmaker margin = Sum(implied) - 1`
  - `Fair odds = 1 / Calibrated model probability`
  - `EV = P(win) * (odds - 1) - P(loss)` (handles pushes/voids; rejects stale odds, high margin, high uncertainty, and unverified longshots).
- **Daily Prediction System (`DailyPredictionService`)**: Uses `Africa/Kigali` for user-facing schedules/reports while storing internal timestamps in `UTC`. Never forces a minimum tip count.
- **Responsible Gambling Policy**:
  - `SPORTS_REAL_MONEY_BETTING_ENABLED=false` enforced across config, database, UI, and `VirtualBettingSimulator`.
  - Fixed-stake virtual bankroll only; martingale and loss-recovery staking are prohibited.
  - No prediction is ever labeled guaranteed, risk-free, or certain.
