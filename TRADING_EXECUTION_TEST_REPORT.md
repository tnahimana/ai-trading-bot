# TRADING EXECUTION TEST REPORT — NEXUS AI TRADER V2.0

**Date:** 2026-12-04  
**Test Suites:** Laravel PHPUnit (`php artisan test`) + AI Engine Pytest (`.venv/bin/pytest -v`)

---

## 1. Executed Test Summary

| Suite | Total | Passed | Failed | Assertions / Notes |
|---|---:|---:|---:|---|
| **Laravel (`php artisan test`)** | 14 | **14** | 0 | 84 assertions (schema, RBAC, dashboards, security, vault) |
| **AI Engine (`pytest -v`)** | 40 | **40** | 0 | All V1 + V2.0 autonomous initiation, risk, ML, and execution tests |

## 2. Section 20 Required Scenarios Verified

- `test_v2_valid_opportunity_completes_lifecycle_and_prioritizes`: Valid signals reach `RISK_APPROVED` and rank by risk-adjusted expectancy.
- `test_v2_invalid_opportunities_rejected_with_structured_codes`: Verifies `LOW_LIQUIDITY`, `HIGH_SPREAD`, `NEGATIVE_EXPECTANCY`, `DAILY_LOSS_LIMIT_REACHED`, and `STALE_MARKET_DATA`.
- `test_v2_concurrent_workers_cannot_overspend_atomic_capital`: `asyncio.gather` confirms `CapitalAllocationEngine` allows only 1 of 2 competing `$700` reservations on `$1,000` balance.
- `test_v2_idempotent_order_reconciliation_and_stale_signal_expiry`: Duplicate `client_order_id` blocked; expired `expires_at` detected.
- `test_v2_existing_positions_remain_managed_and_live_locked`: SL/TP monitoring stays active when entries are suspended; `is_live_allowed` is `False`.
- `test_client_backoff_spot_only_filters_and_orderbook_imbalance` & `test_execution_service_blocks_live_mode_by_default`: HTTP 451 / live execution lock verified.
