from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.model_tracking.explainability import build_explainability_report


def _model_bundle(tmp_path: Path) -> tuple[Path, list[str]]:
    features = ["ret_1d", "rsi_14", "atr_pct"]
    frame = pd.DataFrame(
        {
            "ret_1d": [-0.2, -0.1, 0.1, 0.2, -0.15, 0.15],
            "rsi_14": [20, 30, 70, 80, 25, 75],
            "atr_pct": [0.03, 0.02, 0.01, 0.02, 0.04, 0.01],
        }
    )
    labels = [0, 0, 1, 1, 0, 1]
    model = Pipeline([("scale", StandardScaler()), ("classifier", LogisticRegression())]).fit(frame, labels)
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    joblib.dump(model, model_dir / "t1.joblib")
    (model_dir / "t1.meta.json").write_text(
        json.dumps({"features": features, "model_type": "logreg"}), encoding="utf-8"
    )
    return model_dir, features


def test_explainability_report_ranks_features_and_summarizes_abstention(tmp_path: Path):
    model_dir, features = _model_bundle(tmp_path)
    shadow = {
        "signals": [
            {"mode": "t1", "shadow_recommended": False, "shadow_block_reason": "below_locked_threshold"},
            {"mode": "t1", "shadow_recommended": False, "shadow_block_reason": "below_locked_threshold"},
            {"mode": "t1", "shadow_recommended": False, "shadow_block_reason": "risk_gate"},
        ]
    }

    report = build_explainability_report(model_dir, ["t1"], shadow_report=shadow)

    assert report["status"] == "ok"
    assert report["advisory_only"] is True
    assert report["execution_disabled"] is True
    assert {item["feature"] for item in report["modes"]["t1"]["global_importance"]} == set(features)
    assert report["modes"]["t1"]["abstention_reasons"]["below_locked_threshold"] == 2


def test_explainability_report_fails_closed_for_missing_artifact(tmp_path: Path):
    report = build_explainability_report(tmp_path, ["swing"])

    assert report["status"] == "partial"
    assert report["modes"]["swing"]["status"] == "artifact_unavailable"

