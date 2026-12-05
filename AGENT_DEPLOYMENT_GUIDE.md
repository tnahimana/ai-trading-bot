# AI Cost Analysis & Deployment Guide

## AI Cost Analysis (`CostEfficientLLMClient`)
- **Quant-First Execution**: Continuous market scanning, regime detection, indicator evaluation, opportunity scoring, and expectancy filtering execute deterministically in Python with **$0.00 LLM cost**.
- **LLM Usage Controls**: `CostEfficientLLMClient` (`ai-engine/app/nexus_alpha/agents.py`) enforces `daily_llm_budget_usd` (default `\$2.00/day`), SHA-256 response caching, `sanitize_untrusted_text` prompt-injection filtering, and automatic fallback to quantitative baseline if unavailable.
- **Database Tracking**: `agent_cost_tracking` records `tokens_used`, `estimated_cost_usd`, and `daily_budget_usd` per `usage_date`.

## Deployment Guide (`feature/nexus-alpha-autonomous-agent-v4`)
1. Run `cd backend && php artisan migrate` to apply `2026_12_05_000011_create_multi_market_forex_tables.php` and `2026_12_05_000012_create_nexus_alpha_tables.php`.
2. Run `cd backend && npm run build` for frontend assets.
3. Keep `GLOBAL_LIVE_TRADING_ENABLED=false`, `FOREX_LIVE_TRADING_ENABLED=false`, and `CRYPTO_LIVE_TRADING_ENABLED=false`.
4. Run Python worker (`ai-engine/app/worker.py`) under Supervisor/systemd; health is exposed via `GET /internal/v1/nexus-alpha/status` and `agent_health`.
