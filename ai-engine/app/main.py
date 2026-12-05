from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal
from fastapi import Depends, FastAPI
from fastapi.responses import PlainTextResponse
import pandas as pd
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel

from app.backtesting.simulator import BacktestConfig, RealisticBacktester
from app.core.config import TradingMode, settings
from app.core.logging import configure_logging, logger
from app.core.security import verify_internal_auth
from app.exchange.binance_client import BinanceSpotClient
from app.exchange.filters import ExchangeFilter, ExchangeFilterValidator
from app.forex.regime_and_sizing import ForexRegime
from app.forex.sessions_and_calendar import ForexSessionEngine
from app.forex.strategies import build_default_forex_strategies
from app.nexus_alpha.schemas import NexusAlphaConfig
from app.nexus_alpha.scoring_and_breakers import AlphaRegime
from app.sports.providers import SUPPORTED_FOOTBALL_COMPETITIONS, SportsBetConfig
from app.regimes.classifier import MarketRegime
from app.risk.engine import PortfolioState, RiskEngine
from app.strategies.base import SignalType, StrategyDecision
from app.strategies.baseline import (
    AiSwingStrategy,
    BreakoutStrategy,
    MeanReversionStrategy,
    TrendFollowingStrategy,
)

REQUEST_COUNT = Counter("nexus_ai_requests_total", "Total HTTP requests", ["endpoint"])


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    logger.info(
        "ai_engine_started",
        trading_mode=settings.trading_mode.value,
        live_trading_enabled=settings.live_trading_enabled,
    )
    yield
    logger.info("ai_engine_stopped")


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health() -> dict:
    REQUEST_COUNT.labels(endpoint="/health").inc()
    return {
        "status": "ok",
        "service": "nexus-ai-engine",
        "trading_mode": settings.trading_mode.value,
        "live_trading_enabled": settings.live_trading_enabled,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/metrics")
async def metrics() -> PlainTextResponse:
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/internal/v1/status", dependencies=[Depends(verify_internal_auth)])
async def internal_status() -> dict:
    REQUEST_COUNT.labels(endpoint="/internal/v1/status").inc()
    return {
        "engine_ready": True,
        "trading_mode": settings.trading_mode.value,
        "live_allowed": settings.is_live_allowed,
        "risk_limits": {
            "default_risk_per_trade_pct": str(settings.default_risk_per_trade_pct),
            "max_risk_per_trade_pct": str(settings.max_risk_per_trade_pct),
            "max_daily_loss_pct": str(settings.max_daily_loss_pct),
            "max_weekly_loss_pct": str(settings.max_weekly_loss_pct),
            "max_portfolio_drawdown_pct": str(settings.max_portfolio_drawdown_pct),
            "max_simultaneous_positions": settings.max_simultaneous_positions,
            "max_asset_allocation_pct": str(settings.max_asset_allocation_pct),
            "min_reward_to_risk_ratio": str(settings.min_reward_to_risk_ratio),
        },
    }


class OrderFilterCheckRequest(BaseModel):
    symbol: str
    price: Decimal
    quantity: Decimal
    min_qty: Decimal = Decimal("0.00001")
    max_qty: Decimal = Decimal("9000000")
    step_size: Decimal = Decimal("0.00001")
    tick_size: Decimal = Decimal("0.01")
    min_notional: Decimal = Decimal("10")


@app.post("/internal/v1/market/validate-order", dependencies=[Depends(verify_internal_auth)])
async def validate_order_filters(payload: OrderFilterCheckRequest) -> dict:
    REQUEST_COUNT.labels(endpoint="/internal/v1/market/validate-order").inc()
    validator = ExchangeFilterValidator()
    validator.register(
        ExchangeFilter(
            symbol=payload.symbol,
            min_qty=payload.min_qty,
            max_qty=payload.max_qty,
            step_size=payload.step_size,
            tick_size=payload.tick_size,
            min_notional=payload.min_notional,
        )
    )
    res = validator.validate_order(payload.symbol, payload.price, payload.quantity)
    return {
        "is_valid": res.is_valid,
        "reason": res.reason,
        "rounded_price": str(res.rounded_price),
        "rounded_qty": str(res.rounded_qty),
        "notional": str(res.notional),
    }


class RiskEvaluateRequest(BaseModel):
    symbol: str
    entry_price: Decimal
    stop_loss_price: Decimal
    take_profit_price: Decimal
    total_equity_usdt: Decimal
    available_balance_usdt: Decimal
    peak_equity_usdt: Decimal
    daily_pnl_usdt: Decimal = Decimal("0")
    weekly_pnl_usdt: Decimal = Decimal("0")
    open_positions_symbols: list[str] = []
    consecutive_losses: int = 0
    emergency_stop_active: bool = False


@app.post("/internal/v1/risk/evaluate", dependencies=[Depends(verify_internal_auth)])
async def evaluate_risk(payload: RiskEvaluateRequest) -> dict:
    REQUEST_COUNT.labels(endpoint="/internal/v1/risk/evaluate").inc()
    now = datetime.now(timezone.utc)
    decision = StrategyDecision(
        symbol=payload.symbol,
        signal=SignalType.BUY,
        strategy_code="api_check",
        market_regime=MarketRegime.WEAK_BULL,
        confidence=Decimal("0.75"),
        expected_net_return=Decimal("0.02"),
        estimated_downside_risk=Decimal("0.01"),
        entry_price=payload.entry_price,
        stop_loss_price=payload.stop_loss_price,
        take_profit_price=payload.take_profit_price,
        indicators={},
        explanation="Internal API risk check",
    )
    portfolio = PortfolioState(
        total_equity_usdt=payload.total_equity_usdt,
        available_balance_usdt=payload.available_balance_usdt,
        peak_equity_usdt=payload.peak_equity_usdt,
        daily_pnl_usdt=payload.daily_pnl_usdt,
        weekly_pnl_usdt=payload.weekly_pnl_usdt,
        open_positions_symbols=payload.open_positions_symbols,
        consecutive_losses=payload.consecutive_losses,
        emergency_stop_active=payload.emergency_stop_active,
    )
    approval = RiskEngine().evaluate_entry(decision, portfolio, now, now)
    return {
        "approved": approval.approved,
        "reason": approval.reason,
        "position_qty": str(approval.position_qty),
        "risk_amount_usdt": str(approval.risk_amount_usdt),
        "reward_to_risk_ratio": str(approval.reward_to_risk_ratio),
    }


class BacktestRunRequest(BaseModel):
    symbol: str
    strategy_code: str = "trend_following"
    initial_capital: Decimal = Decimal("10000")
    fee_rate: Decimal = Decimal("0.001")
    slippage_bps: Decimal = Decimal("5.0")
    candles: list[dict[str, float]]


@app.post("/internal/v1/backtest/run", dependencies=[Depends(verify_internal_auth)])
async def run_backtest(payload: BacktestRunRequest) -> dict:
    REQUEST_COUNT.labels(endpoint="/internal/v1/backtest/run").inc()
    strategy_map = {
        "trend_following": TrendFollowingStrategy(),
        "mean_reversion": MeanReversionStrategy(),
        "breakout": BreakoutStrategy(),
        "ai_swing": AiSwingStrategy(),
    }
    strategy = strategy_map.get(payload.strategy_code, TrendFollowingStrategy())
    df = pd.DataFrame(payload.candles)
    cfg = BacktestConfig(
        initial_capital=payload.initial_capital,
        fee_rate=payload.fee_rate,
        slippage_bps=payload.slippage_bps,
        min_trades_for_validation=1,
    )
    res = RealisticBacktester(config=cfg).run(payload.symbol, df, strategy, warmup_bars=min(60, max(10, len(df) // 4)))
    return {
        "symbol": res.symbol,
        "strategy_code": res.strategy_code,
        "net_profit": str(res.metrics.net_profit),
        "roi_pct": str(res.metrics.roi_pct),
        "sharpe_ratio": str(res.metrics.sharpe_ratio),
        "max_drawdown_pct": str(res.metrics.max_drawdown_pct),
        "profit_factor": str(res.metrics.profit_factor),
        "total_trades": res.metrics.total_trades,
        "passed_validation": res.metrics.passed_validation,
    }


class TestnetOrderRequest(BaseModel):
    idempotency_key: str
    symbol: str
    strategy_code: str = "trend_following"
    entry_price: Decimal
    stop_loss_price: Decimal
    take_profit_price: Decimal
    total_equity_usdt: Decimal
    available_balance_usdt: Decimal
    peak_equity_usdt: Decimal
    open_positions_symbols: list[str] = []
    emergency_stop_active: bool = False
    api_key: str
    api_secret: str


@app.post("/internal/v1/execution/testnet-order", dependencies=[Depends(verify_internal_auth)])
async def execute_testnet_order(payload: TestnetOrderRequest) -> dict:
    REQUEST_COUNT.labels(endpoint="/internal/v1/execution/testnet-order").inc()
    now = datetime.now(timezone.utc)
    client = BinanceSpotClient(
        mode=TradingMode.TESTNET,
        api_key=payload.api_key,
        api_secret=payload.api_secret,
    )
    try:
        await client.sync_server_time()
        await client.load_spot_filters([payload.symbol])
        risk_engine = RiskEngine(filter_validator=client.filter_validator)

        decision = StrategyDecision(
            symbol=payload.symbol,
            signal=SignalType.BUY,
            strategy_code=payload.strategy_code,
            market_regime=MarketRegime.WEAK_BULL,
            confidence=Decimal("0.75"),
            expected_net_return=Decimal("0.02"),
            estimated_downside_risk=Decimal("0.01"),
            entry_price=payload.entry_price,
            stop_loss_price=payload.stop_loss_price,
            take_profit_price=payload.take_profit_price,
            indicators={},
            explanation="UI operator-initiated risk-gated Testnet trade",
        )
        portfolio = PortfolioState(
            total_equity_usdt=payload.total_equity_usdt,
            available_balance_usdt=payload.available_balance_usdt,
            peak_equity_usdt=payload.peak_equity_usdt,
            daily_pnl_usdt=Decimal("0"),
            weekly_pnl_usdt=Decimal("0"),
            open_positions_symbols=payload.open_positions_symbols,
            emergency_stop_active=payload.emergency_stop_active,
        )
        approval = risk_engine.evaluate_entry(decision, portfolio, now, now)
        if not approval.approved:
            return {"approved": False, "reason": approval.reason}

        order = await client._exchange.create_order(
            symbol=payload.symbol,
            type="market",
            side="buy",
            amount=float(approval.position_qty),
            params={"newClientOrderId": payload.idempotency_key[:36]},
        )
        return {
            "approved": True,
            "reason": approval.reason,
            "exchange_order_id": str(order.get("id") or ""),
            "client_order_id": payload.idempotency_key[:36],
            "status": str(order.get("status") or "closed"),
            "filled_qty": str(order.get("filled") or approval.position_qty),
            "avg_fill_price": str(order.get("average") or payload.entry_price),
        }
    finally:
        await client.close()


class TestnetCloseRequest(BaseModel):
    idempotency_key: str
    symbol: str
    quantity: Decimal
    api_key: str
    api_secret: str


@app.post("/internal/v1/execution/testnet-close", dependencies=[Depends(verify_internal_auth)])
async def close_testnet_position(payload: TestnetCloseRequest) -> dict:
    REQUEST_COUNT.labels(endpoint="/internal/v1/execution/testnet-close").inc()
    client = BinanceSpotClient(
        mode=TradingMode.TESTNET,
        api_key=payload.api_key,
        api_secret=payload.api_secret,
    )
    try:
        await client.sync_server_time()
        await client.load_spot_filters([payload.symbol])
        flt = client.filter_validator.get(payload.symbol)
        qty = ExchangeFilterValidator.quantize_down(payload.quantity, flt.step_size) if flt else payload.quantity
        if qty <= Decimal("0"):
            return {"closed": False, "reason": "Quantity rounds to zero after exchange step_size filter."}

        order = await client._exchange.create_order(
            symbol=payload.symbol,
            type="market",
            side="sell",
            amount=float(qty),
            params={"newClientOrderId": payload.idempotency_key[:36]},
        )
        return {
            "closed": True,
            "exchange_order_id": str(order.get("id") or ""),
            "client_order_id": payload.idempotency_key[:36],
            "status": str(order.get("status") or "closed"),
            "filled_qty": str(order.get("filled") or qty),
            "avg_fill_price": str(order.get("average") or 0),
        }
    finally:
        await client.close()


@app.get("/internal/v1/forex/status", dependencies=[Depends(verify_internal_auth)])
async def internal_forex_status() -> dict:
    REQUEST_COUNT.labels(endpoint="/internal/v1/forex/status").inc()
    session_status = ForexSessionEngine().evaluate()
    return {
        "forex_ready": True,
        "live_trading_enabled": False,
        "session": {
            "primary": session_status.primary_session.value,
            "active": [s.value for s in session_status.active_sessions],
            "market_open": session_status.market_open,
            "is_rollover": session_status.is_rollover,
            "reason": session_status.reason,
        },
        "strategies": [s.name for s in build_default_forex_strategies()],
        "regimes": [r.value for r in ForexRegime],
    }


@app.get("/internal/v1/nexus-alpha/status", dependencies=[Depends(verify_internal_auth)])
async def internal_nexus_alpha_status() -> dict:
    REQUEST_COUNT.labels(endpoint="/internal/v1/nexus-alpha/status").inc()
    cfg = NexusAlphaConfig()
    return {
        "agent": "NEXUS ALPHA",
        "version": "4.0.0",
        "enabled": cfg.enabled,
        "mode": cfg.mode,
        "global_live_trading_enabled": False,
        "regimes": [r.value for r in AlphaRegime],
        "intervals": {
            "scan_seconds": cfg.scan_interval_seconds,
            "signal_seconds": cfg.signal_interval_seconds,
            "risk_seconds": cfg.risk_interval_seconds,
            "regime_seconds": cfg.regime_interval_seconds,
        },
    }


@app.get("/internal/v1/sports/status", dependencies=[Depends(verify_internal_auth)])
async def internal_sports_status() -> dict:
    REQUEST_COUNT.labels(endpoint="/internal/v1/sports/status").inc()
    cfg = SportsBetConfig()
    return {
        "module": "NEXUS BET AI",
        "enabled": cfg.enabled,
        "real_money_betting_enabled": False,
        "timezone": cfg.timezone_name,
        "daily_report_time": cfg.daily_report_time,
        "competitions_count": len(SUPPORTED_FOOTBALL_COMPETITIONS),
        "supported_markets": ["1x2", "double_chance", "draw_no_bet", "over_under", "btts", "correct_score", "asian_handicap"],
    }
