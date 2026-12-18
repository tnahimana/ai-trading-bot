import asyncio
import json
import os
import signal
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import httpx
import pandas as pd
import pymysql

from app.backtesting.simulator import BacktestConfig, BacktestResult, RealisticBacktester
from app.core.config import TradingMode, settings
from app.core.logging import configure_logging, logger
from app.indicators.technical import compute_all_indicators
from app.regimes.classifier import MarketRegime, RegimeClassifier
from app.risk.engine import PortfolioState, RiskEngine, RiskPolicy
from app.strategies.base import BaseStrategy, SignalType
from app.strategies.baseline import (
    AiSwingStrategy,
    BreakoutStrategy,
    MeanReversionStrategy,
    TrendFollowingStrategy,
)
from app.strategies.intelligence import MarketOpportunityScanner, StrategyIntelligenceEngine
from app.strategies.quality import ExpectancyEngine, SignalQualityEngine
from app.strategies.v2_entries import IntelligentPullbackStrategy, RelativeStrengthMomentumStrategy
from app.initiation.orchestrator import AutoTradeInitiationService
from app.initiation.scoring import EntryOpportunityScore, RejectionCode
from app.initiation.timing_and_execution import EntryState, EntryTimingEngine, OrderExecutionEngine
from app.brokers.adapters import InstrumentSpec, MarketType
from app.forex.multi_market_risk import GlobalRiskManagementEngine, OpenPositionExposure, PortfolioCorrelationEngine
from app.forex.sessions_and_calendar import EconomicEvent, EconomicIntelligenceEngine, ForexSessionEngine
from app.forex.strategies import CurrencyStrengthCalculator, build_default_forex_strategies
from app.nexus_alpha.agents import NexusAlphaOrchestrator
from app.nexus_alpha.schemas import NexusAlphaConfig, SupportedAction
from app.nexus_alpha.schemas import NexusAlphaConfig
from app.nexus_alpha.scoring_and_breakers import PersistentCircuitBreakerManager
from app.sports.providers import SportsBetConfig, SportsFixture
from app.sports.orchestrator import NexusBetOrchestrator, TeamMatchFeatures

_NEXUS_ALPHA_LOCK = asyncio.Lock()
_NEXUS_BET_LOCK = asyncio.Lock()
_ESPN_LEAGUES = {
    "eng.1": "EPL",
    "esp.1": "PD",
    "ger.1": "BL1",
    "ita.1": "SA",
    "fra.1": "FL1",
    "uefa.champions": "UCL",
}


def _connect_db():
    return pymysql.connect(
        host=os.environ.get("DB_HOST", settings.db_host),
        port=int(os.environ.get("DB_PORT", settings.db_port)),
        user=os.environ.get("DB_USERNAME", settings.db_username),
        password=os.environ.get("DB_PASSWORD", settings.db_password),
        database=os.environ.get("DB_DATABASE", settings.db_database),
        autocommit=False,
    )


def evaluate_sl_tp_exit(
    current_price: Decimal,
    stop_loss_price: Decimal,
    take_profit_price: Decimal,
    expires_at: datetime | None = None,
    now_utc: datetime | None = None,
    entry_price: Decimal | None = None,
    close_on_any_net_profit: bool = False,
    min_net_profit_buffer: Decimal = Decimal("0.0030"),
) -> str | None:
    """Return exit reason if SL, TP, net-profit lock, or time expiration triggers."""
    if stop_loss_price > Decimal("0") and current_price <= stop_loss_price:
        return "stop_loss"
    if take_profit_price > Decimal("0") and current_price >= take_profit_price:
        return "take_profit"
    if (
        close_on_any_net_profit
        and entry_price is not None
        and entry_price > Decimal("0")
        and current_price >= entry_price * (Decimal("1") + min_net_profit_buffer)
    ):
        return "profit_lock"
    if expires_at is not None:
        exp = expires_at.replace(tzinfo=timezone.utc) if expires_at.tzinfo is None else expires_at
        ref_now = now_utc or datetime.now(timezone.utc)
        if ref_now >= exp:
            return "time_expired"
    return None


def compute_trailing_stop(
    entry_price: Decimal,
    current_price: Decimal,
    current_stop_loss: Decimal,
    atr: Decimal,
) -> Decimal:
    """Ratchet stop-loss upward once price exceeds entry + 1.5 * ATR; includes fee-adjusted break-even."""
    if atr <= Decimal("0"):
        return current_stop_loss
    if current_price >= entry_price + Decimal("1.5") * atr:
        fee_breakeven = entry_price * Decimal("1.0035")
        breakeven_plus = entry_price + Decimal("0.5") * atr
        trail = current_price - Decimal("1.5") * atr
        return max(current_stop_loss, fee_breakeven, breakeven_plus, trail).quantize(Decimal("0.00000001"))
    return current_stop_loss


