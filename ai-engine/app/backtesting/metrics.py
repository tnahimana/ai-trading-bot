from dataclasses import dataclass
from decimal import Decimal
import math
import numpy as np


@dataclass(frozen=True)
class SimulatedTrade:
    entry_index: int
    exit_index: int
    entry_price: Decimal
    exit_price: Decimal
    quantity: Decimal
    gross_pnl: Decimal
    total_fees: Decimal
    net_pnl: Decimal
    return_pct: Decimal
    exit_reason: str


@dataclass(frozen=True)
class PerformanceMetrics:
    gross_profit: Decimal
    net_profit: Decimal
    roi_pct: Decimal
    annualized_return_pct: Decimal
    max_drawdown_pct: Decimal
    sharpe_ratio: Decimal
    sortino_ratio: Decimal
    calmar_ratio: Decimal
    profit_factor: Decimal
    win_rate_pct: Decimal
    avg_win: Decimal
    avg_loss: Decimal
    expected_profit_per_trade: Decimal
    total_fees: Decimal
    total_trades: int
    market_exposure_pct: Decimal
    max_consecutive_losses: int
    passed_validation: bool


def calculate_performance_metrics(
    equity_curve: list[Decimal],
    trades: list[SimulatedTrade],
    initial_capital: Decimal,
    total_bars: int,
    periods_per_year: float = 8760.0,
    min_trades_for_validation: int = 30,
) -> PerformanceMetrics:
    if initial_capital <= Decimal("0"):
        raise ValueError("initial_capital must be positive")

    final_equity = equity_curve[-1] if equity_curve else initial_capital
    net_profit = final_equity - initial_capital
    total_fees = sum((t.total_fees for t in trades), Decimal("0"))
    gross_profit = net_profit + total_fees
    roi_pct = (net_profit / initial_capital) * Decimal("100")

    # Max drawdown
    peak = initial_capital
    max_dd = Decimal("0")
    for eq in equity_curve:
        if eq > peak:
            peak = eq
        if peak > Decimal("0"):
            dd = ((peak - eq) / peak) * Decimal("100")
            if dd > max_dd:
                max_dd = dd

    # Bar-by-bar returns for Sharpe / Sortino
    eq_floats = np.array([float(e) for e in equity_curve], dtype=float)
    if len(eq_floats) > 1:
        returns = np.diff(eq_floats) / np.where(eq_floats[:-1] > 0, eq_floats[:-1], 1.0)
        mean_ret = float(np.mean(returns))
        std_ret = float(np.std(returns, ddof=0))
        downside = returns[returns < 0.0]
        downside_std = float(np.std(downside, ddof=0)) if len(downside) > 0 else 0.0

        sharpe = (mean_ret / std_ret) * math.sqrt(periods_per_year) if std_ret > 1e-12 else 0.0
        sortino = (mean_ret / downside_std) * math.sqrt(periods_per_year) if downside_std > 1e-12 else 0.0
    else:
        sharpe = 0.0
        sortino = 0.0

    years = max(total_bars / periods_per_year, 1e-6)
    total_ratio = float(final_equity / initial_capital)
    ann_return_pct = ((total_ratio ** (1.0 / years)) - 1.0) * 100.0 if total_ratio > 0 else -100.0
    calmar = ann_return_pct / float(max_dd) if max_dd > Decimal("0") else 0.0

    wins = [t for t in trades if t.net_pnl > Decimal("0")]
    losses = [t for t in trades if t.net_pnl <= Decimal("0")]

    gross_win = sum((t.net_pnl for t in wins), Decimal("0"))
    gross_loss = abs(sum((t.net_pnl for t in losses), Decimal("0")))
    profit_factor = (
        (gross_win / gross_loss)
        if gross_loss > Decimal("0")
        else (Decimal("99.99") if gross_win > Decimal("0") else Decimal("0"))
    )

    n_trades = len(trades)
    win_rate_pct = (Decimal(len(wins)) / Decimal(n_trades) * Decimal("100")) if n_trades > 0 else Decimal("0")
    avg_win = (gross_win / Decimal(len(wins))) if wins else Decimal("0")
    avg_loss = (-gross_loss / Decimal(len(losses))) if losses else Decimal("0")
    expectancy = (sum((t.net_pnl for t in trades), Decimal("0")) / Decimal(n_trades)) if n_trades > 0 else Decimal("0")

    bars_in_market = sum((t.exit_index - t.entry_index) for t in trades)
    exposure_pct = (Decimal(bars_in_market) / Decimal(max(total_bars, 1))) * Decimal("100")

    max_consec_losses = 0
    current_streak = 0
    for t in trades:
        if t.net_pnl <= Decimal("0"):
            current_streak += 1
            max_consec_losses = max(max_consec_losses, current_streak)
        else:
            current_streak = 0

    passed = (
        net_profit > Decimal("0")
        and profit_factor > Decimal("1.5")
        and Decimal(str(round(sharpe, 4))) > Decimal("1.0")
        and max_dd < Decimal("10.0")
        and expectancy > Decimal("0")
        and n_trades >= min_trades_for_validation
    )

    return PerformanceMetrics(
        gross_profit=gross_profit.quantize(Decimal("0.0001")),
        net_profit=net_profit.quantize(Decimal("0.0001")),
        roi_pct=roi_pct.quantize(Decimal("0.0001")),
        annualized_return_pct=Decimal(str(round(ann_return_pct, 4))),
        max_drawdown_pct=max_dd.quantize(Decimal("0.0001")),
        sharpe_ratio=Decimal(str(round(sharpe, 4))),
        sortino_ratio=Decimal(str(round(sortino, 4))),
        calmar_ratio=Decimal(str(round(calmar, 4))),
        profit_factor=profit_factor.quantize(Decimal("0.0001")),
        win_rate_pct=win_rate_pct.quantize(Decimal("0.0001")),
        avg_win=avg_win.quantize(Decimal("0.0001")),
        avg_loss=avg_loss.quantize(Decimal("0.0001")),
        expected_profit_per_trade=expectancy.quantize(Decimal("0.0001")),
        total_fees=total_fees.quantize(Decimal("0.0001")),
        total_trades=n_trades,
        market_exposure_pct=exposure_pct.quantize(Decimal("0.0001")),
        max_consecutive_losses=max_consec_losses,
        passed_validation=passed,
    )
