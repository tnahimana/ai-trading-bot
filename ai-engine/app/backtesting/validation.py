from dataclasses import dataclass
from decimal import Decimal
import numpy as np
import pandas as pd

from app.backtesting.metrics import SimulatedTrade
from app.backtesting.simulator import BacktestConfig, BacktestResult, RealisticBacktester
from app.strategies.base import BaseStrategy


@dataclass(frozen=True)
class WalkForwardFoldResult:
    fold_index: int
    test_start_idx: int
    test_end_idx: int
    net_profit: Decimal
    sharpe_ratio: Decimal
    max_drawdown_pct: Decimal
    total_trades: int


class WalkForwardValidator:
    """Chronological rolling out-of-sample walk-forward validator."""

    def __init__(self, backtester: RealisticBacktester | None = None) -> None:
        self.backtester = backtester or RealisticBacktester()

    def validate(
        self,
        symbol: str,
        df: pd.DataFrame,
        strategy: BaseStrategy,
        test_window_bars: int = 200,
        warmup_bars: int = 60,
    ) -> list[WalkForwardFoldResult]:
        results: list[WalkForwardFoldResult] = []
        n = len(df)
        fold = 0
        cursor = warmup_bars

        while cursor + test_window_bars <= n:
            fold_df = df.iloc[cursor - warmup_bars : cursor + test_window_bars].reset_index(drop=True)
            res: BacktestResult = self.backtester.run(
                symbol=symbol,
                df_raw=fold_df,
                strategy=strategy,
                warmup_bars=warmup_bars,
            )
            results.append(
                WalkForwardFoldResult(
                    fold_index=fold,
                    test_start_idx=cursor,
                    test_end_idx=cursor + test_window_bars,
                    net_profit=res.metrics.net_profit,
                    sharpe_ratio=res.metrics.sharpe_ratio,
                    max_drawdown_pct=res.metrics.max_drawdown_pct,
                    total_trades=res.metrics.total_trades,
                )
            )
            fold += 1
            cursor += test_window_bars

        return results


@dataclass(frozen=True)
class MonteCarloSummary:
    simulations: int
    p05_final_equity: Decimal
    p50_final_equity: Decimal
    p95_final_equity: Decimal
    p95_max_drawdown_pct: Decimal


class MonteCarloSimulator:
    """Resamples historical trade returns to stress-test drawdown and equity distributions."""

    def simulate(
        self,
        trades: list[SimulatedTrade],
        initial_capital: Decimal,
        n_simulations: int = 500,
        seed: int = 42,
    ) -> MonteCarloSummary:
        if not trades:
            return MonteCarloSummary(
                simulations=n_simulations,
                p05_final_equity=initial_capital,
                p50_final_equity=initial_capital,
                p95_final_equity=initial_capital,
                p95_max_drawdown_pct=Decimal("0"),
            )

        rng = np.random.default_rng(seed)
        pnls = np.array([float(t.net_pnl) for t in trades], dtype=float)
        init_cap = float(initial_capital)

        final_equities = np.empty(n_simulations, dtype=float)
        max_drawdowns = np.empty(n_simulations, dtype=float)

        for s in range(n_simulations):
            sampled = rng.choice(pnls, size=len(pnls), replace=True)
            eq_path = init_cap + np.cumsum(sampled)
            eq_with_start = np.insert(eq_path, 0, init_cap)
            peaks = np.maximum.accumulate(eq_with_start)
            dds = np.where(peaks > 0, (peaks - eq_with_start) / peaks * 100.0, 0.0)
            final_equities[s] = eq_path[-1]
            max_drawdowns[s] = float(np.max(dds))

        return MonteCarloSummary(
            simulations=n_simulations,
            p05_final_equity=Decimal(str(round(float(np.percentile(final_equities, 5)), 2))),
            p50_final_equity=Decimal(str(round(float(np.percentile(final_equities, 50)), 2))),
            p95_final_equity=Decimal(str(round(float(np.percentile(final_equities, 95)), 2))),
            p95_max_drawdown_pct=Decimal(str(round(float(np.percentile(max_drawdowns, 95)), 2))),
        )


class BenchmarkSuite:
    """Computes Buy-and-Hold and Cash baselines for strategy comparison."""

    @staticmethod
    def buy_and_hold(
        df: pd.DataFrame,
        initial_capital: Decimal = Decimal("10000.0"),
        fee_rate: Decimal = Decimal("0.001"),
    ) -> dict[str, str]:
        if df.empty:
            return {"net_profit": "0.0000", "roi_pct": "0.0000", "max_drawdown_pct": "0.0000"}

        start_px = Decimal(str(float(df.iloc[0]["close"])))
        end_px = Decimal(str(float(df.iloc[-1]["close"])))
        qty = (initial_capital * (Decimal("1") - fee_rate)) / start_px
        final_val = qty * end_px * (Decimal("1") - fee_rate)
        net_profit = final_val - initial_capital
        roi_pct = (net_profit / initial_capital) * Decimal("100")

        closes = df["close"].astype(float).to_numpy()
        peaks = np.maximum.accumulate(closes)
        max_dd = float(np.max((peaks - closes) / peaks * 100.0))

        return {
            "net_profit": str(net_profit.quantize(Decimal("0.0001"))),
            "roi_pct": str(roi_pct.quantize(Decimal("0.0001"))),
            "max_drawdown_pct": f"{max_dd:.4f}",
        }

    @staticmethod
    def cash_baseline() -> dict[str, str]:
        return {"net_profit": "0.0000", "roi_pct": "0.0000", "max_drawdown_pct": "0.0000"}
