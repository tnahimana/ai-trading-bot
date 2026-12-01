import csv
import io
from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN
import pandas as pd

from app.backtesting.metrics import (
    PerformanceMetrics,
    SimulatedTrade,
    calculate_performance_metrics,
)
from app.indicators.technical import compute_all_indicators
from app.regimes.classifier import RegimeClassifier
from app.strategies.base import BaseStrategy, SignalType


@dataclass(frozen=True)
class BacktestConfig:
    initial_capital: Decimal = Decimal("10000.0")
    fee_rate: Decimal = Decimal("0.001")           # 10 bps Binance spot taker
    half_spread_bps: Decimal = Decimal("2.5")      # 2.5 bps half-spread
    slippage_bps: Decimal = Decimal("5.0")         # 5.0 bps slippage
    execution_delay_candles: int = 1               # Signal on bar t -> fill on bar t+1 open
    risk_per_trade_pct: Decimal = Decimal("0.005") # 0.5% risk per trade
    max_asset_allocation_pct: Decimal = Decimal("0.20")
    step_size: Decimal = Decimal("0.00001")
    min_notional: Decimal = Decimal("10.0")
    min_trades_for_validation: int = 30


@dataclass(frozen=True)
class BacktestResult:
    symbol: str
    strategy_code: str
    metrics: PerformanceMetrics
    trades: list[SimulatedTrade]
    equity_curve: list[Decimal]

    def to_csv(self) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "entry_index", "exit_index", "entry_price", "exit_price",
            "quantity", "gross_pnl", "total_fees", "net_pnl", "return_pct", "exit_reason",
        ])
        for t in self.trades:
            writer.writerow([
                t.entry_index, t.exit_index, str(t.entry_price), str(t.exit_price),
                str(t.quantity), str(t.gross_pnl), str(t.total_fees), str(t.net_pnl),
                str(t.return_pct), t.exit_reason,
            ])
        return buf.getvalue()


