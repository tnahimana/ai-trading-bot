# Autonomous Agent Implementation (`NEXUS ALPHA V4.0`)

- **Core Modules**:
  - `ai-engine/app/nexus_alpha/schemas.py` — `NexusAlphaConfig`, `NexusAlphaDecision` (27-field validated schema), `SupportedAction`, `AgentAssessment`.
  - `ai-engine/app/nexus_alpha/scoring_and_breakers.py` — `MarketRegimeIntelligenceEngine` (11 states), `MultiTimeframeIntelligenceEngine` (anti-lookahead completed-candle filtering), `AlphaOpportunityScoreEngine` (25/15/15/15/10/10/10 weights), `PositiveExpectancyFilter`, `PersistentCircuitBreakerManager`.
  - `ai-engine/app/nexus_alpha/agents.py` — 11 specialized agents, `CostEfficientLLMClient`, and `NexusAlphaOrchestrator`.
  - `ai-engine/app/nexus_alpha/execution_service.py` — `AutonomousAlphaExecutionService`.
- **Runtime Hooks**:
  - `ai-engine/app/main.py`: `GET /internal/v1/nexus-alpha/status` (token-authenticated).
  - `ai-engine/app/worker.py`: `run_nexus_alpha_cycle()` with `_NEXUS_ALPHA_LOCK` preventing overlapping executions and persisting heartbeats into `agent_health`.
- **Dashboard**: `backend/app/Livewire/NexusAlphaCenter.php` & `backend/resources/views/livewire/nexus-alpha-center.blade.php` (`/nexus-alpha`).
