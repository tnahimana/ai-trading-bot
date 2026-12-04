import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import numpy as np
import pandas as pd

from app.core.config import TradingMode, settings
from app.indicators.technical import compute_all_indicators
from app.initiation.orchestrator import AutoTradeInitiationService, ShadowMissedOpportunityEvaluator
from app.initiation.scoring import EntryOpportunityScore, RejectionCode
from app.initiation.timing_and_execution import (
    CapitalAllocationEngine,
    EntryState,
    EntryTimingEngine,
    OrderExecutionEngine,
)
from app.regimes.classifier import MarketRegime
from app.risk.engine import PortfolioState, RiskEngine, RiskPolicy
from app.strategies.base import SignalType, StrategyDecision
from app.strategies.v2_entries import IntelligentPullbackStrategy, RelativeStrengthMomentumStrategy
from app.worker import evaluate_sl_tp_exit


def _bull_df(n: int = 120) -> pd.DataFrame:
    closes = np.linspace(100.0, 140.0, n)
    return compute_all_indicators(pd.DataFrame({
        "open": closes - 0.3,
        "high": closes + 0.6,
        "low": closes - 0.5,
        "close": closes,
        "volume": np.full(n, 1500.0),
    }))


def _decision(
    symbol: str = "BTC/USDT",
    entry: str = "140.0",
    sl: str = "137.0",
    tp: str = "147.5",
    conf: str = "0.75",
    strategy_code: str = "pullback",
) -> StrategyDecision:
    return StrategyDecision(
        symbol=symbol,
        strategy_code=strategy_code,
        signal=SignalType.BUY,
        confidence=Decimal(conf),
        expected_net_return=Decimal("0.03"),
        estimated_downside_risk=Decimal("0.015"),
        entry_price=Decimal(entry),
        stop_loss_price=Decimal(sl),
        take_profit_price=Decimal(tp),
        market_regime=MarketRegime.STRONG_BULL,
        indicators={"adx_14": 28.0},
        explanation="V2 test signal",
    )


def _portfolio(**overrides) -> PortfolioState:
    base = dict(
        total_equity_usdt=Decimal("10000"),
        available_balance_usdt=Decimal("10000"),
        peak_equity_usdt=Decimal("10000"),
        daily_pnl_usdt=Decimal("0"),
        weekly_pnl_usdt=Decimal("0"),
        open_positions_symbols=[],
    )
    base.update(overrides)
    return PortfolioState(**base)


def test_v2_valid_opportunity_completes_lifecycle_and_prioritizes() -> None:
    svc = AutoTradeInitiationService(scorer=EntryOpportunityScore(threshold=65.0))
    df = _bull_df()
    now = datetime.now(timezone.utc)
    ev1 = svc.evaluate_candidate(_decision("BTC/USDT", tp="148.0"), df, _portfolio(), now, ai_probability=0.65, now_utc=now)
    ev2 = svc.evaluate_candidate(_decision("ETH/USDT", tp="152.0"), df, _portfolio(), now, ai_probability=0.70, now_utc=now)
    assert ev1.state == EntryState.RISK_APPROVED
    assert ev2.state == EntryState.RISK_APPROVED
    ranked = svc.prioritize([ev1, ev2])
    assert ranked[0].symbol == "ETH/USDT"


def test_v2_invalid_opportunities_rejected_with_structured_codes() -> None:
    svc = AutoTradeInitiationService(scorer=EntryOpportunityScore(threshold=70.0))
    df = _bull_df()
    now = datetime.now(timezone.utc)

    # Low liquidity
    low_liq = svc.evaluate_candidate(_decision(), df, _portfolio(), now, depth_usdt=1000.0, now_utc=now)
    assert low_liq.rejection_code == RejectionCode.LOW_LIQUIDITY

    # High spread
    hi_spr = svc.evaluate_candidate(_decision(), df, _portfolio(), now, spread_bps=50.0, now_utc=now)
    assert hi_spr.rejection_code == RejectionCode.HIGH_SPREAD

    # Negative expectancy
    neg_ev = svc.evaluate_candidate(_decision(tp="140.4"), df, _portfolio(), now, ai_probability=0.45, now_utc=now)
    assert neg_ev.rejection_code in (RejectionCode.NEGATIVE_EXPECTANCY, RejectionCode.SIGNAL_SCORE_TOO_LOW)

    # Daily loss limit blocks entry
    daily_hit = svc.evaluate_candidate(_decision(), df, _portfolio(daily_pnl_usdt=Decimal("-150")), now, ai_probability=0.65, now_utc=now)
    assert daily_hit.rejection_code == RejectionCode.DAILY_LOSS_LIMIT_REACHED

    # Stale market data blocked
    stale = svc.evaluate_candidate(_decision(), df, _portfolio(), now - timedelta(seconds=60), ai_probability=0.65, now_utc=now)
    assert stale.rejection_code == RejectionCode.STALE_MARKET_DATA


def test_v2_concurrent_workers_cannot_overspend_atomic_capital() -> None:
    async def _run() -> list[bool]:
        alloc = CapitalAllocationEngine(Decimal("1000"), Decimal("1000"))
        return await asyncio.gather(
            alloc.reserve("sig-1", Decimal("700")),
            alloc.reserve("sig-2", Decimal("700")),
        )

    results = asyncio.run(_run())
    assert sum(1 for r in results if r) == 1


def test_v2_idempotent_order_reconciliation_and_stale_signal_expiry() -> None:
    exec_engine = OrderExecutionEngine()
    assert exec_engine.register_client_order("cid-123", "SUBMITTED") is True
    assert exec_engine.register_client_order("cid-123", "SUBMITTED") is False
    assert exec_engine.get_order_status("cid-123") == "SUBMITTED"

    timing = EntryTimingEngine(signal_ttl_seconds=60)
    now = datetime.now(timezone.utc)
    assert timing.is_expired(now - timedelta(seconds=1), now) is True
    assert timing.is_expired(now + timedelta(seconds=30), now) is False


def test_v2_existing_positions_remain_managed_and_live_locked() -> None:
    # Even when entries are suspended, SL/TP management continues
    assert evaluate_sl_tp_exit(Decimal("95"), Decimal("98"), Decimal("110")) == "stop_loss"
    assert settings.trading_mode != TradingMode.LIVE or not settings.is_live_allowed
    assert settings.is_live_allowed is False


def test_v2_strategies_and_shadow_missed_opportunity() -> None:
    df = _bull_df()
    pb = IntelligentPullbackStrategy().evaluate("BTC/USDT", df, MarketRegime.STRONG_BULL)
    rs = RelativeStrengthMomentumStrategy().evaluate("ETH/USDT", df, MarketRegime.STRONG_BULL, benchmark_return_10=0.01)
    assert pb.strategy_code == "pullback"
    assert rs.strategy_code == "relative_strength"

    shadow = ShadowMissedOpportunityEvaluator.evaluate("BTC/USDT", "pullback", "SIGNAL_SCORE_TOO_LOW", Decimal("100"), df.tail(10))
    assert shadow.mfe_pct >= Decimal("0")
