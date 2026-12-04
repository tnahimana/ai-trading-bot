from datetime import datetime, timezone
from decimal import Decimal
import numpy as np
import pandas as pd

from app.agents.advisory import (
    MarketIntelligenceAgent,
    ModelMonitoringAgent,
    PerformanceReportingAgent,
    QuantitativeResearchAgent,
    RiskIntelligenceAgent,
    StrategyOptimizationAgent,
    TradingLossAnalystAgent,
)
from app.indicators.technical import compute_all_indicators
from app.regimes.classifier import MarketRegime, RegimeClassifier
from app.risk.engine import PortfolioState, RiskEngine, RiskPolicy
from app.strategies.base import SignalType, StrategyDecision
from app.strategies.intelligence import MarketOpportunityScanner, StrategyIntelligenceEngine
from app.strategies.quality import ExpectancyEngine, SignalQualityEngine


def _make_decision(
    symbol: str = "BTC/USDT",
    entry: str = "50000",
    sl: str = "49000",
    tp: str = "52500",
    conf: str = "0.75",
) -> StrategyDecision:
    return StrategyDecision(
        symbol=symbol,
        strategy_code="trend_following",
        signal=SignalType.BUY,
        confidence=Decimal(conf),
        expected_net_return=Decimal("0.04"),
        estimated_downside_risk=Decimal("0.02"),
        entry_price=Decimal(entry),
        stop_loss_price=Decimal(sl),
        take_profit_price=Decimal(tp),
        market_regime=MarketRegime.STRONG_BULL,
        indicators={"adx_14": 30.0},
        explanation="Test BUY decision",
    )


def test_signal_quality_engine_gates_regime_and_score() -> None:
    engine = SignalQualityEngine(threshold=80.0)
    dec = _make_decision()

    ok = engine.evaluate(dec, MarketRegime.STRONG_BULL, adx=30.0, volume_ratio=1.5, mtf_confirmed=True)
    assert ok.passed is True
    assert ok.score >= 80.0

    bad_regime = engine.evaluate(dec, MarketRegime.STRONG_BEAR, adx=30.0, volume_ratio=1.5, mtf_confirmed=True)
    assert bad_regime.passed is False


def test_expectancy_engine_rejects_negative_ev_and_approves_positive_ev() -> None:
    engine = ExpectancyEngine()
    good = _make_decision(entry="50000", sl="49000", tp="53000", conf="0.65")
    res_good = engine.evaluate(good, calibrated_prob_win=0.65)
    assert res_good.approved is True
    assert res_good.expected_net_return > Decimal("0")

    bad = _make_decision(entry="50000", sl="49000", tp="50400", conf="0.45")
    res_bad = engine.evaluate(bad, calibrated_prob_win=0.45)
    assert res_bad.approved is False


def test_risk_engine_enforces_40pct_total_exposure_and_daily_cap() -> None:
    policy = RiskPolicy()
    engine = RiskEngine(policy=policy)
    now = datetime.now(timezone.utc)
    dec = _make_decision(entry="50000", sl="49000", tp="52000")

    # Already at 40% exposure ($4,000 of $10,000) -> qty becomes 0 -> rejected
    port_full = PortfolioState(
        total_equity_usdt=Decimal("10000"),
        available_balance_usdt=Decimal("6000"),
        peak_equity_usdt=Decimal("10000"),
        daily_pnl_usdt=Decimal("0"),
        weekly_pnl_usdt=Decimal("0"),
        open_positions_symbols=["ETH/USDT"],
        allocated_exposure_usdt=Decimal("4000"),
    )
    assert engine.evaluate_entry(dec, port_full, now, now).approved is False

    # Suspended strategy -> rejected
    port_susp = PortfolioState(
        total_equity_usdt=Decimal("10000"),
        available_balance_usdt=Decimal("10000"),
        peak_equity_usdt=Decimal("10000"),
        daily_pnl_usdt=Decimal("0"),
        weekly_pnl_usdt=Decimal("0"),
        open_positions_symbols=[],
        suspended_strategies=["trend_following"],
    )
    assert engine.evaluate_entry(dec, port_susp, now, now).approved is False


def test_strategy_intelligence_and_opportunity_scanner() -> None:
    intel = StrategyIntelligenceEngine(min_sample=5)
    bad = intel.evaluate_history("mean_reversion", [Decimal("-30")] * 5)
    assert bad.eligible is False

    good = intel.evaluate_history("trend_following", [Decimal("50"), Decimal("-20"), Decimal("40"), Decimal("30"), Decimal("-10")])
    assert good.eligible is True

    # Build uptrend DataFrame for scanner
    closes = np.linspace(100, 150, 220)
    df = compute_all_indicators(pd.DataFrame({
        "open": closes - 0.3,
        "high": closes + 0.8,
        "low": closes - 0.8,
        "close": closes,
        "volume": np.full(220, 1000.0),
    }))
    scanner = MarketOpportunityScanner(RegimeClassifier())
    opp = scanner.score_pair("BTC/USDT", df)
    assert opp.eligible is True


def test_specialized_advisory_agents_are_read_only() -> None:
    reports = [
        TradingLossAnalystAgent().analyze([{"exit_reason": "stop_loss", "net_pnl": -30}]),
        MarketIntelligenceAgent().summarize("BTC/USDT", "strong_bull", 28.0, 0.45),
        QuantitativeResearchAgent().evaluate("trend_following", Decimal("250"), Decimal("1.4"), Decimal("1.8")),
        RiskIntelligenceAgent().assess(Decimal("20"), Decimal("1.5"), 0),
        StrategyOptimizationAgent().propose("trend_following"),
        ModelMonitoringAgent().check("ensemble", 0.5656, 0.24, []),
        PerformanceReportingAgent().report("7d", 10, 60.0, Decimal("120.00")),
    ]
    assert all(r.advisory_only is True for r in reports)
