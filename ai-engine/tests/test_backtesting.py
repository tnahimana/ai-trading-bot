from decimal import Decimal
import pandas as pd

from app.backtesting.simulator import BacktestConfig, RealisticBacktester
from app.backtesting.validation import BenchmarkSuite, MonteCarloSimulator, WalkForwardValidator
from app.strategies.baseline import TrendFollowingStrategy


def _make_trending_ohlcv(n: int = 300) -> pd.DataFrame:
    rows = []
    price = 100.0
    for i in range(n):
        # Oscillating uptrend: 6 bars up, 4 bars pullback so RSI stays in 50-68 range
        phase = i % 10
        delta = 0.55 if phase < 6 else -0.45
        open_p = price
        close_p = max(10.0, price + delta)
        high_p = max(open_p, close_p) * 1.008
        low_p = min(open_p, close_p) * 0.992
        rows.append(
            {
                "open": open_p,
                "high": high_p,
                "low": low_p,
                "close": close_p,
                "volume": 500.0 + (i % 7) * 50.0,
            }
        )
        price = close_p
    return pd.DataFrame(rows)


def test_realistic_backtester_applies_fees_slippage_and_delay():
    df = _make_trending_ohlcv(250)
    cfg = BacktestConfig(
        initial_capital=Decimal("10000"),
        fee_rate=Decimal("0.001"),
        half_spread_bps=Decimal("2.5"),
        slippage_bps=Decimal("5.0"),
        execution_delay_candles=1,
        min_trades_for_validation=1,
    )
    bt = RealisticBacktester(config=cfg)
    result = bt.run("BTC/USDT", df, TrendFollowingStrategy(), warmup_bars=60)

    assert len(result.equity_curve) > 100
    assert result.metrics.total_trades >= 1
    assert result.metrics.total_fees > Decimal("0")

    csv_text = result.to_csv()
    assert "entry_price,exit_price,quantity,gross_pnl,total_fees,net_pnl" in csv_text


def test_walk_forward_and_monte_carlo_and_benchmarks():
    df = _make_trending_ohlcv(400)
    cfg = BacktestConfig(initial_capital=Decimal("10000"), min_trades_for_validation=1)
    bt = RealisticBacktester(config=cfg)
    wf = WalkForwardValidator(backtester=bt)

    folds = wf.validate("BTC/USDT", df, TrendFollowingStrategy(), test_window_bars=120, warmup_bars=60)
    assert len(folds) == 2
    assert folds[0].test_end_idx == folds[1].test_start_idx  # Strictly chronological, non-overlapping

    full_res = bt.run("BTC/USDT", df, TrendFollowingStrategy(), warmup_bars=60)
    mc = MonteCarloSimulator().simulate(full_res.trades, Decimal("10000"), n_simulations=100, seed=7)
    assert mc.p05_final_equity <= mc.p50_final_equity <= mc.p95_final_equity

    bh = BenchmarkSuite.buy_and_hold(df, Decimal("10000"))
    cash = BenchmarkSuite.cash_baseline()
    assert Decimal(bh["net_profit"]) > Decimal("0")
    assert cash["net_profit"] == "0.0000"
