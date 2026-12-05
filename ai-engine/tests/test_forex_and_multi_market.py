"""Comprehensive unit tests for Nexus AI Trader 3.0 Forex & multi-market components."""

from datetime import datetime, timezone
from decimal import Decimal
import numpy as np
import pandas as pd
import pytest

from app.brokers.adapters import (
    BrokerOrderRequest,
    DerivDemoAdapter,
    ExnessMT5Adapter,
    InstrumentSpec,
    MarketTick,
    MarketType,
    OandaAdapter,
    PaperTradingAdapter,
)
from app.core.config import settings
from app.forex.backtester import ForexBacktestConfig, ForexBacktester
from app.forex.multi_market_risk import (
    AdaptiveCapitalAllocationEngine,
    GlobalRiskManagementEngine,
    MultiMarketOpportunityScoreEngine,
    OpenPositionExposure,
    PortfolioCorrelationEngine,
    UnifiedPositionManagementEngine,
)
from app.forex.regime_and_sizing import (
    ForexPositionSizingEngine,
    ForexRegime,
)
from app.forex.sessions_and_calendar import (
    EconomicEvent,
    EconomicIntelligenceEngine,
    ForexSession,
    ForexSessionEngine,
)
from app.forex.strategies import (
    CurrencyStrengthCalculator,
    FxTrendFollowingStrategy,
    build_default_forex_strategies,
)


def _eurusd_spec() -> InstrumentSpec:
    return InstrumentSpec(
        symbol="EUR/USD",
        market=MarketType.FOREX,
        base_currency="EUR",
        quote_currency="USD",
        pip_size=Decimal("0.0001"),
        tick_size=Decimal("0.00001"),
        contract_size=Decimal("100000"),
        min_qty=Decimal("0.01"),
        qty_step=Decimal("0.01"),
        price_precision=5,
        qty_precision=2,
        commission_bps=Decimal("0.35"),
        financing_rate_daily=Decimal("0.00015"),
        supports_short=True,
    )


def _usdjpy_spec() -> InstrumentSpec:
    return InstrumentSpec(
        symbol="USD/JPY",
        market=MarketType.FOREX,
        base_currency="USD",
        quote_currency="JPY",
        pip_size=Decimal("0.01"),
        tick_size=Decimal("0.001"),
        contract_size=Decimal("100000"),
        min_qty=Decimal("0.01"),
        qty_step=Decimal("0.01"),
        price_precision=3,
        qty_precision=2,
        commission_bps=Decimal("0.35"),
        financing_rate_daily=Decimal("0.00015"),
        supports_short=True,
    )


def _trending_df(direction: str = "up", bars: int = 80) -> pd.DataFrame:
    t = np.arange(bars, dtype=float)
    step = 0.00025 if direction == "up" else -0.00025
    # Alternating +2/-1 pattern creates a realistic trend with pullbacks and RSI ~55-65 (up) or ~35-45 (down)
    wave = np.where((t % 3) == 2, -step * 1.4, step * 1.4)
    close = 1.0800 + np.cumsum(wave)
    # Ensure final bar continues in the dominant trend direction
    close[-1] = close[-2] + step * 1.5
    high = close + 0.0005
    low = close - 0.0005
    return pd.DataFrame(
        {
            "open": close - 0.0001,
            "high": high,
            "low": low,
            "close": close,
            "volume": np.full(bars, 1500.0),
        }
    )


def test_pip_calculation_and_position_sizing_with_leverage_cap():
    spec = _eurusd_spec()
    sizer = ForexPositionSizingEngine()
    # Account $10,000, 0.25% risk ($25), SL = 25 pips (0.0025), 1x max leverage = $10,000 notional
    # 0.09 lots = 9,000 units = $9,765 notional <= $10,000
    result = sizer.calculate(
        spec=spec,
        account_equity_usd=Decimal("10000"),
        risk_pct=Decimal("0.0025"),
        entry_price=Decimal("1.0850"),
        stop_loss_price=Decimal("1.0825"),
        quote_to_usd_rate=Decimal("1.0"),
        max_leverage=Decimal("1.0"),
    )
    assert result.approved is True
    assert result.pip_value_per_lot_usd == Decimal("10.0000")
    assert result.lots == Decimal("0.09")
    assert result.units == Decimal("9000")


