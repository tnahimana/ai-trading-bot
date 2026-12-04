import json
import os
from datetime import datetime, timezone
import pandas as pd
import pymysql

from app.core.config import settings
from app.core.logging import configure_logging, logger
from app.ml.dataset import FEATURE_COLUMNS, FeatureDatasetBuilder
from app.ml.lifecycle import ChampionChallengerEvaluator, DriftDetector
from app.ml.trainer import ModelTrainer


def retrain_on_history(symbol: str = "BTC/USDT", timeframe: str = "1h") -> dict:
    """Retrain candidate ML models chronologically on full MySQL history and check drift."""
    configure_logging()
    conn = pymysql.connect(
        host=os.environ.get("DB_HOST", settings.db_host),
        port=int(os.environ.get("DB_PORT", settings.db_port)),
        user=os.environ.get("DB_USERNAME", settings.db_username),
        password=os.environ.get("DB_PASSWORD", settings.db_password),
        database=os.environ.get("DB_DATABASE", settings.db_database),
        autocommit=False,
    )
    cur = conn.cursor()
    cur.execute("SELECT id FROM trading_pairs WHERE symbol=%s LIMIT 1", (symbol,))
    pair_id = cur.fetchone()[0]

    cur.execute(
        "SELECT open, high, low, close, volume FROM market_candles WHERE trading_pair_id=%s AND timeframe=%s ORDER BY open_time ASC",
        (pair_id, timeframe),
    )
    rows = cur.fetchall()
    df_raw = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"]).astype(float)

    builder = FeatureDatasetBuilder(holding_period_bars=6, round_trip_cost_pct=0.0025, min_net_return=0.001)
    df_feat = builder.build(df_raw)
    split = builder.chronological_split(df_feat, train_ratio=0.6, val_ratio=0.2, purge_bars=6)

    drifted = DriftDetector().detect_feature_drift(split.X_train, split.X_test, psi_threshold=0.25)
    results = ModelTrainer().train_and_evaluate_all(split, calibrate=True)
    evaluator = ChampionChallengerEvaluator(min_oos_roc_auc=0.52, max_oos_brier_score=0.35)

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    best = max(results.values(), key=lambda r: r.oos_roc_auc)

    for algo, res in results.items():
        name = f"Nexus-{algo}-{timeframe}"
        decision = evaluator.evaluate_challenger(res)
        status = "champion" if algo == best.algorithm and decision.approved_for_shadow else "shadow"
        cur.execute(
            """INSERT INTO ai_models (name, algorithm, target_definition, status, created_at, updated_at)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE status=VALUES(status), updated_at=VALUES(updated_at)""",
            (name, algo, "6h forward net return > 10bps after 25bps costs", status, now_str, now_str),
        )
        cur.execute("SELECT id FROM ai_models WHERE name=%s", (name,))
        model_id = cur.fetchone()[0]
        cur.execute(
            """INSERT INTO model_training_runs (ai_model_id, status, oos_roc_auc, brier_score, metrics_payload, created_at, updated_at)
               VALUES (%s, 'completed', %s, %s, %s, %s, %s)""",
            (
                model_id, res.oos_roc_auc, res.oos_brier_score,
                json.dumps({"oos_accuracy": res.oos_accuracy, "oos_log_loss": res.oos_log_loss, "drifted_features": drifted}),
                now_str, now_str,
            ),
        )

    conn.commit()
    cur.close()
    conn.close()
    summary = {
        "rows": len(df_feat),
        "best_algorithm": best.algorithm,
        "best_oos_roc_auc": best.oos_roc_auc,
        "drifted_features": list(drifted.keys()),
    }
    logger.info("ml_retrain_completed", **summary)
    return summary


if __name__ == "__main__":
    print(retrain_on_history())
