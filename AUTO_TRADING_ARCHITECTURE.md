# AUTONOMOUS TRADE INITIATION ARCHITECTURE V2.0

**Date:** 2026-12-04  
**Branch:** `feature/autonomous-trade-initiation-v2`

---

## 1. Pipeline Overview

```
Market Data (1h/15m + 4h/1d MTF)
  -> MarketOpportunityScanner (Liquidity, Spread, Regime, Correlation)
  -> Multi-Timeframe Confirmation (Completed Candles Only)
  -> Strategy Selection (Trend, Pullback, Breakout, MeanReversion, RelativeStrength)
  -> EntryTimingEngine (12-State Lifecycle + Peak-Chase Guard + TTL)
  -> EntryOpportunityScore (0-100 Weighted Heuristic)
  -> ExpectancyEngine (Calibrated P(win) * AvgWin - P(loss) * AvgLoss - Costs > Margin)
  -> Priority Ranker (Expected Net Return / Downside * Score)
  -> RiskEngine (0.25% risk/trade, 40% max exposure, 2-loss cooldown, 1%/3%/8% limits)
  -> CapitalAllocationEngine (Atomic Async Capital Reservation)
  -> OrderExecutionEngine (Market/Limit + Precision + Idempotent ClientOrderId)
  -> Autonomous Trading Center UI (/autonomous) + Structured Rejections DB
```

## 2. Entry State Machine (`EntryState`)
`DISCOVERED` → `ANALYZING` → `WATCHLIST` → `WAITING_FOR_CONFIRMATION` → `READY_TO_ENTER` → `RISK_APPROVED` → `ORDER_SUBMITTED` → `PARTIALLY_FILLED` → `FILLED` (or `REJECTED` / `EXPIRED` / `CANCELLED`).
