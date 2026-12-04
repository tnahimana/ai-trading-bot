# MISSED OPPORTUNITY ANALYSIS — NEXUS AI TRADER V2.0

**Date:** 2026-12-04  
**Module:** `ShadowMissedOpportunityEvaluator` ([orchestrator.py](file:///Users/nahimana/Documents/workspace/ai-trading-bot/ai-engine/app/initiation/orchestrator.py))

---

## 1. Shadow Evaluation Design

Rejected signals are evaluated in isolation without risking capital using `ShadowMissedOpportunityEvaluator.evaluate(...)`, which computes:
- `hypothetical_net_pnl_pct`: Forward close return minus round-trip fees (`0.20%`)
- `mfe_pct`: Maximum Favorable Excursion across the forward window
- `mae_pct`: Maximum Adverse Excursion across the forward window
- Persisted to `signal_rejections.shadow_hypothetical_pnl_pct`, `shadow_mfe_pct`, and `shadow_mae_pct`.

## 2. Governance Rule

Thresholds (`EntryOpportunityScore`, `ExpectancyEngine` safety margin) are **never** relaxed based solely on hindsight from a single missed winner; any threshold adjustment requires independent out-of-sample walk-forward validation.
