# NEXUS BET AI — Architecture

- **Branch**: `feature/nexus-bet-ai-prediction-engine`
- **Isolation**: Completely separate from Forex/Crypto tables (`sports_*` prefix), separate Python package (`ai-engine/app/sports/`), separate API (`GET /internal/v1/sports/status`), and separate UI (`/sports`, `/sports/match`).
- **Statistical & ML Engine (`ai-engine/app/sports/models.py`)**: `PoissonMatchModel`, `DixonColesModel`, `FootballEloEngine`, `SportsModelTrainingEngine` (chronological leak-free split + `CalibratedClassifierCV`).
- **Odds & EV Engine (`ai-engine/app/sports/odds_and_ev.py`)**: `OddsIntelligenceEngine`, `ValueBetDetectionEngine`, `PredictionQualityEngine`, `AccumulatorAnalysisEngine`.
- **Orchestrator & Simulator (`ai-engine/app/sports/orchestrator.py`)**: `NexusBetOrchestrator` (10 specialized structured agents), `DailyPredictionService` (`Africa/Kigali`), `SportsPredictionBacktestingEngine`, `VirtualBettingSimulator` (`SPORTS_REAL_MONEY_BETTING_ENABLED=false`).
- **Database & Dashboard**: 32 `sports_*` tables (`2026_12_05_000015_create_nexus_bet_ai_tables.php`) + Livewire `SportsHub` (`/sports`) & `MatchIntelligence` (`/sports/match`).
