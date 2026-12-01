import numpy as np
import pandas as pd

from app.ml.dataset import FeatureDatasetBuilder
from app.ml.lifecycle import ChampionChallengerEvaluator, DriftDetector
from app.ml.trainer import ModelEvalResult, ModelTrainer


def _make_ml_ohlcv(n: int = 700) -> pd.DataFrame:
    rng = np.random.default_rng(123)
    rows = []
    price = 100.0
    for i in range(n):
        cycle = 0.004 * np.sin(i / 8.0) + rng.normal(0.0002, 0.006)
        open_p = price
        close_p = max(10.0, price * (1.0 + cycle))
        high_p = max(open_p, close_p) * 1.005
        low_p = min(open_p, close_p) * 0.995
        rows.append(
            {
                "open": open_p,
                "high": high_p,
                "low": low_p,
                "close": close_p,
                "volume": float(1000 + rng.integers(0, 500)),
            }
        )
        price = close_p
    return pd.DataFrame(rows)


def test_chronological_split_enforces_purge_gap_and_fee_adjusted_target():
    df_raw = _make_ml_ohlcv(600)
    builder = FeatureDatasetBuilder(holding_period_bars=12, round_trip_cost_pct=0.0035, min_net_return=0.002)
    df_feat = builder.build(df_raw)

    assert "target_net_positive" in df_feat.columns
    split = builder.chronological_split(df_feat, train_ratio=0.6, val_ratio=0.2, purge_bars=12)

    assert len(split.X_train) > 100
    assert len(split.X_val) > 30
    assert len(split.X_test) > 30
    # Strict chronological ordering: no index overlap
    assert split.X_train.index.max() + 12 <= split.X_val.index.min()
    assert split.X_val.index.max() + 12 <= split.X_test.index.min()


def test_model_trainer_trains_calibrated_candidates_and_ensemble():
    df_raw = _make_ml_ohlcv(700)
    builder = FeatureDatasetBuilder(holding_period_bars=8)
    df_feat = builder.build(df_raw)
    split = builder.chronological_split(df_feat)

    trainer = ModelTrainer()
    results = trainer.train_and_evaluate_all(split, calibrate=True)

    assert "logistic_regression" in results
    assert "random_forest" in results
    assert "ensemble" in results

    for res in results.values():
        assert 0.0 <= res.oos_brier_score <= 1.0
        assert np.all((res.calibrated_probs >= 0.0) & (res.calibrated_probs <= 1.0))


def test_champion_challenger_and_drift_detection():
    evaluator = ChampionChallengerEvaluator(min_oos_roc_auc=0.55, max_oos_brier_score=0.25)
    weak = ModelEvalResult("lr", 0.50, 0.25, 0.69, 0.50, np.array([0.5]), None)
    decision = evaluator.evaluate_challenger(weak)
    assert decision.approved_for_shadow is False

    strong = ModelEvalResult("xgb", 0.62, 0.21, 0.60, 0.60, np.array([0.6]), None)
    assert evaluator.evaluate_challenger(strong).approved_for_shadow is True

    rng = np.random.default_rng(1)
    train_df = pd.DataFrame({"rsi_14": rng.normal(50, 10, 500)})
    shifted_df = pd.DataFrame({"rsi_14": rng.normal(75, 10, 200)})
    drifted = DriftDetector().detect_feature_drift(train_df, shifted_df, psi_threshold=0.25)
    assert "rsi_14" in drifted
