from datetime import datetime, timedelta, timezone
from decimal import Decimal
import pandas as pd

from app.regimes.classifier import MarketRegime
from app.strategies.base import SignalType
from app.strategies.baseline import MeanReversionStrategy
from app.worker import compute_trailing_stop, evaluate_sl_tp_exit, select_best_backtested_strategy


def test_worker_sl_tp_exit_evaluation():
    sl = Decimal("49000.00")
    tp = Decimal("52000.00")

    assert evaluate_sl_tp_exit(Decimal("50000.00"), sl, tp) is None
    assert evaluate_sl_tp_exit(Decimal("49000.00"), sl, tp) == "stop_loss"
    assert evaluate_sl_tp_exit(Decimal("48500.00"), sl, tp) == "stop_loss"
    assert evaluate_sl_tp_exit(Decimal("52000.00"), sl, tp) == "take_profit"
    assert evaluate_sl_tp_exit(Decimal("52500.00"), sl, tp) == "take_profit"

    now = datetime.now(timezone.utc)
    assert evaluate_sl_tp_exit(Decimal("50500.00"), sl, tp, expires_at=now + timedelta(minutes=10), now_utc=now) is None
    assert evaluate_sl_tp_exit(Decimal("50500.00"), sl, tp, expires_at=now - timedelta(seconds=1), now_utc=now) == "time_expired"

    # Short-term trade closes on net profit (>= +0.30% to clear fees/slippage), not at +0.10%
    entry = Decimal("50000.00")
    fut = now + timedelta(minutes=10)
    assert evaluate_sl_tp_exit(Decimal("50050.00"), sl, tp, expires_at=fut, now_utc=now, entry_price=entry, close_on_any_net_profit=True) is None
    assert evaluate_sl_tp_exit(Decimal("50160.00"), sl, tp, expires_at=fut, now_utc=now, entry_price=entry, close_on_any_net_profit=True) == "profit_lock"


def test_trailing_stop_ratchets_up_only_when_in_profit():
    entry = Decimal("50000.00")
    initial_sl = Decimal("49000.00")
    atr = Decimal("500.00")

    # Below 1.5 * ATR profit -> SL unchanged
    assert compute_trailing_stop(entry, Decimal("50500.00"), initial_sl, atr) == initial_sl

    # Above 1.5 * ATR profit (+1000) -> ratchets to max(49000, 50250, 50250) = 50250
    new_sl = compute_trailing_stop(entry, Decimal("51000.00"), initial_sl, atr)
    assert new_sl == Decimal("50250.00000000")

    # Price pulls back slightly -> SL never moves downward
    assert compute_trailing_stop(entry, Decimal("50800.00"), new_sl, atr) == new_sl


def test_mean_reversion_respects_ema200_macro_filter():
    df = pd.DataFrame([
        {"close": 45000.0, "bb_pct_b": 0.05, "rsi_14": 25.0, "atr_14": 500.0, "bb_upper": 47000.0, "ema_200": 50000.0}
    ])
    decision = MeanReversionStrategy().evaluate("BTC/USDT", df, MarketRegime.SIDEWAYS)
    assert decision.signal == SignalType.HOLD
    assert "ema200" in decision.explanation.lower()


def test_multi_strategy_backtest_gate_rejects_losing_downtrend():
    rows = [
        {"open": 200.0 - i * 0.5, "high": 201.0 - i * 0.5, "low": 199.0 - i * 0.5, "close": 200.0 - i * 0.5, "volume": 100.0}
        for i in range(120)
    ]
    best, results = select_best_backtested_strategy("BTC/USDT", pd.DataFrame(rows))
    assert len(results) == 4
    assert best is None
