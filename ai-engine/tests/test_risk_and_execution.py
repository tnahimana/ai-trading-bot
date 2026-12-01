from datetime import datetime, timedelta, timezone
from decimal import Decimal
import pytest

from app.core.config import TradingMode
from app.exchange.filters import ExchangeFilter, ExchangeFilterValidator
from app.execution.executor import ExecutionService
from app.regimes.classifier import MarketRegime
from app.risk.engine import PortfolioState, RiskEngine
from app.strategies.base import SignalType, StrategyDecision


def _sample_buy_decision() -> StrategyDecision:
    return StrategyDecision(
        symbol="BTC/USDT",
        signal=SignalType.BUY,
        strategy_code="trend_following",
        market_regime=MarketRegime.STRONG_BULL,
        confidence=Decimal("0.80"),
        expected_net_return=Decimal("0.035"),
        estimated_downside_risk=Decimal("0.010"),
        entry_price=Decimal("50000.00"),
        stop_loss_price=Decimal("49500.00"),   # $500 risk per BTC
        take_profit_price=Decimal("51500.00"), # $1500 reward -> 3:1 R:R
        indicators={"rsi_14": 58.0},
        explanation="Test trend buy",
    )


def _healthy_portfolio() -> PortfolioState:
    return PortfolioState(
        total_equity_usdt=Decimal("10000.00"),
        available_balance_usdt=Decimal("9000.00"),
        peak_equity_usdt=Decimal("10000.00"),
        daily_pnl_usdt=Decimal("0.00"),
        weekly_pnl_usdt=Decimal("0.00"),
        open_positions_symbols=[],
    )


def test_risk_engine_position_sizing_and_caps():
    validator = ExchangeFilterValidator()
    validator.register(
        ExchangeFilter(
            symbol="BTC/USDT",
            min_qty=Decimal("0.00001"),
            max_qty=Decimal("100"),
            step_size=Decimal("0.00001"),
            tick_size=Decimal("0.01"),
            min_notional=Decimal("10"),
        )
    )
    engine = RiskEngine(filter_validator=validator)
    now = datetime.now(timezone.utc)

    # 0.5% of $10,000 = $50 risk. $50 / $500 SL distance = 0.10 BTC ($5000),
    # capped at 20% max allocation ($2000 / $50000 = 0.04 BTC).
    approval = engine.evaluate_entry(_sample_buy_decision(), _healthy_portfolio(), now, now)
    assert approval.approved is True
    assert approval.position_qty == Decimal("0.04000")
    assert approval.reward_to_risk_ratio == Decimal("3.00")


def test_risk_engine_blocks_stale_data_drawdown_cooldown_and_emergency_stop():
    engine = RiskEngine()
    now = datetime.now(timezone.utc)
    decision = _sample_buy_decision()

    # Stale market data (> 15s)
    stale = engine.evaluate_entry(decision, _healthy_portfolio(), now - timedelta(seconds=30), now)
    assert stale.approved is False
    assert "stale" in stale.reason.lower()

    # Emergency stop
    halted_port = PortfolioState(**{**_healthy_portfolio().__dict__, "emergency_stop_active": True})
    assert engine.evaluate_entry(decision, halted_port, now, now).approved is False

    # Max drawdown (10%)
    dd_port = PortfolioState(**{**_healthy_portfolio().__dict__, "total_equity_usdt": Decimal("8900.00")})
    assert engine.evaluate_entry(decision, dd_port, now, now).approved is False

    # Consecutive loss cooldown
    cd_port = PortfolioState(
        **{**_healthy_portfolio().__dict__, "consecutive_losses": 3, "last_loss_utc": now - timedelta(minutes=30)}
    )
    assert engine.evaluate_entry(decision, cd_port, now, now).approved is False

    # Duplicate symbol (averaging down prohibited)
    dup_port = PortfolioState(**{**_healthy_portfolio().__dict__, "open_positions_symbols": ["BTC/USDT"]})
    assert engine.evaluate_entry(decision, dup_port, now, now).approved is False


def test_execution_service_prevents_duplicate_orders_and_handles_partial_fills():
    engine = RiskEngine()
    exec_svc = ExecutionService(risk_engine=engine, mode=TradingMode.PAPER)
    now = datetime.now(timezone.utc)

    approval1, order1 = exec_svc.execute_entry("sig-abc-123", _sample_buy_decision(), _healthy_portfolio(), now, now)
    assert approval1.approved is True
    assert order1 is not None
    assert order1.status == "filled"

    # Replay with same idempotency key must NOT create a second order
    approval2, order2 = exec_svc.execute_entry("sig-abc-123", _sample_buy_decision(), _healthy_portfolio(), now, now)
    assert order2 is not None
    assert order2.client_order_id == order1.client_order_id

    # Partial fill reconciliation
    reconciled = exec_svc.reconcile_order(order1.client_order_id, Decimal("0.02000"), "partially_filled")
    assert reconciled is not None
    assert reconciled.filled_qty == Decimal("0.02000")
    assert reconciled.status == "partially_filled"


def test_execution_service_blocks_live_mode_by_default():
    with pytest.raises(PermissionError, match="Live execution is locked"):
        ExecutionService(risk_engine=RiskEngine(), mode=TradingMode.LIVE)
