from decimal import Decimal
from app.worker import evaluate_sl_tp_exit


def test_worker_sl_tp_exit_evaluation():
    sl = Decimal("49000.00")
    tp = Decimal("52000.00")

    assert evaluate_sl_tp_exit(Decimal("50000.00"), sl, tp) is None
    assert evaluate_sl_tp_exit(Decimal("49000.00"), sl, tp) == "stop_loss"
    assert evaluate_sl_tp_exit(Decimal("48500.00"), sl, tp) == "stop_loss"
    assert evaluate_sl_tp_exit(Decimal("52000.00"), sl, tp) == "take_profit"
    assert evaluate_sl_tp_exit(Decimal("52500.00"), sl, tp) == "take_profit"
