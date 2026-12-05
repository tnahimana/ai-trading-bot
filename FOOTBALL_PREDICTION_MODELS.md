# Football Prediction Models & Validation

## Statistical & ML Models (`ai-engine/app/sports/models.py`)
- `PoissonMatchModel` & `DixonColesModel` (`rho=-0.10`): Derive mutually consistent `1X2` (summing to `1.0`), `Over/Under 1.5/2.5/3.5`, `BTTS Yes/No`, `Double Chance`, `Draw No Bet`, and `Correct Score` distributions from a single normalized scoreline matrix.
- `FootballEloEngine`: Dynamic ratings with home advantage (`+65`) and goal-difference multiplier.
- `SportsModelTrainingEngine`: Strict chronological `kickoff_utc` split (`70%` train / `15%` val / `15%` test) with `CalibratedClassifierCV` across `LogisticRegression`, `RandomForestClassifier`, and `HistGradientBoostingClassifier` (evaluated by Brier score and log loss).
*(Note: `xgboost` requires `libomp` on macOS and runs in the Linux Docker image with `libgomp1`.)*
