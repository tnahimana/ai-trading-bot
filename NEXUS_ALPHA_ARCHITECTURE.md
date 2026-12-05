# NEXUS ALPHA V4.0 — Architecture

- **Branch**: `feature/nexus-alpha-autonomous-agent-v4`
- **Orchestrator**: `NexusAlphaOrchestrator` (`ai-engine/app/nexus_alpha/agents.py`) coordinating 11 specialized structured agents via policy-based consensus (never majority vote).
- **Specialized Agents**: `MarketIntelligenceAgent`, `TechnicalAnalysisAgent`, `FundamentalAnalysisAgent`, `SentimentIntelligenceAgent`, `QuantitativePredictionAgent`, `StrategySelectionAgent`, `OpportunityDiscoveryAgent`, `TradeTimingAgent`, `PortfolioIntelligenceAgent`, `RiskIntelligenceAgent`, `PerformanceLearningAgent`.
- **Execution & Safety**: `AutonomousAlphaExecutionService` (`ai-engine/app/nexus_alpha/execution_service.py`) enforces atomic capital reservation, signal expiration revalidation, idempotent `client_order_id`, order reconciliation before retry, HTTP 451 broker suspension, and `GLOBAL_LIVE_TRADING_ENABLED=false`.
- **Persistence & UI**: 19 MySQL/SQLite tables (`2026_12_05_000012_create_nexus_alpha_tables.php`) + Livewire `NexusAlphaCenter` (`/nexus-alpha`).