def test_jpy_pip_value_and_currency_conversion():
    spec = _usdjpy_spec()
    sizer = ForexPositionSizingEngine()
    # 1 USD = 150 JPY => pip_val_usd = (100000 * 0.01) / 150 = $6.6667/lot
    result = sizer.calculate(
        spec=spec,
        account_equity_usd=Decimal("10000"),
        risk_pct=Decimal("0.0025"),
        entry_price=Decimal("150.00"),
        stop_loss_price=Decimal("149.50"),
        quote_to_usd_rate=Decimal("1.0") / Decimal("150.0"),
        max_leverage=Decimal("1.0"),
    )
    assert result.approved is True
    assert result.pip_value_per_lot_usd == Decimal("6.6667")
    assert result.units > Decimal("0")


def test_long_and_short_forex_pnl_spread_commission_and_financing():
    long_net = UnifiedPositionManagementEngine.calculate_net_pnl_usd(
        side="buy",
        entry_price=1.0800,
        exit_price=1.0850,
        quantity=10000.0,
        quote_to_usd_rate=1.0,
        commission_usd=0.76,
        financing_usd=1.62,
        spread_cost_usd=1.20,
    )
    assert long_net == pytest.approx(46.42, abs=0.01)

    short_net = UnifiedPositionManagementEngine.calculate_net_pnl_usd(
        side="sell",
        entry_price=1.0850,
        exit_price=1.0810,
        quantity=10000.0,
        quote_to_usd_rate=1.0,
        commission_usd=0.76,
        financing_usd=0.50,
        spread_cost_usd=1.20,
    )
    assert short_net == pytest.approx(37.54, abs=0.01)

    swap_fee = UnifiedPositionManagementEngine.calculate_overnight_financing_usd(
        notional_usd=10000.0,
        daily_financing_rate=0.00015,
        nights_held=1,
        is_triple_swap_wednesday=True,
    )
    assert swap_fee == pytest.approx(4.50, abs=0.01)


def test_dst_session_transitions_and_weekend_closure():
    engine = ForexSessionEngine()

    overlap = engine.evaluate(datetime(2026, 7, 15, 14, 0, tzinfo=timezone.utc))
    assert overlap.primary_session == ForexSession.LONDON_NY_OVERLAP
    assert overlap.market_open is True

    weekend = engine.evaluate(datetime(2026, 7, 18, 12, 0, tzinfo=timezone.utc))
    assert weekend.primary_session == ForexSession.WEEKEND_CLOSED
    assert weekend.market_open is False

    # 17:10 America/New_York in winter (EST = UTC-5) -> 22:10 UTC
    rollover = engine.evaluate(datetime(2026, 1, 14, 22, 10, tzinfo=timezone.utc))
    assert rollover.primary_session == ForexSession.ROLLOVER
    assert rollover.is_rollover is True


def test_economic_event_blackout_and_anti_lookahead():
    cal = EconomicIntelligenceEngine(pre_minutes=30, post_minutes=30, max_calendar_age_hours=6)
    now_utc = datetime(2026, 7, 15, 12, 20, tzinfo=timezone.utc)
    nfp = EconomicEvent(
        event_name="US Non-Farm Payrolls",
        currency="USD",
        scheduled_utc=datetime(2026, 7, 15, 12, 30, tzinfo=timezone.utc),
        published_utc=datetime(2026, 7, 15, 12, 30, tzinfo=timezone.utc),
        importance="high",
    )
    future_cpi = EconomicEvent(
        event_name="US CPI",
        currency="USD",
        scheduled_utc=datetime(2026, 7, 16, 12, 30, tzinfo=timezone.utc),
        published_utc=datetime(2026, 7, 16, 12, 30, tzinfo=timezone.utc),
        importance="high",
    )

    check = cal.check_entry_allowed(
        symbol="EUR/USD",
        events=[nfp, future_cpi],
        now_utc=now_utc,
        last_calendar_sync_utc=datetime(2026, 7, 15, 12, 0, tzinfo=timezone.utc),
    )
    assert check.allowed is False
    assert "news window" in check.reason.lower()

    published = cal.filter_published_events([nfp, future_cpi], decision_ts_utc=now_utc)
    assert published == []


