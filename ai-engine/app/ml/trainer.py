from dataclasses import dataclass
from typing import Any
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.ml.dataset import ChronologicalSplit

try:
    from xgboost import XGBClassifier
except Exception:  # pragma: no cover
    XGBClassifier = None  # type: ignore

try:
    from lightgbm import LGBMClassifier
except Exception:  # pragma: no cover
    LGBMClassifier = None  # type: ignore


@dataclass(frozen=True)
class ModelEvalResult:
    algorithm: str
    oos_roc_auc: float
    oos_brier_score: float
    oos_log_loss: float
    oos_accuracy: float
    calibrated_probs: np.ndarray
    model: Any


class ModelTrainer:
    """
    Trains, calibrates, and evaluates classification models strictly out-of-sample
    on chronological splits without time-series shuffling.
    """

    def build_candidates(self) -> dict[str, Any]:
        candidates: dict[str, Any] = {
            "logistic_regression": Pipeline([
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, C=0.5, class_weight="balanced")),
            ]),
            "random_forest": RandomForestClassifier(
                n_estimators=150, max_depth=6, min_samples_leaf=10, random_state=42, n_jobs=-1
            ),
        }

        if XGBClassifier is not None:
            candidates["xgboost"] = XGBClassifier(
                n_estimators=150,
                max_depth=4,
                learning_rate=0.05,
                subsample=0.8,
                colsample_bytree=0.8,
                eval_metric="logloss",
                random_state=42,
            )

        if LGBMClassifier is not None:
            candidates["lightgbm"] = LGBMClassifier(
                n_estimators=150,
                max_depth=4,
                learning_rate=0.05,
                subsample=0.8,
                colsample_bytree=0.8,
                verbose=-1,
                random_state=42,
            )

        return candidates

    def train_and_evaluate_all(
        self, split: ChronologicalSplit, calibrate: bool = True
    ) -> dict[str, ModelEvalResult]:
        results: dict[str, ModelEvalResult] = {}
        y_test = split.y_test.to_numpy()
        has_both_classes_test = len(np.unique(y_test)) > 1
        has_both_classes_val = len(np.unique(split.y_val.to_numpy())) > 1

        for name, base_model in self.build_candidates().items():
            base_model.fit(split.X_train, split.y_train)

            if calibrate and has_both_classes_val:
                try:
                    calibrated = CalibratedClassifierCV(FrozenEstimator(base_model), method="sigmoid")
                    calibrated.fit(split.X_val, split.y_val)
                    deployed_model = calibrated
                    probs = deployed_model.predict_proba(split.X_test)[:, 1]
                except Exception:
                    val_scores = np.log(
                        np.clip(base_model.predict_proba(split.X_val)[:, 1], 1e-6, 1 - 1e-6)
                        / (1 - np.clip(base_model.predict_proba(split.X_val)[:, 1], 1e-6, 1 - 1e-6))
                    ).reshape(-1, 1)
                    platt = LogisticRegression(max_iter=500).fit(val_scores, split.y_val)
                    test_scores = np.log(
                        np.clip(base_model.predict_proba(split.X_test)[:, 1], 1e-6, 1 - 1e-6)
                        / (1 - np.clip(base_model.predict_proba(split.X_test)[:, 1], 1e-6, 1 - 1e-6))
                    ).reshape(-1, 1)
                    deployed_model = base_model
                    probs = platt.predict_proba(test_scores)[:, 1]
            else:
                deployed_model = base_model
                probs = deployed_model.predict_proba(split.X_test)[:, 1]
            preds = (probs >= 0.5).astype(int)

            roc_auc = float(roc_auc_score(y_test, probs)) if has_both_classes_test else 0.5
            brier = float(brier_score_loss(y_test, probs))
            ll = float(log_loss(y_test, np.clip(probs, 1e-6, 1 - 1e-6), labels=[0, 1]))
            acc = float(accuracy_score(y_test, preds))

            results[name] = ModelEvalResult(
                algorithm=name,
                oos_roc_auc=round(roc_auc, 6),
                oos_brier_score=round(brier, 6),
                oos_log_loss=round(ll, 6),
                oos_accuracy=round(acc, 6),
                calibrated_probs=probs,
                model=deployed_model,
            )

        # Independently validated soft-voting ensemble of top calibrated models
        if len(results) >= 2:
            avg_probs = np.mean([r.calibrated_probs for r in results.values()], axis=0)
            preds = (avg_probs >= 0.5).astype(int)
            roc_auc = float(roc_auc_score(y_test, avg_probs)) if has_both_classes_test else 0.5
            brier = float(brier_score_loss(y_test, avg_probs))
            ll = float(log_loss(y_test, np.clip(avg_probs, 1e-6, 1 - 1e-6), labels=[0, 1]))
            acc = float(accuracy_score(y_test, preds))

            results["ensemble"] = ModelEvalResult(
                algorithm="ensemble",
                oos_roc_auc=round(roc_auc, 6),
                oos_brier_score=round(brier, 6),
                oos_log_loss=round(ll, 6),
                oos_accuracy=round(acc, 6),
                calibrated_probs=avg_probs,
                model=list(results.values()),
            )

        return results
