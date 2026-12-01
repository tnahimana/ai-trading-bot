from datetime import datetime, timezone
from decimal import Decimal
import pandas as pd

from app.agents.advisory import MonitoringAgent, TradingExplanationAgent
from app.core.config import TradingMode
from app.exchange.filters import ExchangeFilter, ExchangeFilterValidator
from app.execution.executor import ExecutionService
from app.indicators.technical import compute_all_indicators
from app.regimes.classifier import MarketRegime, RegimeClassifier
from app.risk.engine import PortfolioState, RiskEngine
from app.strategies.base import SignalType, StrategyDecision


def test_end_to_end_pipeline_from_candles_to_idempotent_paper_execution():
    # 1. Build causal indicators on historical candles
    rows = []
    price = 50000.0
    for i in range(120):
        phase = i % 10
        delta = 220.0 if phase < 6 else -150.0
        open_p = price
        close_p = price + delta
        rows.append(
            {
                "open": open_p,
                "high": max(open_p, close_p) * 1.004,
                "low": min(open_p, close_p) * 0.996,
                "close": close_p,
                "volume": 250.0 + (i % 5) * 20.0,
            }
        )
        price = close_p

    df = compute_all_indicators(pd.DataFrame(rows))
    assessment = RegimeClassifier().classify(df, spread_bps=Decimal("3.5"), orderbook_depth_usdt=Decimal("500000"))
    assert assessment.regime in (MarketRegime.STRONG_BULL, MarketRegime.WEAK_BULL, MarketRegime.SIDEWAYS)

    # 2. Construct deterministic candidate decision
    last_close = Decimal(str(round(float(df.iloc[-1]["close"]), 2)))
    atr_val = Decimal(str(round(float(df.iloc[-1]["atr_14"]), 2)))
    decision = StrategyDecision(
        symbol="BTC/USDT",
        signal=SignalType.BUY,
        strategy_code="trend_following",
        market_regime=assessment.regime,
        confidence=Decimal("0.81"),
        expected_net_return=Decimal("0.032"),
        estimated_downside_risk=Decimal("0.012"),
        entry_price=last_close,
        stop_loss_price=last_close - Decimal("2") * atr_val,
        take_profit_price=last_close + Decimal("4.5") * atr_val,
        indicators={"rsi_14": round(float(df.iloc[-1]["rsi_14"]), 2)},
        explanation="E2E validated trend signal",
    )

    # 3. Deterministic Risk + Exchange Filter + Paper Execution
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
    risk_engine = RiskEngine(filter_validator=validator)
    exec_svc = ExecutionService(risk_engine=risk_engine, mode=TradingMode.PAPER)

    now = datetime.now(timezone.utc)
    portfolio = PortfolioState(
        total_equity_usdt=Decimal("10000.00"),
        available_balance_usdt=Decimal("10000.00"),
        peak_equity_usdt=Decimal("10000.00"),
        daily_pnl_usdt=Decimal("0.00"),
        weekly_pnl_usdt=Decimal("0.00"),
        open_positions_symbols=[],
    )

    approval, order = exec_svc.execute_entry("e2e-signal-001", decision, portfolio, now, now)
    assert approval.approved is True
    assert order is not None
    assert order.status == "filled"

    # 4. Restart recovery / idempotency check
    _, replay_order = exec_svc.execute_entry("e2e-signal-001", decision, portfolio, now, now)
    assert replay_order is not None
    assert replay_order.client_order_id == order.client_order_id

    # 5. Read-only advisory agents
    explanation = TradingExplanationAgent().explain(decision)
    monitoring = MonitoringAgent().inspect(consecutive_losses=0, drawdown_pct=Decimal("0.0"), stale_feed=False)
    assert explanation.advisory_only is True
    assert "HEALTHY" in monitoring.summary