class RealisticBacktester:
    """
    Chronological bar-by-bar backtester with realistic execution assumptions:
    - Execution delay (fills at next candle open, never signal close)
    - Bid-ask spread + slippage + maker/taker fees
    - Stop-loss gap modeling (fills at min(open, stop_loss) minus slippage)
    - Conservative intra-bar ordering (stop-loss checked before take-profit)
    """

    def __init__(
        self,
        config: BacktestConfig | None = None,
        regime_classifier: RegimeClassifier | None = None,
    ) -> None:
        self.config = config or BacktestConfig()
        self.regime_classifier = regime_classifier or RegimeClassifier()

    def _cost_multiplier(self, side: str) -> Decimal:
        bps = (self.config.half_spread_bps + self.config.slippage_bps) / Decimal("10000")
        return (Decimal("1") + bps) if side == "BUY" else (Decimal("1") - bps)

    @staticmethod
    def _quantize_qty(qty: Decimal, step: Decimal) -> Decimal:
        if step <= Decimal("0"):
            return qty
        return (qty / step).to_integral_value(rounding=ROUND_DOWN) * step

    def run(
        self,
        symbol: str,
        df_raw: pd.DataFrame,
        strategy: BaseStrategy,
        warmup_bars: int = 60,
    ) -> BacktestResult:
        df = compute_all_indicators(df_raw)
        n = len(df)
        cash = self.config.initial_capital
        equity_curve: list[Decimal] = [cash]
        trades: list[SimulatedTrade] = []

        open_pos: dict | None = None
        pending_signal = None
        pending_exec_bar: int | None = None

        for i in range(warmup_bars, n):
            row = df.iloc[i]
            bar_open = Decimal(str(round(float(row["open"]), 8)))
            bar_high = Decimal(str(round(float(row["high"]), 8)))
            bar_low = Decimal(str(round(float(row["low"]), 8)))
            bar_close = Decimal(str(round(float(row["close"]), 8)))

            # 1. Execute pending entry at bar_open if scheduled for this bar
            if open_pos is None and pending_signal is not None and pending_exec_bar == i:
                fill_price = (bar_open * self._cost_multiplier("BUY")).quantize(Decimal("0.00000001"))
                sl = pending_signal.stop_loss_price
                tp = pending_signal.take_profit_price
                risk_per_unit = fill_price - sl

                if risk_per_unit > Decimal("0"):
                    risk_amount = cash * self.config.risk_per_trade_pct
                    raw_qty = risk_amount / risk_per_unit
                    max_alloc_qty = (cash * self.config.max_asset_allocation_pct) / fill_price
                    qty = self._quantize_qty(min(raw_qty, max_alloc_qty), self.config.step_size)

                    notional = qty * fill_price
                    entry_fee = notional * self.config.fee_rate
                    if notional >= self.config.min_notional and (notional + entry_fee) <= cash:
                        cash -= (notional + entry_fee)
                        open_pos = {
                            "entry_index": i,
                            "entry_price": fill_price,
                            "qty": qty,
                            "sl": sl,
                            "tp": tp,
                            "entry_fee": entry_fee,
                        }
                pending_signal = None
                pending_exec_bar = None

            # 2. Check open position exits (Stop-Loss checked BEFORE Take-Profit)
            if open_pos is not None:
                exit_price: Decimal | None = None
                exit_reason: str | None = None

                if bar_low <= open_pos["sl"]:
                    # Gap-down protection: if bar opened below SL, fill at bar_open
                    trigger_px = min(bar_open, open_pos["sl"])
                    exit_price = (trigger_px * self._cost_multiplier("SELL")).quantize(Decimal("0.00000001"))
                    exit_reason = "stop_loss"
                elif bar_high >= open_pos["tp"]:
                    exit_price = (open_pos["tp"] * self._cost_multiplier("SELL")).quantize(Decimal("0.00000001"))
                    exit_reason = "take_profit"

                if exit_price is not None and exit_reason is not None:
                    proceeds = open_pos["qty"] * exit_price
                    exit_fee = proceeds * self.config.fee_rate
                    cash += (proceeds - exit_fee)

                    total_fees = open_pos["entry_fee"] + exit_fee
                    gross_pnl = (exit_price - open_pos["entry_price"]) * open_pos["qty"]
                    net_pnl = gross_pnl - total_fees
                    cost_basis = open_pos["entry_price"] * open_pos["qty"]
                    ret_pct = (net_pnl / cost_basis * Decimal("100")) if cost_basis > 0 else Decimal("0")

                    trades.append(
                        SimulatedTrade(
                            entry_index=open_pos["entry_index"],
                            exit_index=i,
                            entry_price=open_pos["entry_price"],
                            exit_price=exit_price,
                            quantity=open_pos["qty"],
                            gross_pnl=gross_pnl.quantize(Decimal("0.0001")),
                            total_fees=total_fees.quantize(Decimal("0.0001")),
                            net_pnl=net_pnl.quantize(Decimal("0.0001")),
                            return_pct=ret_pct.quantize(Decimal("0.0001")),
                            exit_reason=exit_reason,
                        )
                    )
                    open_pos = None

            # 3. Generate signal on bar close (strictly causal slice df.iloc[:i+1])
            if open_pos is None and pending_signal is None and i + self.config.execution_delay_candles < n:
                window_df = df.iloc[: i + 1]
                regime_assessment = self.regime_classifier.classify(window_df)
                decision = strategy.evaluate(symbol, window_df, regime_assessment.regime)
                if decision.signal == SignalType.BUY:
                    pending_signal = decision
                    pending_exec_bar = i + self.config.execution_delay_candles

            # 4. Mark-to-market equity
            mtm = cash + (open_pos["qty"] * bar_close if open_pos is not None else Decimal("0"))
            equity_curve.append(mtm)

        metrics = calculate_performance_metrics(
            equity_curve=equity_curve,
            trades=trades,
            initial_capital=self.config.initial_capital,
            total_bars=max(n - warmup_bars, 1),
            min_trades_for_validation=self.config.min_trades_for_validation,
        )

        return BacktestResult(
            symbol=symbol,
            strategy_code=strategy.code,
            metrics=metrics,
            trades=trades,
            equity_curve=equity_curve,
        )