def select_best_backtested_strategy(
    symbol: str,
    df_raw: pd.DataFrame,
    strategies: list[BaseStrategy] | None = None,
) -> tuple[BaseStrategy | None, list[BacktestResult]]:
    """
    Run backtests across all candidate strategies on recent candles and return the
    best profitable strategy (net_profit > 0 and sharpe_ratio > 0), or None.
    """
    candidates = strategies or [
        TrendFollowingStrategy(),
        MeanReversionStrategy(),
        BreakoutStrategy(),
        AiSwingStrategy(),
        IntelligentPullbackStrategy(),
        RelativeStrengthMomentumStrategy(),
    ]
    cfg = BacktestConfig(
        initial_capital=Decimal("10000"),
        fee_rate=Decimal("0.001"),
        slippage_bps=Decimal("5.0"),
        min_trades_for_validation=1,
    )
    backtester = RealisticBacktester(config=cfg)
    results: list[BacktestResult] = []
    best_strategy: BaseStrategy | None = None
    best_score = Decimal("0")

    for strat in candidates:
        res = backtester.run(symbol, df_raw, strat, warmup_bars=min(60, max(20, len(df_raw) // 4)))
        results.append(res)
        if res.metrics.net_profit > Decimal("0") and res.metrics.sharpe_ratio > Decimal("0"):
            score = res.metrics.net_profit * res.metrics.sharpe_ratio
            if score > best_score:
                best_score = score
                best_strategy = strat

    return best_strategy, results


def refresh_best_ai_champion(cur, now_str: str) -> float:
    """Ensure the best calibrated OOS model is marked champion and return its confidence."""
    cur.execute(
        """SELECT m.id, m.name, r.oos_roc_auc, r.brier_score
           FROM ai_models m
           JOIN model_training_runs r ON r.ai_model_id = m.id
           WHERE r.status = 'completed' AND r.brier_score <= 0.25
           ORDER BY r.oos_roc_auc DESC LIMIT 1"""
    )
    best = cur.fetchone()
    if not best:
        return 0.60
    best_id, best_name, best_auc, _ = best
    cur.execute("UPDATE ai_models SET status='shadow', updated_at=%s WHERE status='champion' AND id != %s", (now_str, best_id))
    cur.execute("UPDATE ai_models SET status='champion', updated_at=%s WHERE id=%s", (now_str, best_id))
    return max(0.55, min(0.85, float(best_auc or 0.60)))


async def run_autonomous_cycle(http: httpx.AsyncClient) -> None:
    conn = _connect_db()
    cur = conn.cursor()
    now = datetime.now(timezone.utc)
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")

    try:
        cur.execute("SELECT setting_key, setting_value FROM bot_settings")
        bot_cfg = dict(cur.fetchall())
        mode_str = bot_cfg.get("trading_mode", "paper")
        live_flag = bot_cfg.get("live_trading_enabled", "false") == "true"

        if mode_str == TradingMode.LIVE.value and not (live_flag and settings.is_live_allowed):
            logger.warning("worker_live_blocked", mode=mode_str, live_flag=live_flag)
            return

        cur.execute(
            """SELECT risk_per_trade_pct, max_risk_per_trade_pct, max_daily_loss_pct,
                      max_weekly_loss_pct, max_portfolio_drawdown_pct,
                      max_simultaneous_positions, max_asset_allocation_pct,
                      min_reward_to_risk_ratio, consecutive_loss_limit,
                      cooldown_minutes, stale_data_max_seconds, emergency_stop_active
               FROM risk_settings WHERE is_active = 1 LIMIT 1"""
        )
        r_row = cur.fetchone()
        if not r_row:
            return

        emergency_stop = bool(r_row[11])
        policy = RiskPolicy(
            risk_per_trade_pct=Decimal(str(r_row[0])) / Decimal("100"),
            max_risk_per_trade_pct=Decimal(str(r_row[1])) / Decimal("100"),
            max_daily_loss_pct=Decimal(str(r_row[2])) / Decimal("100"),
            max_weekly_loss_pct=Decimal(str(r_row[3])) / Decimal("100"),
            max_portfolio_drawdown_pct=Decimal(str(r_row[4])) / Decimal("100"),
            max_simultaneous_positions=int(r_row[5]),
            max_asset_allocation_pct=Decimal(str(r_row[6])) / Decimal("100"),
            min_reward_to_risk_ratio=Decimal(str(r_row[7])),
            consecutive_loss_limit=int(r_row[8]),
            cooldown_minutes=int(r_row[9]),
            stale_data_max_seconds=int(r_row[10]),
        )

        champion_prob = refresh_best_ai_champion(cur, now_str)

        STRATEGY_MAP: dict[str, BaseStrategy] = {
            "trend_following": TrendFollowingStrategy(),
            "mean_reversion": MeanReversionStrategy(),
            "breakout": BreakoutStrategy(),
            "ai_swing": AiSwingStrategy(),
            "pullback": IntelligentPullbackStrategy(),
            "relative_strength": RelativeStrengthMomentumStrategy(),
        }
        cur.execute("SELECT code FROM strategies WHERE is_enabled = 1")
        enabled_codes = {r[0] for r in cur.fetchall()}
        enabled_strategies = [strat for code, strat in STRATEGY_MAP.items() if code in enabled_codes]

        cur.execute("SELECT id, symbol, exchange_symbol FROM trading_pairs WHERE is_active = 1")
        pairs = cur.fetchall()

        classifier = RegimeClassifier()
        risk_engine = RiskEngine(policy=policy)
        quality_engine = SignalQualityEngine(threshold=80.0)
        expectancy_engine = ExpectancyEngine()
        strat_intel = StrategyIntelligenceEngine(min_sample=5)
        scanner = MarketOpportunityScanner(classifier=classifier)

        latest_prices: dict[int, Decimal] = {}
        latest_atrs: dict[int, Decimal] = {}
        htf_4h: dict[str, pd.DataFrame] = {}
        htf_1d: dict[str, pd.DataFrame] = {}
        btc_1h_df: pd.DataFrame | None = None
        pair_data: list[tuple[int, str, str, pd.DataFrame, pd.DataFrame]] = []

        # 1. Ingest latest 1h & 15m candles, fetch & persist 4h/1d for MTF confirmation, & classify market regimes
        for pair_id, symbol, ex_symbol in pairs:
            for htf_tf, target_map in (("4h", htf_4h), ("1d", htf_1d)):
                htf_resp = await http.get(
                    "https://data-api.binance.vision/api/v3/klines",
                    params={"symbol": ex_symbol, "interval": htf_tf, "limit": 100},
                )
                if htf_resp.status_code == 200:
                    htf_klines = htf_resp.json()
                    if len(htf_klines) >= 55:
                        htf_rows = [
                            (
                                pair_id, htf_tf,
                                datetime.fromtimestamp(int(k[0]) / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                                float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]), float(k[7]), int(k[8]),
                            )
                            for k in htf_klines
                        ]
                        cur.executemany(
                            """INSERT INTO market_candles
                               (trading_pair_id, timeframe, open_time, open, high, low, close, volume, quote_volume, trades_count)
                               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                               ON DUPLICATE KEY UPDATE high=VALUES(high), low=VALUES(low), close=VALUES(close), volume=VALUES(volume)""",
                            htf_rows,
                        )
                        h_raw = pd.DataFrame(
                            [(float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])) for k in htf_klines],
                            columns=["open", "high", "low", "close", "volume"],
                        )
                        target_map[symbol] = compute_all_indicators(h_raw)

            for tf in ("1h", "15m"):
                resp = await http.get(
                    "https://data-api.binance.vision/api/v3/klines",
                    params={"symbol": ex_symbol, "interval": tf, "limit": 250},
                )
                if resp.status_code != 200:
                    continue
                ohlcv = resp.json()
                if len(ohlcv) < 60:
                    continue

                rows = [
                    (
                        pair_id, tf,
                        datetime.fromtimestamp(int(k[0]) / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                        float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]), float(k[7]), int(k[8]),
                    )
                    for k in ohlcv
                ]
                cur.executemany(
                    """INSERT INTO market_candles
                       (trading_pair_id, timeframe, open_time, open, high, low, close, volume, quote_volume, trades_count)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                       ON DUPLICATE KEY UPDATE high=VALUES(high), low=VALUES(low), close=VALUES(close), volume=VALUES(volume)""",
                    rows,
                )

                df_raw = pd.DataFrame(
                    [(float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])) for k in ohlcv],
                    columns=["open", "high", "low", "close", "volume"],
                )
                df_ind = compute_all_indicators(df_raw)
                pair_data.append((pair_id, symbol, tf, df_raw, df_ind))
                if tf == "1h" and symbol == "BTC/USDT":
                    btc_1h_df = df_ind

                if tf == "1h":
                    latest_prices[pair_id] = Decimal(str(round(float(df_ind.iloc[-1]["close"]), 8)))
                    atr_val = float(df_ind.iloc[-1].get("atr_14", 0) or 0)
                    latest_atrs[pair_id] = Decimal(str(round(atr_val, 8)))

                    assessment = classifier.classify(df_ind)
                    cur.execute(
                        """INSERT INTO market_regimes
                           (trading_pair_id, timeframe, regime, confidence, volatility_score, trend_strength, diagnostics, detected_at)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                        (pair_id, "1h", assessment.regime.value, float(assessment.confidence), float(assessment.volatility_score), float(assessment.trend_strength), json.dumps({"reason": assessment.reason}), now_str),
                    )

        # 2. Load per-symbol post-SL cooldowns (4 hours)
        cooldown_cutoff = (now - timedelta(hours=4)).strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            """SELECT DISTINCT tp.symbol FROM trades t
               JOIN trading_pairs tp ON t.trading_pair_id = tp.id
               WHERE t.trading_mode = %s AND t.exit_reason = 'stop_loss' AND t.closed_at >= %s""",
            (mode_str, cooldown_cutoff),
        )
        cooldown_symbols: set[str] = {r[0] for r in cur.fetchall()}

        # 3. Monitor open positions: close automatically on SL, TP, net profit (profit_lock), or expiry
        cur.execute(
            """SELECT p.id, p.exchange_account_id, p.trading_pair_id, p.strategy_id,
                      p.quantity, p.entry_price, p.stop_loss_price, p.take_profit_price,
                      p.fees_paid, p.opened_at, tp.symbol,
                      (SELECT ts.expires_at FROM trading_signals ts
                       WHERE ts.trading_pair_id = p.trading_pair_id
                         AND ts.trading_mode = p.trading_mode
                         AND ts.market_regime = 'short_term_backtest'
                         AND ts.created_at >= DATE_SUB(p.opened_at, INTERVAL 10 SECOND)
                         AND ts.created_at <= DATE_ADD(p.opened_at, INTERVAL 10 SECOND)
                       ORDER BY ts.id DESC LIMIT 1) AS short_expires_at
               FROM positions p
               JOIN trading_pairs tp ON p.trading_pair_id = tp.id
               WHERE p.trading_mode = %s AND p.status = 'open'""",
            (mode_str,),
        )
        open_positions = cur.fetchall()
        open_symbols: list[str] = []
        total_unrealized = Decimal("0")
        allocated_usdt = Decimal("0")

        for pos in open_positions:
            pos_id, acc_id, p_id, strat_id, qty_raw, entry_raw, sl_raw, tp_raw, fees_raw, opened_at, sym, short_exp = pos
            cur_px = latest_prices.get(p_id)
            if cur_px is None:
                open_symbols.append(sym)
                continue

            qty = Decimal(str(qty_raw))
            entry_px = Decimal(str(entry_raw))
            sl_px = Decimal(str(sl_raw))
            tp_px = Decimal(str(tp_raw))

            new_sl = compute_trailing_stop(entry_px, cur_px, sl_px, latest_atrs.get(p_id, Decimal("0")))
            if new_sl > sl_px:
                sl_px = new_sl
                cur.execute(
                    "UPDATE positions SET stop_loss_price=%s, trailing_stop_price=%s, updated_at=%s WHERE id=%s",
                    (float(sl_px), float(sl_px), now_str, pos_id),
                )

            unrealized = (cur_px - entry_px) * qty
            exit_reason = evaluate_sl_tp_exit(
                cur_px,
                sl_px,
                tp_px,
                expires_at=short_exp,
                now_utc=now,
                entry_price=entry_px,
                close_on_any_net_profit=(short_exp is not None),
            )
            if exit_reason is not None and mode_str == TradingMode.PAPER.value:
                exit_px = (cur_px * Decimal("0.9995")).quantize(Decimal("0.00000001"))
                exit_fee = (exit_px * qty * Decimal("0.001")).quantize(Decimal("0.00000001"))
                total_fees = Decimal(str(fees_raw)) + exit_fee
                gross_pnl = (exit_px - entry_px) * qty
                net_pnl = gross_pnl - total_fees
                ret_pct = (net_pnl / (entry_px * qty) * Decimal("100")) if entry_px > 0 else Decimal("0")
                c_oid = str(uuid.uuid4())

                cur.execute(
                    """INSERT INTO trade_orders
                       (client_order_id, exchange_order_id, exchange_account_id, trading_pair_id, trading_mode, side, order_type, status, requested_qty, filled_qty, avg_fill_price, total_fee, submitted_at, reconciled_at, created_at, updated_at)
                       VALUES (%s, %s, %s, %s, %s, 'SELL', 'MARKET', 'filled', %s, %s, %s, %s, %s, %s, %s, %s)""",
                    (c_oid, f"paper-exit-{c_oid[:10]}", acc_id, p_id, mode_str, float(qty), float(qty), float(exit_px), float(exit_fee), now_str, now_str, now_str, now_str),
                )
                cur.execute(
                    """UPDATE positions SET status='closed', current_price=%s, realized_pnl=%s, unrealized_pnl=0, fees_paid=%s, closed_at=%s, updated_at=%s WHERE id=%s""",
                    (float(exit_px), float(net_pnl), float(total_fees), now_str, now_str, pos_id),
                )
                cur.execute(
                    """INSERT INTO trades
                       (position_id, trading_pair_id, strategy_id, trading_mode, entry_price, exit_price, quantity, gross_pnl, total_fees, net_pnl, return_pct, exit_reason, opened_at, closed_at, created_at, updated_at)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    (pos_id, p_id, strat_id, mode_str, float(entry_px), float(exit_px), float(qty), float(gross_pnl), float(total_fees), float(net_pnl), float(ret_pct), exit_reason, opened_at, now_str, now_str, now_str),
                )
                cooldown_symbols.add(sym)
                logger.info("worker_position_closed", symbol=sym, exit_reason=exit_reason, net_pnl=str(net_pnl))
            else:
                open_symbols.append(sym)
                total_unrealized += unrealized
                allocated_usdt += cur_px * qty
                cur.execute(
                    "UPDATE positions SET current_price=%s, unrealized_pnl=%s, updated_at=%s WHERE id=%s",
                    (float(cur_px), float(unrealized), now_str, pos_id),
                )

        # 4. Compute real daily/weekly PnL, peak equity, and consecutive-loss streak
        cur.execute("SELECT COALESCE(SUM(net_pnl), 0) FROM trades WHERE trading_mode=%s", (mode_str,))
        realized_cum = Decimal(str(cur.fetchone()[0] or 0))
        base_equity = Decimal("10000.0") + realized_cum + total_unrealized
        avail_balance = max(Decimal("0"), base_equity - allocated_usdt)

        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
        week_start = (now - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
        cur.execute("SELECT COALESCE(SUM(net_pnl), 0) FROM trades WHERE trading_mode=%s AND closed_at >= %s", (mode_str, day_start))
        daily_pnl = Decimal(str(cur.fetchone()[0] or 0))
        cur.execute("SELECT COALESCE(SUM(net_pnl), 0) FROM trades WHERE trading_mode=%s AND closed_at >= %s", (mode_str, week_start))
        weekly_pnl = Decimal(str(cur.fetchone()[0] or 0))

        cur.execute("SELECT COALESCE(MAX(total_equity_usdt), 10000.0) FROM portfolio_snapshots WHERE trading_mode=%s", (mode_str,))
        peak_equity = max(Decimal("10000.0"), Decimal(str(cur.fetchone()[0] or 10000.0)), base_equity)

        cur.execute("SELECT net_pnl, closed_at FROM trades WHERE trading_mode=%s ORDER BY closed_at DESC LIMIT 20", (mode_str,))
        consec_losses = 0
        last_loss_utc: datetime | None = None
        for t_pnl, t_closed in cur.fetchall():
            if Decimal(str(t_pnl)) <= Decimal("0"):
                consec_losses += 1
                if last_loss_utc is None and t_closed is not None:
                    last_loss_utc = t_closed.replace(tzinfo=timezone.utc) if t_closed.tzinfo is None else t_closed
            else:
                break

        cur.execute("SELECT COUNT(*), MAX(opened_at) FROM positions WHERE trading_mode=%s AND opened_at >= %s", (mode_str, day_start))
        daily_trades_count, last_entry_utc = cur.fetchone()
        daily_trades_count = int(daily_trades_count or 0)

        # Evaluate per-strategy health & consecutive losses
        cur.execute(
            """SELECT s.code, t.net_pnl FROM trades t
               JOIN strategies s ON t.strategy_id = s.id
               WHERE t.trading_mode=%s ORDER BY t.closed_at DESC LIMIT 100""",
            (mode_str,),
        )
        strat_pnls: dict[str, list[Decimal]] = {}
        for s_code, s_pnl in cur.fetchall():
            strat_pnls.setdefault(s_code, []).append(Decimal(str(s_pnl)))
        suspended_strats = [
            code for code, pnls in strat_pnls.items()
            if not strat_intel.evaluate_history(code, pnls).eligible
        ]
        active_strategies = [s for s in enabled_strategies if s.code not in suspended_strats]

        auto_enabled = bot_cfg.get("auto_trading_enabled", "true") == "true"

        # 5. Evaluate new entries ONLY after MTF, backtest, V2 Scoring, Expectancy, Timing & Risk gates
        if auto_enabled and not emergency_stop and mode_str == TradingMode.PAPER.value:
            portfolio = PortfolioState(
                total_equity_usdt=base_equity,
                available_balance_usdt=avail_balance,
                peak_equity_usdt=peak_equity,
                daily_pnl_usdt=daily_pnl,
                weekly_pnl_usdt=weekly_pnl,
                open_positions_symbols=open_symbols,
                consecutive_losses=consec_losses,
                last_loss_utc=last_loss_utc,
                emergency_stop_active=emergency_stop,
                unrealized_pnl_usdt=total_unrealized,
                allocated_exposure_usdt=allocated_usdt,
                daily_trades_count=daily_trades_count,
                last_entry_utc=last_entry_utc,
                suspended_strategies=suspended_strats,
            )

            cur.execute("SELECT id FROM exchange_accounts WHERE is_active=1 ORDER BY id ASC LIMIT 1")
            acc_row = cur.fetchone()
            acc_id = acc_row[0] if acc_row else None

            orchestrator = AutoTradeInitiationService(
                classifier=classifier,
                scorer=EntryOpportunityScore(threshold=70.0),
                expectancy_engine=expectancy_engine,
                timing_engine=EntryTimingEngine(),
                risk_engine=risk_engine,
                execution_engine=OrderExecutionEngine(),
            )

            backtests_run = 0
            entries_opened = 0
            discovered_count = 0
            waiting_count = 0
            approved_candidates = []
            rejected_records = []

            if acc_id is not None and active_strategies:
                for p_id, sym, tf, df_raw, df_ind in pair_data:
                    if sym in open_symbols or sym in cooldown_symbols:
                        continue

                    regime = classifier.classify(df_ind).regime
                    opp = scanner.score_pair(sym, df_ind, open_symbols=open_symbols)
                    if not opp.eligible:
                        if tf == "1h":
                            rejected_records.append((sym, "scanner", regime.value, opp.score, champion_prob, 0.0, "REJECTED", RejectionCode.MARKET_REGIME_UNFAVORABLE.value, opp.reason[:250], 45.0, opp.score, now_str, now_str, now_str))
                        continue

                    allow_counter_trend = (
                        mode_str == TradingMode.PAPER.value
                        and bot_cfg.get("paper_counter_trend_enabled", "true") == "true"
                    )
                    mtf_ok, mtf_reason = classifier.confirm_multi_timeframe(
                        df_4h=htf_4h.get(sym),
                        df_1d=htf_1d.get(sym),
                        btc_df_1h=btc_1h_df if sym != "BTC/USDT" else None,
                        allow_paper_counter_trend=allow_counter_trend,
                    )
                    is_counter_trend = mtf_ok and mtf_reason.startswith("Paper counter-trend")
                    if not mtf_ok:
                        if tf == "1h":
                            rejected_records.append((sym, "mtf_filter", regime.value, opp.score, champion_prob, 0.0, "REJECTED", RejectionCode.MARKET_REGIME_UNFAVORABLE.value, mtf_reason[:250], 1.0, 0.0, now_str, now_str, now_str))
                        continue

                    best_strat, bt_results = select_best_backtested_strategy(sym, df_raw, strategies=active_strategies)
                    backtests_run += len(bt_results)
                    if best_strat is None:
                        if tf == "1h":
                            rejected_records.append((sym, "backtest_gate", regime.value, opp.score, champion_prob, 0.0, "REJECTED", RejectionCode.NEGATIVE_EXPECTANCY.value, "No strategy passed positive backtest Net Profit & Sharpe.", 0.0, 0.0, now_str, now_str, now_str))
                        continue

                    decision = best_strat.evaluate(sym, df_ind, regime, ml_prob_positive=champion_prob)
                    if decision.signal != SignalType.BUY:
                        continue

                    discovered_count += 1
                    evaluated = orchestrator.evaluate_candidate(
                        decision=decision,
                        df_ind=df_ind,
                        portfolio=portfolio,
                        market_data_ts=now,
                        ai_probability=champion_prob,
                        mtf_aligned=mtf_ok,
                        now_utc=now,
                    )
                    if evaluated.state == EntryState.WAITING_FOR_CONFIRMATION:
                        waiting_count += 1
                        rejected_records.append((sym, decision.strategy_code, regime.value, evaluated.score_result.total_score, champion_prob, float(evaluated.expectancy.expected_net_return), evaluated.state.value, RejectionCode.SIGNAL_SCORE_TOO_LOW.value, evaluated.rejection_reason[:250], 70.0, evaluated.score_result.total_score, now_str, now_str, now_str))
                    elif evaluated.state == EntryState.RISK_APPROVED:
                        approved_candidates.append((p_id, evaluated, is_counter_trend))
                    else:
                        r_code = evaluated.rejection_code.value if evaluated.rejection_code else RejectionCode.SIGNAL_SCORE_TOO_LOW.value
                        rejected_records.append((sym, decision.strategy_code, regime.value, evaluated.score_result.total_score, champion_prob, float(evaluated.expectancy.expected_net_return), evaluated.state.value, r_code, evaluated.rejection_reason[:250], 70.0, evaluated.score_result.total_score, now_str, now_str, now_str))

                # Prioritize top risk-adjusted candidates
                approved_candidates.sort(key=lambda item: item[1].priority_rank, reverse=True)
                for p_id, ev, is_ct in approved_candidates:
                    sym = ev.symbol
                    if sym in open_symbols:
                        continue
                    decision = ev.decision
                    approval = ev.risk_approval
                    exp_res = ev.expectancy
                    if approval is None:
                        continue

                    pos_qty = (approval.position_qty * Decimal("0.50")).quantize(Decimal("0.00000001")) if is_ct else approval.position_qty
                    indicators_meta = dict(decision.indicators)
                    indicators_meta["opportunity_score"] = ev.score_result.total_score
                    indicators_meta["expected_net_return"] = float(exp_res.expected_net_return)
                    indicators_meta["calibrated_prob"] = exp_res.probability_of_profit
                    if is_ct:
                        indicators_meta["counter_trend_paper"] = True
                        indicators_meta["position_size_scale"] = 0.50

                    cur.execute("SELECT id FROM strategies WHERE code=%s LIMIT 1", (decision.strategy_code,))
                    s_row = cur.fetchone()
                    strat_id = s_row[0] if s_row else None
                    c_oid = str(uuid.uuid4())
                    fill_px = (decision.entry_price * Decimal("1.0005")).quantize(Decimal("0.00000001"))
                    fee = (fill_px * pos_qty * Decimal("0.001")).quantize(Decimal("0.00000001"))

                    cur.execute(
                        """INSERT INTO trading_signals
                           (idempotency_key, trading_pair_id, strategy_id, trading_mode, `signal`, market_regime, confidence, expected_net_return, estimated_downside_risk, entry_price, stop_loss_price, take_profit_price, suggested_position_size, technical_indicators, explanation, status, expires_at, created_at, updated_at)
                           VALUES (%s, %s, %s, %s, 'BUY', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'executed', %s, %s, %s)""",
                        (c_oid, p_id, strat_id, mode_str, ev.regime.value, float(decision.confidence), float(exp_res.expected_net_return), float(exp_res.expected_downside), float(fill_px), float(decision.stop_loss_price), float(decision.take_profit_price), float(pos_qty), json.dumps(indicators_meta), decision.explanation, now_str, now_str, now_str),
                    )
                    sig_id = cur.lastrowid
                    cur.execute(
                        """INSERT INTO trade_orders
                           (client_order_id, exchange_order_id, exchange_account_id, trading_pair_id, trading_signal_id, trading_mode, side, order_type, status, requested_qty, filled_qty, avg_fill_price, total_fee, submitted_at, reconciled_at, created_at, updated_at)
                           VALUES (%s, %s, %s, %s, %s, %s, 'BUY', 'MARKET', 'filled', %s, %s, %s, %s, %s, %s, %s, %s)""",
                        (c_oid, f"paper-{c_oid[:12]}", acc_id, p_id, sig_id, mode_str, float(pos_qty), float(pos_qty), float(fill_px), float(fee), now_str, now_str, now_str, now_str),
                    )
                    cur.execute(
                        """INSERT INTO positions
                           (exchange_account_id, trading_pair_id, strategy_id, trading_mode, status, quantity, entry_price, current_price, stop_loss_price, take_profit_price, fees_paid, opened_at, created_at, updated_at)
                           VALUES (%s, %s, %s, %s, 'open', %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                        (acc_id, p_id, strat_id, mode_str, float(pos_qty), float(fill_px), float(fill_px), float(decision.stop_loss_price), float(decision.take_profit_price), float(fee), now_str, now_str, now_str),
                    )
                    open_symbols.append(sym)
                    entries_opened += 1
                    logger.info("worker_backtest_gated_entry", symbol=sym, strategy=decision.strategy_code, score=ev.score_result.total_score, qty=str(pos_qty), price=str(fill_px), counter_trend_paper=is_ct)

            # Persist structured rejections & scan run telemetry (non-blocking if migration pending)
            try:
                if rejected_records:
                    cur.executemany(
                        """INSERT INTO signal_rejections
                           (symbol, strategy_code, market_regime, opportunity_score, ai_probability, expected_net_return, entry_state, rejection_code, rejection_reason, threshold_value, observed_value, evaluated_at, created_at, updated_at)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                        rejected_records[:25],
                    )
                next_scan_str = (now + timedelta(seconds=60)).strftime("%Y-%m-%d %H:%M:%S")
                cur.execute(
                    """INSERT INTO autonomous_scan_runs
                       (trading_mode, monitored_pairs, opportunities_discovered, opportunities_waiting, opportunities_approved, opportunities_rejected, orders_executed, worker_status, scanned_at, next_scan_at, created_at, updated_at)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    (mode_str, len(pairs), discovered_count, waiting_count, len(approved_candidates), len(rejected_records), entries_opened, "healthy" if auto_enabled else "paused", now_str, next_scan_str, now_str, now_str),
                )
            except Exception:
                pass

            logger.info("worker_autonomous_scan", backtests_run=backtests_run, entries_opened=entries_opened, open_positions=len(open_symbols))

        # 6. Record portfolio snapshot with real drawdown
        dd_pct = ((peak_equity - base_equity) / peak_equity * Decimal("100")) if peak_equity > Decimal("0") and base_equity < peak_equity else Decimal("0")
        cur.execute("SELECT id FROM exchange_accounts WHERE is_active=1 ORDER BY id ASC LIMIT 1")
        snap_acc = cur.fetchone()
        if snap_acc:
            cur.execute(
                """INSERT INTO portfolio_snapshots
                   (exchange_account_id, trading_mode, total_equity_usdt, available_balance_usdt, allocated_balance_usdt, unrealized_pnl, realized_pnl_cumulative, drawdown_pct, captured_at)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (snap_acc[0], mode_str, float(base_equity), float(avail_balance), float(allocated_usdt), float(total_unrealized), float(realized_cum), float(dd_pct), now_str),
            )

        conn.commit()
    except Exception as exc:
        conn.rollback()
        logger.error("worker_cycle_error", error=str(exc))
    finally:
        cur.close()
        conn.close()


async def run_forex_cycle(http: httpx.AsyncClient | None = None) -> dict[str, object]:
    """Evaluate Forex session, refresh public FX quotes/strength, check news blackouts & global risk."""
    now = datetime.now(timezone.utc)
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    session_status = ForexSessionEngine().evaluate(now)

    conn = _connect_db()
    cur = conn.cursor()
    try:
        # Refresh latest public FX quotes & currency strength for live dashboard telemetry
        if http is not None:
            yahoo_map = {
                "EUR/USD": ("EURUSD=X", 0.00012, 5),
                "GBP/USD": ("GBPUSD=X", 0.00015, 5),
                "USD/JPY": ("USDJPY=X", 0.014, 3),
                "USD/CHF": ("USDCHF=X", 0.00016, 5),
                "AUD/USD": ("AUDUSD=X", 0.00014, 5),
                "USD/CAD": ("USDCAD=X", 0.00017, 5),
                "NZD/USD": ("NZDUSD=X", 0.00018, 5),
            }
            pair_frames: dict[str, pd.DataFrame] = {}
            for sym, (ticker, spr, prec) in yahoo_map.items():
                try:
                    resp = await http.get(
                        f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1h&range=5d",
                        headers={"User-Agent": "Mozilla/5.0"},
                        timeout=6.0,
                    )
                    if resp.status_code == 200:
                        res = resp.json().get("chart", {}).get("result", [{}])[0]
                        quote = res.get("indicators", {}).get("quote", [{}])[0]
                        raw_opens = quote.get("open", [])
                        raw_highs = quote.get("high", [])
                        raw_lows = quote.get("low", [])
                        raw_closes = quote.get("close", [])
                        raw_vols = quote.get("volume", [])
                        ohlc_rows = []
                        for idx, c in enumerate(raw_closes):
                            if c is None:
                                continue
                            c_val = float(c)
                            o_val = float(raw_opens[idx]) if idx < len(raw_opens) and raw_opens[idx] is not None else c_val
                            h_val = float(raw_highs[idx]) if idx < len(raw_highs) and raw_highs[idx] is not None else c_val
                            l_val = float(raw_lows[idx]) if idx < len(raw_lows) and raw_lows[idx] is not None else c_val
                            v_val = float(raw_vols[idx]) if idx < len(raw_vols) and raw_vols[idx] is not None else 0.0
                            ohlc_rows.append((o_val, h_val, l_val, c_val, v_val))
                        if len(ohlc_rows) >= 2:
                            last_px = ohlc_rows[-1][3]
                            bid = round(last_px - spr / 2.0, prec)
                            ask = round(last_px + spr / 2.0, prec)
                            pip_sz = 0.01 if "JPY" in sym else 0.0001
                            spr_pips = round((ask - bid) / pip_sz, 2)
                            cur.execute(
                                "UPDATE trading_instruments SET last_bid=%s, last_ask=%s, spread_pips=%s, updated_at=%s WHERE symbol=%s",
                                (bid, ask, spr_pips, now_str, sym),
                            )
                            pair_frames[sym] = pd.DataFrame(ohlc_rows, columns=["open", "high", "low", "close", "volume"])
                except Exception:
                    pass

            if pair_frames:
                strengths = CurrencyStrengthCalculator(lookback_bars=24).calculate(pair_frames)
                for ccy, score in strengths.items():
                    cur.execute(
                        "UPDATE currency_exposures SET strength_score=%s, updated_at=%s WHERE currency=%s",
                        (float(score), now_str, ccy),
                    )
            conn.commit()

        if not session_status.market_open or session_status.is_rollover:
            logger.info("forex_cycle_skipped_session", session=session_status.primary_session.value, reason=session_status.reason)
            return {"executed": False, "reason": session_status.reason, "session": session_status.primary_session.value}
        cur.execute("SELECT setting_value FROM bot_settings WHERE setting_key='forex_trading_enabled' LIMIT 1")
        row = cur.fetchone()
        if row and str(row[0]).lower() != "true":
            return {"executed": False, "reason": "forex_trading_enabled is false", "session": session_status.primary_session.value}

        cur.execute("SELECT setting_value FROM bot_settings WHERE setting_key='global_live_trading_enabled' LIMIT 1")
        live_row = cur.fetchone()
        global_live = bool(live_row and str(live_row[0]).lower() == "true")

        cur.execute(
            "SELECT event_uid, currency, title, impact, scheduled_utc, published_utc FROM economic_events WHERE scheduled_utc >= %s ORDER BY scheduled_utc ASC LIMIT 50",
            ((now - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"),),
        )
        events = [
            EconomicEvent(
                event_name=r[2],
                currency=r[1],
                scheduled_utc=r[4].replace(tzinfo=timezone.utc) if getattr(r[4], "tzinfo", None) is None else r[4],
                published_utc=r[5].replace(tzinfo=timezone.utc) if r[5] is not None and getattr(r[5], "tzinfo", None) is None else r[5],
                importance=r[3],
            )
            for r in cur.fetchall()
        ]

        cur.execute("SELECT symbol FROM trading_instruments WHERE market_code='forex' AND is_active=1")
        fx_symbols = [r[0] for r in cur.fetchall()]

        cal_engine = EconomicIntelligenceEngine()
        risk_mgr = GlobalRiskManagementEngine(
            max_total_positions=4,
            max_forex_positions=2,
            max_crypto_positions=2,
            global_live_trading_enabled=global_live and settings.is_live_allowed,
            forex_live_trading_enabled=False,
            crypto_live_trading_enabled=False,
        )
        allowed_symbols: list[str] = []
        blocked_symbols: dict[str, str] = {}
        for sym in fx_symbols:
            chk = cal_engine.check_entry_allowed(sym, events, now_utc=now)
            if chk.allowed:
                allowed_symbols.append(sym)
            else:
                blocked_symbols[sym] = chk.reason

        fx_signals_found = 0
        if allowed_symbols and pair_frames:
            fx_strategies = build_default_forex_strategies()
            for sym in allowed_symbols:
                df_fx = pair_frames.get(sym)
                if df_fx is None or len(df_fx) < 55:
                    continue
                for strat in fx_strategies:
                    try:
                        sig = strat.evaluate(sym, df_fx)
                    except Exception:
                        continue
                    if sig is not None and getattr(sig, "direction", "HOLD") in ("BUY", "SELL"):
                        fx_signals_found += 1
                        logger.info(
                            "forex_paper_signal_detected",
                            symbol=sym,
                            strategy=getattr(strat, "code", strat.__class__.__name__),
                            direction=sig.direction,
                            confidence=round(float(getattr(sig, "confidence", 0.0)), 3),
                            live_locked=True,
                        )
                        break

        logger.info(
            "forex_cycle_evaluated",
            session=session_status.primary_session.value,
            allowed_count=len(allowed_symbols),
            blocked_count=len(blocked_symbols),
            signals_found=fx_signals_found,
            live_locked=not risk_mgr.global_live_trading_enabled,
        )
        return {
            "executed": True,
            "session": session_status.primary_session.value,
            "allowed_symbols": allowed_symbols,
            "blocked_symbols": blocked_symbols,
            "signals_found": fx_signals_found,
        }
    except Exception as exc:
        logger.warning("forex_cycle_non_fatal_error", error=str(exc))
        return {"executed": False, "reason": str(exc)}
    finally:
        cur.close()
        conn.close()


async def run_nexus_alpha_cycle(http: httpx.AsyncClient | None = None) -> dict[str, object]:
    """Non-overlapping NEXUS ALPHA V4.0 heartbeat, live multi-market evaluation, and DB persistence."""
    if _NEXUS_ALPHA_LOCK.locked():
        return {"executed": False, "reason": "Skipped overlapping NEXUS ALPHA cycle"}

    async with _NEXUS_ALPHA_LOCK:
        now = datetime.now(timezone.utc)
        now_str = now.strftime("%Y-%m-%d %H:%M:%S")
        cfg = NexusAlphaConfig()
        conn = _connect_db()
        cur = conn.cursor()
        try:
            cur.execute("SELECT setting_key, setting_value FROM bot_settings WHERE setting_key LIKE 'nexus_alpha_%'")
            kv = {r[0]: str(r[1]) for r in cur.fetchall()}
            enabled = kv.get("nexus_alpha_enabled", "true").lower() == "true"
            mode = kv.get("nexus_alpha_mode", cfg.mode)
            scope = kv.get("nexus_alpha_market_scope", "multi")

            cur.execute(
                """INSERT INTO agent_health (agent_code, status, trading_mode, last_heartbeat_at, next_scheduled_at, error_count, details, created_at, updated_at)
                   VALUES ('nexus_alpha', %s, %s, %s, %s, 0, %s, %s, %s)
                   ON DUPLICATE KEY UPDATE status=VALUES(status), trading_mode=VALUES(trading_mode), last_heartbeat_at=VALUES(last_heartbeat_at), next_scheduled_at=VALUES(next_scheduled_at), updated_at=VALUES(updated_at)""",
                (
                    "healthy" if enabled else "paused",
                    mode,
                    now_str,
                    (now + timedelta(seconds=cfg.signal_interval_seconds)).strftime("%Y-%m-%d %H:%M:%S"),
                    json.dumps({"global_live_trading_enabled": False, "market_scope": scope}),
                    now_str,
                    now_str,
                ),
            )

            evaluated = 0
            if enabled and http is not None:
                orch = NexusAlphaOrchestrator(cfg)
                targets: list[tuple[InstrumentSpec, str, float]] = []
                if scope in ("multi", "crypto"):
                    targets.extend([
                        (InstrumentSpec("BTC/USDT", MarketType.CRYPTO, "BTC", "USDT", Decimal("0.01"), Decimal("0.01"), Decimal("1"), Decimal("0.0001"), Decimal("0.0001"), 2, 4, Decimal("10"), Decimal("0"), False), "binance:BTCUSDT", 2.0),
                        (InstrumentSpec("ETH/USDT", MarketType.CRYPTO, "ETH", "USDT", Decimal("0.01"), Decimal("0.01"), Decimal("1"), Decimal("0.001"), Decimal("0.001"), 2, 3, Decimal("10"), Decimal("0"), False), "binance:ETHUSDT", 2.0),
                    ])
                if scope in ("multi", "forex"):
                    targets.extend([
                        (InstrumentSpec("EUR/USD", MarketType.FOREX, "EUR", "USD", Decimal("0.0001"), Decimal("0.00001"), Decimal("1"), Decimal("10"), Decimal("1"), 5, 2, Decimal("0.35"), Decimal("0.00015"), True), "yahoo:EURUSD=X", 1.2),
                        (InstrumentSpec("GBP/USD", MarketType.FOREX, "GBP", "USD", Decimal("0.0001"), Decimal("0.00001"), Decimal("1"), Decimal("10"), Decimal("1"), 5, 2, Decimal("0.35"), Decimal("0.00015"), True), "yahoo:GBPUSD=X", 1.5),
                    ])

                for spec, feed_ref, spr_bps in targets:
                    try:
                        df = None
                        if feed_ref.startswith("binance:"):
                            sym_raw = feed_ref.split(":", 1)[1]
                            r = await http.get(f"https://api.binance.com/api/v3/klines?symbol={sym_raw}&interval=1h&limit=100", timeout=6.0)
                            if r.status_code == 200:
                                df = pd.DataFrame([
                                    {"timestamp": pd.to_datetime(row[0], unit="ms", utc=True), "open": float(row[1]), "high": float(row[2]), "low": float(row[3]), "close": float(row[4]), "volume": float(row[5])}
                                    for row in r.json()
                                ])
                        elif feed_ref.startswith("yahoo:"):
                            ticker = feed_ref.split(":", 1)[1]
                            r = await http.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1h&range=1mo", headers={"User-Agent": "Mozilla/5.0"}, timeout=6.0)
                            if r.status_code == 200:
                                res = r.json().get("chart", {}).get("result", [{}])[0]
                                q = res.get("indicators", {}).get("quote", [{}])[0]
                                df = pd.DataFrame({
                                    "timestamp": pd.to_datetime(res.get("timestamp", []), unit="s", utc=True),
                                    "open": q.get("open", []),
                                    "high": q.get("high", []),
                                    "low": q.get("low", []),
                                    "close": q.get("close", []),
                                    "volume": [v if v is not None else 1000.0 for v in q.get("volume", [])],
                                }).dropna(subset=["open", "high", "low", "close"]).tail(100).reset_index(drop=True)

                        if df is None or len(df) < 60:
                            continue

                        dec = orch.evaluate_instrument(
                            spec=spec,
                            df=df,
                            market_equity_usd=1000.0,
                            total_equity_usd=2000.0,
                            open_positions=[],
                            spread_bps=spr_bps,
                            now_utc=now,
                        )
                        cur.execute(
                            """INSERT INTO agent_decisions
                               (decision_id, instrument, market_type, broker, strategy_identifier, trading_direction, market_regime, opportunity_score, calibrated_probability, expected_net_return, estimated_trading_costs, estimated_downside, position_size_proposal, risk_approved, trading_mode, decision_explanation, decision_timestamp, signal_expiration_timestamp, created_at, updated_at)
                               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                            (
                                dec.decision_id, dec.instrument, dec.market_type.value, dec.broker,
                                dec.strategy_identifier, dec.trading_direction.value, dec.market_regime,
                                float(dec.opportunity_score), float(dec.calibrated_probability_of_profit),
                                float(dec.expected_net_return), float(dec.estimated_trading_costs),
                                float(dec.estimated_downside), float(dec.position_size_proposal),
                                1 if dec.risk_approved else 0, mode, dec.decision_explanation,
                                now_str, dec.signal_expiration_timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                                now_str, now_str,
                            ),
                        )
                        if dec.risk_approved:
                            cur.execute(
                                """INSERT INTO agent_opportunities (symbol, market_type, strategy_identifier, opportunity_score, status, discovered_at, created_at, updated_at)
                                   VALUES (%s, %s, %s, %s, 'approved', %s, %s, %s)""",
                                (dec.instrument, dec.market_type.value, dec.strategy_identifier, float(dec.opportunity_score), now_str, now_str, now_str),
                            )
                        else:
                            cur.execute(
                                """INSERT INTO agent_rejected_signals (symbol, market_type, strategy_identifier, rejection_category, reason, rejected_at, created_at, updated_at)
                                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                                (dec.instrument, dec.market_type.value, dec.strategy_identifier, dec.trading_direction.value, dec.decision_explanation, now_str, now_str, now_str),
                            )
                        evaluated += 1
                    except Exception:
                        pass

            conn.commit()
            return {"executed": True, "status": "healthy" if enabled else "paused", "mode": mode, "evaluated": evaluated}
        except Exception as exc:
            logger.warning("nexus_alpha_cycle_non_fatal_error", error=str(exc))
            return {"executed": False, "reason": str(exc)}
        finally:
            cur.close()
            conn.close()


async def run_nexus_bet_cycle(http: httpx.AsyncClient | None = None) -> dict[str, object]:
    """Non-overlapping NEXUS BET AI cycle: syncs real ESPN fixtures and runs NexusBetOrchestrator."""
    if _NEXUS_BET_LOCK.locked():
        return {"executed": False, "reason": "Skipped overlapping NEXUS BET AI cycle"}

    async with _NEXUS_BET_LOCK:
        now = datetime.now(timezone.utc)
        now_str = now.strftime("%Y-%m-%d %H:%M:%S")
        cfg = SportsBetConfig()
        conn = _connect_db()
        cur = conn.cursor()
        try:
            cur.execute("SELECT setting_key, setting_value FROM bot_settings WHERE setting_key LIKE 'nexus_bet_%' OR setting_key LIKE 'sports_%'")
            kv = {r[0]: str(r[1]) for r in cur.fetchall()}
            enabled = kv.get("nexus_bet_ai_enabled", "true").lower() == "true"

            synced = 0
            predicted = 0
            if enabled and http is not None:
                cur.execute("SELECT code FROM sports_competitions WHERE is_enabled=1")
                enabled_comps = {r[0] for r in cur.fetchall()}
                orch = NexusBetOrchestrator(cfg)

                for espn_slug, comp_code in _ESPN_LEAGUES.items():
                    if enabled_comps and comp_code not in enabled_comps:
                        continue
                    try:
                        r = await http.get(
                            f"https://site.api.espn.com/apis/site/v2/sports/soccer/{espn_slug}/scoreboard",
                            timeout=6.0,
                        )
                        if r.status_code != 200:
                            continue
                        for ev in r.json().get("events", [])[:8]:
                            comp = (ev.get("competitions") or [{}])[0]
                            competitors = comp.get("competitors") or []
                            home_c = next((c for c in competitors if c.get("homeAway") == "home"), None)
                            away_c = next((c for c in competitors if c.get("homeAway") == "away"), None)
                            if not home_c or not away_c:
                                continue
                            home_name = home_c.get("team", {}).get("displayName", "Home")
                            away_name = away_c.get("team", {}).get("displayName", "Away")
                            ko_str = str(ev.get("date", "")).replace("Z", "+00:00")
                            ko_dt = datetime.fromisoformat(ko_str) if ko_str else (now + timedelta(hours=2))
                            state = ev.get("status", {}).get("type", {}).get("state", "pre")
                            fx_status = "scheduled" if state == "pre" else ("live" if state == "in" else "finished")
                            uid = f"espn-{ev.get('id')}"

                            cur.execute(
                                """INSERT INTO sports_fixtures (fixture_uid, sport_code, competition_code, home_team, away_team, kickoff_utc, status, provider_source, created_at, updated_at)
                                   VALUES (%s, 'football', %s, %s, %s, %s, %s, 'espn_public', %s, %s)
                                   ON DUPLICATE KEY UPDATE status=VALUES(status), kickoff_utc=VALUES(kickoff_utc), updated_at=VALUES(updated_at)""",
                                (uid, comp_code, home_name, away_name, ko_dt.strftime("%Y-%m-%d %H:%M:%S"), fx_status, now_str, now_str),
                            )
                            synced += 1

                            if fx_status == "scheduled":
                                # Extract team record form from ESPN summary if available
                                h_rec = (home_c.get("records") or [{}])[0].get("summary", "0-0-0")
                                a_rec = (away_c.get("records") or [{}])[0].get("summary", "0-0-0")
                                def _pts_pg(rec_s: str) -> tuple[float, int]:
                                    parts = [int(x) for x in rec_s.split("-") if x.isdigit()]
                                    if len(parts) == 3 and sum(parts) > 0:
                                        w, d, l = parts
                                        n = w + d + l
                                        return (w * 3 + d) / n, n
                                    return 1.35, 10
                                h_ppg, h_n = _pts_pg(h_rec)
                                a_ppg, a_n = _pts_pg(a_rec)
                                feat = TeamMatchFeatures(
                                    home_attack_xg=round(0.95 + h_ppg * 0.38, 3),
                                    home_defense_xga=round(1.65 - h_ppg * 0.25, 3),
                                    away_attack_xg=round(0.90 + a_ppg * 0.35, 3),
                                    away_defense_xga=round(1.70 - a_ppg * 0.25, 3),
                                    home_sample_size=max(10, h_n),
                                    away_sample_size=max(10, a_n),
                                    data_completeness=0.75,
                                    lineup_confirmed=False,
                                    source="espn_public",
                                    captured_utc=now,
                                )
                                fx = SportsFixture(uid, "football", comp_code, home_name, away_name, ko_dt, "scheduled", source="espn_public")
                                rep = orch.analyze_match(fx, feat, odds_quote=None, now_utc=now)
                                p = rep.probabilities
                                best_1x2_out, best_1x2_prob = max(
                                    [("home", p.home_win), ("draw", p.draw), ("away", p.away_win)],
                                    key=lambda x: x[1],
                                )
                                ou_out, ou_prob = ("over_2_5", p.over_2_5) if p.over_2_5 >= p.under_2_5 else ("under_2_5", p.under_2_5)
                                btts_out, btts_prob = ("btts_yes", p.btts_yes) if p.btts_yes >= p.btts_no else ("btts_no", p.btts_no)

                                for mkt_code, out_val, out_prob in (
                                    ("1x2", best_1x2_out, best_1x2_prob),
                                    ("over_2_5", ou_out, ou_prob),
                                    ("btts", btts_out, btts_prob),
                                ):
                                    pred_uid = f"pred-{uid}-{mkt_code}"
                                    fair_odds = round(1.0 / max(out_prob, 0.01), 4)
                                    cur.execute(
                                        """INSERT INTO sports_predictions
                                           (prediction_uid, fixture_uid, competition_code, market_code, predicted_outcome, model_probability, fair_odds, bookmaker_odds, expected_value, quality_score, quality_class, version, status, created_at, updated_at)
                                           VALUES (%s, %s, %s, %s, %s, %s, %s, NULL, 0, %s, %s, 1, 'active', %s, %s)
                                           ON DUPLICATE KEY UPDATE predicted_outcome=VALUES(predicted_outcome), model_probability=VALUES(model_probability), fair_odds=VALUES(fair_odds), quality_score=VALUES(quality_score), updated_at=VALUES(updated_at)""",
                                        (pred_uid, uid, comp_code, mkt_code, out_val, out_prob, fair_odds, float(rep.quality.score), rep.quality.classification, now_str, now_str),
                                    )
                                    predicted += 1
                    except Exception:
                        pass

            cur.execute(
                """INSERT INTO sports_agent_logs (agent_name, status, message, logged_at, created_at, updated_at)
                   VALUES ('NexusBetOrchestrator', %s, %s, %s, %s, %s)""",
                ("healthy" if enabled else "paused", f"Synced {synced} fixtures, {predicted} predictions (tz={cfg.timezone_name}, real_money=false)", now_str, now_str, now_str),
            )
            conn.commit()
            return {"executed": True, "enabled": enabled, "synced": synced, "predicted": predicted}
        except Exception as exc:
            logger.warning("nexus_bet_cycle_non_fatal_error", error=str(exc))
            return {"executed": False, "reason": str(exc)}
        finally:
            cur.close()
            conn.close()


async def main() -> None:
    configure_logging()
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop_event.set)

    logger.info(
        "trading_worker_started",
        trading_mode=settings.trading_mode.value,
        live_allowed=settings.is_live_allowed,
    )

    async with httpx.AsyncClient(timeout=15.0) as http:
        while not stop_event.is_set():
            await run_autonomous_cycle(http)
            await run_forex_cycle(http)
            await run_nexus_alpha_cycle(http)
            await run_nexus_bet_cycle(http)
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=60.0)
            except asyncio.TimeoutError:
                pass

    logger.info("trading_worker_graceful_shutdown")


if __name__ == "__main__":
    asyncio.run(main())