def test_correlated_usd_exposure_and_global_2fx_2crypto_limits():
    corr = PortfolioCorrelationEngine(max_single_currency_exposure_pct=40.0)
    existing = [
        OpenPositionExposure("EUR/USD", MarketType.FOREX, "buy", notional_usd=700.0, risk_usd=2.5, strategy="fx_trend_following")
    ]
    cand = OpenPositionExposure("GBP/USD", MarketType.FOREX, "buy", notional_usd=700.0, risk_usd=2.5, strategy="fx_pullback")
    ok, reason = corr.check_new_position(cand, existing, total_equity_usd=2000.0)
    assert ok is False
    assert "USD" in reason

    risk_mgr = GlobalRiskManagementEngine(
        max_total_positions=4,
        max_forex_positions=2,
        max_crypto_positions=2,
        global_live_trading_enabled=False,
        forex_live_trading_enabled=False,
        crypto_live_trading_enabled=False,
    )
    two_fx = [
        OpenPositionExposure("EUR/USD", MarketType.FOREX, "buy", notional_usd=400.0, risk_usd=2.5, strategy="fx_trend_following"),
        OpenPositionExposure("USD/JPY", MarketType.FOREX, "sell", notional_usd=400.0, risk_usd=2.5, strategy="fx_pullback"),
    ]
    fx_3 = OpenPositionExposure("AUD/USD", MarketType.FOREX, "buy", notional_usd=100.0, risk_usd=2.5, strategy="fx_swing")
    d_fx = risk_mgr.evaluate_trade(fx_3, two_fx, market_equity_usd=1000.0)
    assert d_fx.approved is False
    assert "Max Forex positions" in d_fx.reason

    cr_1 = OpenPositionExposure("BTC/USDT", MarketType.CRYPTO, "buy", notional_usd=200.0, risk_usd=2.5, strategy="trend_following")
    d_cr = risk_mgr.evaluate_trade(cr_1, two_fx, market_equity_usd=1000.0)
    assert d_cr.approved is True

    d_live = risk_mgr.evaluate_trade(cr_1, [], market_equity_usd=1000.0, is_live_order=True)
    assert d_live.approved is False
    assert "GLOBAL_LIVE_TRADING_ENABLED" in d_live.reason

    oanda = OandaAdapter(practice=False)
    assert oanda.health_check()["live_enabled"] is False
    live_res = oanda.submit_order(
        BrokerOrderRequest(client_order_id="live-1", symbol="EUR/USD", side="BUY", order_type="market", quantity=Decimal("100"))
    )
    assert live_res.status == "rejected"
    assert "live trading disabled" in live_res.message.lower()

    deriv = DerivDemoAdapter(app_id="1089", demo=False)
    assert deriv.to_deriv_symbol("EUR/USD") == "frxEURUSD"
    deriv_live = deriv.submit_order(
        BrokerOrderRequest(client_order_id="deriv-1", symbol="EUR/USD", side="BUY", order_type="market", quantity=Decimal("100"))
    )
    assert deriv_live.status == "rejected"
    assert "live trading disabled" in deriv_live.message.lower()

    exness = ExnessMT5Adapter(demo=False)
    assert exness.to_exness_symbol("EUR/USD") == "EURUSD"
    payload = exness.build_metaapi_trade_payload(
        BrokerOrderRequest(client_order_id="ex-1", symbol="EUR/USD", side="BUY", order_type="market", quantity=Decimal("0.01"), stop_loss=Decimal("1.08"), take_profit=Decimal("1.09"))
    )
    assert payload["actionType"] == "ORDER_TYPE_BUY"
    assert payload["symbol"] == "EURUSD"
    exness_live = exness.submit_order(
        BrokerOrderRequest(client_order_id="exness-1", symbol="EUR/USD", side="BUY", order_type="market", quantity=Decimal("100"))
    )
    assert exness_live.status == "rejected"
    assert "live trading disabled" in exness_live.message.lower()

    spot_spec = InstrumentSpec("BTC/USDT", MarketType.CRYPTO, "BTC", "USDT", Decimal("0.01"), Decimal("0.01"), Decimal("1"), Decimal("0.001"), Decimal("0.001"), 2, 3, Decimal("10"), Decimal("0"), supports_short=False)
    spot_adapter = PaperTradingAdapter(market=MarketType.CRYPTO, specs={"BTC/USDT": spot_spec})
    spot_adapter.set_tick(MarketTick("BTC/USDT", Decimal("90000"), Decimal("90010"), datetime.now(timezone.utc)))
    short_spot = spot_adapter.submit_order(BrokerOrderRequest("sp-1", "BTC/USDT", "SELL", "market", Decimal("0.01")))
    assert short_spot.status == "rejected"
    assert "short" in short_spot.message.lower()


