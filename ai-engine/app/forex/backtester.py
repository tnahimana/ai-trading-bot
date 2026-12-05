"""Realistic Forex backtester and walk-forward optimizer with spread, commission, slippage, and swap costs."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import math
from typing import Callable, Dict, List, Optional
import numpy as np
import pandas as pd

from app.brokers.adapters import InstrumentSpec
from app.forex.multi_market_risk import UnifiedPositionManagementEngine
from app.forex.regime_and_sizing import ForexMarketRegimeEngine, ForexPositionSizingEngine
from app.forex.strategies import BaseForexStrategy


@dataclass(frozen=True)
class ForexBacktestConfig:
    initial_capital_usd: float = 1000.0
    risk_per_trade_pct: float = 0.0025  # 0.25%
    spread_pips: float = 1.2
    slippage_bps: float = 1.0
    commission_bps: float = 0.35
    daily_financing_rate: float = 0.00015
    max_leverage: float = 1.0
    quote_to_usd_rate: float = 1.0


@dataclass(frozen=True)
class ForexBacktestMetrics:
    symbol: str
    strategy_name: str
    total_trades: int
    win_rate_pct: float
    net_profit_usd: float
    roi_pct: float
    profit_factor: float
    sharpe_ratio: float
    max_drawdown_pct: float
    total_costs_usd: float
    passed_validation: bool


@dataclass(frozen=True)
class ForexWalkForwardResult:
    strategy_name: str
    folds: int
    oos_net_profit_usd: float
    oos_roi_pct: float
    oos_avg_sharpe: float
    oos_max_drawdown_pct: float
    oos_total_trades: int
    validated: bool


def _enrich_regime_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    close = out["close"].astype(float)
    high = out["high"].astype(float)
    low = out["low"].astype(float)
    out["ema_21"] = close.ewm(span=21, adjust=False).mean()
    out["ema_50"] = close.ewm(span=50, adjust=False).mean()
    out["ema_200"] = close.ewm(span=200, adjust=False).mean()

    prev_close = close.shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    out["atr_14"] = tr.rolling(14, min_periods=1).mean()

    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
    atr_safe = out["atr_14"].replace(0.0, np.nan)
    plus_di = 100.0 * (plus_dm.rolling(14, min_periods=1).mean() / atr_safe)
    minus_di = 100.0 * (minus_dm.rolling(14, min_periods=1).mean() / atr_safe)
    dx = (100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan)).fillna(0.0)
    out["adx_14"] = dx.rolling(14, min_periods=1).mean()
    out["hist_vol_20"] = close.pct_change().rolling(20, min_periods=2).std().fillna(0.0) * math.sqrt(252 * 24)
    return out


class ForexBacktester:
    """Bar-by-bar Forex backtester modeling spread, slippage, commission, financing, and 1x leverage."""

    def __init__(self, config: Optional[ForexBacktestConfig] = None) -> None:
        self.config = config or ForexBacktestConfig()
        self.regime_engine = ForexMarketRegimeEngine()
        self.sizer = ForexPositionSizingEngine()

    def run(
        self,
        spec: InstrumentSpec,
        df_raw: pd.DataFrame,
        strategy: BaseForexStrategy,
        warmup_bars: int = 60,
        currency_strengths: Optional[Dict[str, float]] = None,
    ) -> ForexBacktestMetrics:
        df = _enrich_regime_features(df_raw)
        cfg = self.config
        equity = cfg.initial_capital_usd
        peak_equity = equity
        max_dd_pct = 0.0
        trade_pnls: List[float] = []
        total_costs = 0.0

        open_trade: Optional[Dict[str, float | str | int]] = None
        pip = float(spec.pip_size)
        half_spread = (cfg.spread_pips * pip) / 2.0
        slip = cfg.slippage_bps / 10000.0

        for i in range(warmup_bars, len(df)):
            bar = df.iloc[i]
            high = float(bar["high"])
            low = float(bar["low"])
            close = float(bar["close"])

            if open_trade is not None:
                side = str(open_trade["side"])
                sl = float(open_trade["sl"])
                tp = float(open_trade["tp"])
                entry_px = float(open_trade["entry_px"])
                units = float(open_trade["units"])
                entry_bar = int(open_trade["entry_bar"])

                exit_px: Optional[float] = None
                if side == "buy":
                    if low <= sl:
                        exit_px = sl * (1.0 - slip) - half_spread
                    elif high >= tp:
                        exit_px = tp * (1.0 - slip) - half_spread
                else:
                    if high >= sl:
                        exit_px = sl * (1.0 + slip) + half_spread
                    elif low <= tp:
                        exit_px = tp * (1.0 + slip) + half_spread

                if exit_px is not None or i == len(df) - 1:
                    if exit_px is None:
                        exit_px = (close - half_spread) if side == "buy" else (close + half_spread)
                    bars_held = max(1, i - entry_bar)
                    nights = bars_held // 24
                    notional_usd = units * entry_px * cfg.quote_to_usd_rate
                    comm_usd = notional_usd * (cfg.commission_bps / 10000.0) * 2.0
                    fin_usd = UnifiedPositionManagementEngine.calculate_overnight_financing_usd(
                        notional_usd=notional_usd,
                        daily_financing_rate=cfg.daily_financing_rate,
                        nights_held=nights,
                    )
                    spread_usd = cfg.spread_pips * pip * units * cfg.quote_to_usd_rate
                    net_pnl = UnifiedPositionManagementEngine.calculate_net_pnl_usd(
                        side=side,
                        entry_price=entry_px,
                        exit_price=exit_px,
                        quantity=units,
                        quote_to_usd_rate=cfg.quote_to_usd_rate,
                        commission_usd=comm_usd,
                        financing_usd=fin_usd,
                        spread_cost_usd=spread_usd,
                    )
                    total_costs += comm_usd + fin_usd + spread_usd
                    equity += net_pnl
                    trade_pnls.append(net_pnl)
                    peak_equity = max(peak_equity, equity)
                    dd = ((peak_equity - equity) / peak_equity) * 100.0 if peak_equity > 0 else 0.0
                    max_dd_pct = max(max_dd_pct, dd)
                    open_trade = None
                continue

            window = df.iloc[max(0, i - 119) : i + 1]
            reg = self.regime_engine.classify(window, spread_pips=Decimal(str(cfg.spread_pips)))
            sig = strategy.generate_signal(
                symbol=spec.symbol,
                df=window,
                regime=reg.regime,
                currency_strengths=currency_strengths,
            )
            if sig is None:
                continue

            entry_raw = close + half_spread if sig.side == "buy" else close - half_spread
            entry_px = entry_raw * (1.0 + slip if sig.side == "buy" else 1.0 - slip)
            sizing = self.sizer.calculate(
                spec=spec,
                account_equity_usd=Decimal(str(max(equity, 1.0))),
                risk_pct=Decimal(str(cfg.risk_per_trade_pct)),
                entry_price=Decimal(str(round(entry_px, spec.price_precision))),
                stop_loss_price=Decimal(str(round(sig.stop_loss, spec.price_precision))),
                quote_to_usd_rate=Decimal(str(cfg.quote_to_usd_rate)),
                max_leverage=Decimal(str(cfg.max_leverage)),
            )
            if not sizing.approved or sizing.units <= Decimal("0"):
                continue

            open_trade = {
                "side": sig.side,
                "entry_px": entry_px,
                "sl": sig.stop_loss,
                "tp": sig.take_profit,
                "units": float(sizing.units),
                "entry_bar": i,
            }

        total_trades = len(trade_pnls)
        wins = [p for p in trade_pnls if p > 0]
        losses = [abs(p) for p in trade_pnls if p < 0]
        gross_win = sum(wins)
        gross_loss = sum(losses)
        pf = (gross_win / gross_loss) if gross_loss > 0 else (2.0 if gross_win > 0 else 0.0)
        win_rate = (len(wins) / total_trades * 100.0) if total_trades > 0 else 0.0
        net_profit = equity - cfg.initial_capital_usd
        roi_pct = (net_profit / cfg.initial_capital_usd) * 100.0
        if len(trade_pnls) >= 2 and np.std(trade_pnls) > 1e-9:
            sharpe = float((np.mean(trade_pnls) / np.std(trade_pnls)) * math.sqrt(len(trade_pnls)))
        else:
            sharpe = 0.0

        passed = total_trades >= 5 and net_profit > 0 and pf >= 1.25 and max_dd_pct <= 8.0 and sharpe > 0.5
        return ForexBacktestMetrics(
            symbol=spec.symbol,
            strategy_name=strategy.name,
            total_trades=total_trades,
            win_rate_pct=round(win_rate, 2),
            net_profit_usd=round(net_profit, 2),
            roi_pct=round(roi_pct, 2),
            profit_factor=round(pf, 3),
            sharpe_ratio=round(sharpe, 3),
            max_drawdown_pct=round(max_dd_pct, 2),
            total_costs_usd=round(total_costs, 2),
            passed_validation=passed,
        )

    def walk_forward_validate(
        self,
        spec: InstrumentSpec,
        df_raw: pd.DataFrame,
        strategy_factory: Callable[[], BaseForexStrategy],
        test_window_bars: int = 300,
        warmup_bars: int = 60,
    ) -> ForexWalkForwardResult:
        """Chronological out-of-sample walk-forward evaluation."""
        n = len(df_raw)
        cursor = warmup_bars
        fold_profits: List[float] = []
        fold_sharpes: List[float] = []
        fold_dds: List[float] = []
        total_trades = 0

        while cursor + test_window_bars <= n:
            fold_df = df_raw.iloc[cursor - warmup_bars : cursor + test_window_bars].reset_index(drop=True)
            m = self.run(spec, fold_df, strategy_factory(), warmup_bars=warmup_bars)
            fold_profits.append(m.net_profit_usd)
            fold_sharpes.append(m.sharpe_ratio)
            fold_dds.append(m.max_drawdown_pct)
            total_trades += m.total_trades
            cursor += test_window_bars

        oos_net = round(sum(fold_profits), 2)
        oos_roi = round((oos_net / self.config.initial_capital_usd) * 100.0, 2)
        avg_sharpe = round(float(np.mean(fold_sharpes)) if fold_sharpes else 0.0, 3)
        max_dd = round(max(fold_dds) if fold_dds else 0.0, 2)
        validated = len(fold_profits) >= 2 and oos_net > 0 and avg_sharpe > 0.3 and max_dd <= 8.0 and total_trades >= 6
        return ForexWalkForwardResult(
            strategy_name=strategy_factory().name,
            folds=len(fold_profits),
            oos_net_profit_usd=oos_net,
            oos_roi_pct=oos_roi,
            oos_avg_sharpe=avg_sharpe,
            oos_max_drawdown_pct=max_dd,
            oos_total_trades=total_trades,
            validated=validated,
        )
