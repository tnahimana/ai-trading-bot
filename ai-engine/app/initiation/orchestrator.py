from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
import pandas as pd

from app.initiation.scoring import EntryOpportunityScore, OpportunityScoreResult, RejectionCode
from app.initiation.timing_and_execution import (
    CapitalAllocationEngine,
    EntryState,
    EntryTimingEngine,
    OrderExecutionEngine,
    OrderExecutionPlan,
)
from app.regimes.classifier import MarketRegime, RegimeClassifier
from app.risk.engine import PortfolioState, RiskApproval, RiskEngine
from app.strategies.base import SignalType, StrategyDecision
from app.strategies.quality import ExpectancyEngine, ExpectancyResult


@dataclass(frozen=True)
class EvaluatedOpportunity:
    symbol: str
    strategy_code: str
    decision: StrategyDecision
    regime: MarketRegime
    state: EntryState
    score_result: OpportunityScoreResult
    expectancy: ExpectancyResult
    risk_approval: RiskApproval | None
    execution_plan: OrderExecutionPlan | None
    rejection_code: RejectionCode | None
    rejection_reason: str
    priority_rank: float
    expires_at: datetime


@dataclass(frozen=True)
class ShadowEvaluation:
    symbol: str
    strategy_code: str
    rejection_code: str
    hypothetical_net_pnl_pct: Decimal
    mfe_pct: Decimal
    mae_pct: Decimal


class ShadowMissedOpportunityEvaluator:
    """Evaluates rejected signals in isolation using subsequent candle highs/lows/closes."""

    @staticmethod
    def evaluate(
        symbol: str,
        strategy_code: str,
        rejection_code: str,
        entry_price: Decimal,
        forward_df: pd.DataFrame,
        fee_round_trip: Decimal = Decimal("0.0020"),
    ) -> ShadowEvaluation:
        if forward_df.empty or entry_price <= Decimal("0"):
            return ShadowEvaluation(symbol, strategy_code, rejection_code, Decimal("0"), Decimal("0"), Decimal("0"))
        ep = float(entry_price)
        max_hi = float(forward_df["high"].max())
        min_lo = float(forward_df["low"].min())
        last_close = float(forward_df["close"].iloc[-1])

        mfe = Decimal(str(round(((max_hi - ep) / ep) * 100.0, 4)))
        mae = Decimal(str(round(((min_lo - ep) / ep) * 100.0, 4)))
        net_ret = Decimal(str(round((((last_close - ep) / ep) - float(fee_round_trip)) * 100.0, 4)))
        return ShadowEvaluation(symbol, strategy_code, rejection_code, net_ret, mfe, mae)


