# Automated Test Report — NEXUS ALPHA V4.0

- **Laravel PHPUnit (`php artisan test`)**: **21 passed, 187 assertions, 0 failed** (`NexusBetAiTest`, `NexusAlphaTest`, `MultiMarketForexTest`, `PhaseOneSchemaAndDefaultsTest`, `PhaseTwoSecurityAndDashboardTest`, `ExampleTest`).
- **Frontend Asset Build (`npm run build`)**: Vite production build succeeded (`518ms`).
- **Python Pytest (`ai-engine/.venv/bin/pytest -v`)**: **59 passed, 0 failed** (`11.55s`, 1 `pytest-asyncio` deprecation warning) across all unit, API, backtesting, ML, risk, execution, Forex, NEXUS ALPHA V4.0, and NEXUS BET AI suites.
- **Live Trading Lock**: Verified `GLOBAL_LIVE_TRADING_ENABLED=false`, `FOREX_LIVE_TRADING_ENABLED=false`, `OandaAdapter(practice=False)` rejection, and `AutonomousAlphaExecutionService(..., is_live_broker=True)` rejection.