def test_independent_allocations_scoring_and_strategies():
    alloc = AdaptiveCapitalAllocationEngine(forex_balance_usd=1000.0, crypto_balance_usd=1000.0)
    assert alloc.total_capital_usd == 2000.0
    eq = alloc.allocate(mode="equal")
    assert eq["forex_usd"] == 1000.0
    assert eq["crypto_usd"] == 1000.0

    rp = alloc.allocate(mode="risk_parity", forex_volatility=0.01, crypto_volatility=0.03)
    assert rp["forex_weight"] > rp["crypto_weight"]

    score = MultiMarketOpportunityScoreEngine.score(
        confidence=0.80, risk_reward=2.5, regime_alignment=0.90, spread_cost_ratio=0.02, news_safe=True
    )
    assert 70.0 <= score <= 100.0
    assert MultiMarketOpportunityScoreEngine.score(0.9, 3.0, 1.0, 0.01, news_safe=False) == 0.0

    strategies = build_default_forex_strategies()
    assert len(strategies) == 7

    up_df = _trending_df("up", bars=80)
    down_df = _trending_df("down", bars=80)
    calc = CurrencyStrengthCalculator(lookback_bars=24)
    strengths = calc.calculate({"EUR/USD": up_df, "GBP/USD": down_df})
    assert strengths["EUR"] > strengths["GBP"]

    sig_up = FxTrendFollowingStrategy().generate_signal("EUR/USD", up_df, ForexRegime.STRONG_BULL)
    assert sig_up is not None and sig_up.side == "buy"

    sig_down = FxTrendFollowingStrategy().generate_signal("EUR/USD", down_df, ForexRegime.STRONG_BEAR)
    assert sig_down is not None and sig_down.side == "sell"


def test_forex_backtester_and_internal_forex_status_endpoint():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    assert client.get("/internal/v1/forex/status").status_code == 401
    resp = client.get(
        "/internal/v1/forex/status",
        headers={"X-Internal-Token": settings.internal_api_token},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["forex_ready"] is True
    assert body["live_trading_enabled"] is False
    assert len(body["strategies"]) == 7

    unit_spec = InstrumentSpec(
        symbol="EUR/USD",
        market=MarketType.FOREX,
        base_currency="EUR",
        quote_currency="USD",
        pip_size=Decimal("0.0001"),
        tick_size=Decimal("0.00001"),
        contract_size=Decimal("1"),
        min_qty=Decimal("10"),
        qty_step=Decimal("1"),
        price_precision=5,
        qty_precision=2,
        commission_bps=Decimal("0.35"),
        financing_rate_daily=Decimal("0.00015"),
        supports_short=True,
    )
    bt = ForexBacktester(ForexBacktestConfig(initial_capital_usd=1000.0, risk_per_trade_pct=0.0025))
    metrics = bt.run(unit_spec, _trending_df("up", bars=120), FxTrendFollowingStrategy(), warmup_bars=60)
    assert metrics.strategy_name == "fx_trend_following"
    assert metrics.max_drawdown_pct <= 8.0