class AutoTradeInitiationService:
    """Coordinates discovery, MTF confirmation, scoring, expectancy, timing, prioritization, and atomic sizing."""

    def __init__(
        self,
        classifier: RegimeClassifier | None = None,
        scorer: EntryOpportunityScore | None = None,
        expectancy_engine: ExpectancyEngine | None = None,
        timing_engine: EntryTimingEngine | None = None,
        risk_engine: RiskEngine | None = None,
        execution_engine: OrderExecutionEngine | None = None,
    ) -> None:
        self.classifier = classifier or RegimeClassifier()
        self.scorer = scorer or EntryOpportunityScore(threshold=70.0)
        self.expectancy_engine = expectancy_engine or ExpectancyEngine()
        self.timing_engine = timing_engine or EntryTimingEngine()
        self.risk_engine = risk_engine or RiskEngine()
        self.execution_engine = execution_engine or OrderExecutionEngine()

    def evaluate_candidate(
        self,
        decision: StrategyDecision,
        df_ind: pd.DataFrame,
        portfolio: PortfolioState,
        market_data_ts: datetime,
        ai_probability: float = 0.56,
        mtf_aligned: bool = True,
        spread_bps: float = 5.0,
        depth_usdt: float = 100_000.0,
        now_utc: datetime | None = None,
    ) -> EvaluatedOpportunity:
        now = now_utc or datetime.now(timezone.utc)
        regime = decision.market_regime
        exp_empty = ExpectancyResult(False, ai_probability, Decimal("0"), Decimal("0"), Decimal("0"), Decimal("0.002"), Decimal("0.001"), Decimal("0"), Decimal("0"), "Not evaluated.")

        if decision.signal != SignalType.BUY:
            sc = self.scorer.score(decision, regime)
            return EvaluatedOpportunity(decision.symbol, decision.strategy_code, decision, regime, EntryState.REJECTED, sc, exp_empty, None, None, RejectionCode.MARKET_REGIME_UNFAVORABLE, decision.explanation, 0.0, now)

        timing = self.timing_engine.evaluate(
            df_ind,
            spread_bps=spread_bps,
            depth_usdt=depth_usdt,
            is_breakout=(decision.strategy_code == "breakout"),
            now_utc=now,
        )
        if timing.rejection_code is not None:
            sc = self.scorer.score(decision, regime)
            return EvaluatedOpportunity(decision.symbol, decision.strategy_code, decision, regime, timing.state, sc, exp_empty, None, None, timing.rejection_code, timing.reason, 0.0, timing.expires_at)

        if not timing.ready:
            sc = self.scorer.score(decision, regime, mtf_aligned=mtf_aligned, timing_quality=timing.timing_quality, ai_probability=ai_probability)
            return EvaluatedOpportunity(decision.symbol, decision.strategy_code, decision, regime, timing.state, sc, exp_empty, None, None, None, timing.reason, 0.0, timing.expires_at)

        adx_val = float(df_ind.iloc[-1].get("adx_14", 20.0) or 20.0) if not df_ind.empty else 20.0
        vol = float(df_ind.iloc[-1].get("volume", 1.0) or 1.0) if not df_ind.empty else 1.0
        vol_sma = float(df_ind["volume"].tail(20).mean()) if len(df_ind) >= 20 else vol
        vol_ratio = (vol / vol_sma) if vol_sma > 0 else 1.0

        sc = self.scorer.score(
            decision,
            regime,
            mtf_aligned=mtf_aligned,
            adx=adx_val,
            volume_ratio=vol_ratio,
            spread_bps=spread_bps,
            depth_usdt=depth_usdt,
            timing_quality=timing.timing_quality,
            ai_probability=ai_probability,
        )
        if not sc.passed:
            return EvaluatedOpportunity(decision.symbol, decision.strategy_code, decision, regime, EntryState.REJECTED, sc, exp_empty, None, None, RejectionCode.SIGNAL_SCORE_TOO_LOW, sc.reason, 0.0, timing.expires_at)

        exp_res = self.expectancy_engine.evaluate(decision, calibrated_prob_win=ai_probability)
        if not exp_res.approved:
            return EvaluatedOpportunity(decision.symbol, decision.strategy_code, decision, regime, EntryState.REJECTED, sc, exp_res, None, None, RejectionCode.NEGATIVE_EXPECTANCY, exp_res.reason, 0.0, timing.expires_at)

        if self.timing_engine.is_expired(timing.expires_at, now):
            return EvaluatedOpportunity(decision.symbol, decision.strategy_code, decision, regime, EntryState.EXPIRED, sc, exp_res, None, None, RejectionCode.SIGNAL_EXPIRED, "Signal expired before risk evaluation.", 0.0, timing.expires_at)

        approval = self.risk_engine.evaluate_entry(decision, portfolio, market_data_ts, now)
        if not approval.approved:
            r_code = self._map_risk_rejection(approval.reason)
            return EvaluatedOpportunity(decision.symbol, decision.strategy_code, decision, regime, EntryState.REJECTED, sc, exp_res, approval, None, r_code, approval.reason, 0.0, timing.expires_at)

        plan = self.execution_engine.plan_order(decision.symbol, decision.entry_price, approval.position_qty, Decimal(str(spread_bps)))
        if not plan.approved:
            return EvaluatedOpportunity(decision.symbol, decision.strategy_code, decision, regime, EntryState.REJECTED, sc, exp_res, approval, plan, RejectionCode.EXCHANGE_MINIMUM_NOTIONAL, plan.reason, 0.0, timing.expires_at)

        downside = max(0.005, float(exp_res.expected_downside))
        rank = round((float(exp_res.expected_net_return) / downside) * sc.total_score, 4)
        return EvaluatedOpportunity(
            decision.symbol,
            decision.strategy_code,
            decision,
            regime,
            EntryState.RISK_APPROVED,
            sc,
            exp_res,
            approval,
            plan,
            None,
            "Approved for execution.",
            rank,
            timing.expires_at,
        )

    @staticmethod
    def prioritize(candidates: list[EvaluatedOpportunity]) -> list[EvaluatedOpportunity]:
        approved = [c for c in candidates if c.state == EntryState.RISK_APPROVED]
        return sorted(approved, key=lambda c: c.priority_rank, reverse=True)

    @staticmethod
    def _map_risk_rejection(reason: str) -> RejectionCode:
        low = reason.lower()
        if "stale" in low:
            return RejectionCode.STALE_MARKET_DATA
        if "daily loss" in low:
            return RejectionCode.DAILY_LOSS_LIMIT_REACHED
        if "cooldown" in low:
            return RejectionCode.COOLDOWN_ACTIVE
        if "exposure" in low or "simultaneous" in low or "already open" in low:
            return RejectionCode.MAXIMUM_EXPOSURE_REACHED
        if "balance" in low or "equity" in low:
            return RejectionCode.INSUFFICIENT_BALANCE
        if "filter" in low or "minimum" in low:
            return RejectionCode.EXCHANGE_MINIMUM_NOTIONAL
        return RejectionCode.STRATEGY_DISABLED
