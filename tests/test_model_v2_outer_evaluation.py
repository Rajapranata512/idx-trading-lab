from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.model_v2.outer_evaluation import evaluate_locked_outer_block, freeze_locked_artifacts
from src.model_v2.train import MODEL_FEATURES


def _bundle(tmp_path: Path) -> Path:
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    frame = pd.DataFrame({column: np.linspace(0.1, 1.0, 20) for column in MODEL_FEATURES})
    y = np.array([0, 1] * 10)
    model = Pipeline([("scale", StandardScaler()), ("clf", LogisticRegression())]).fit(frame, y)
    joblib.dump(model, model_dir / "t1.joblib")
    (model_dir / "t1.meta.json").write_text(
        json.dumps(
            {
                "calibration": {"method": "sigmoid"},
                "thresholds_by_regime": {"default": 0.52},
                "experiment": {
                    "experiment_id": "a" * 64,
                    "training_frame_sha256": "b" * 64,
                    "features": MODEL_FEATURES,
                },
            }
        ),
        encoding="utf-8",
    )
    return model_dir


def _outer(rows: int = 120) -> pd.DataFrame:
    frame = pd.DataFrame({column: np.linspace(0.2, 1.2, rows) for column in MODEL_FEATURES})
    frame["date"] = pd.date_range("2026-12-01", periods=rows, freq="D")
    frame["ticker"] = [f"T{index:04d}" for index in range(rows)]
    frame["mode"] = "t1"
    frame["y"] = [0, 1] * (rows // 2)
    frame["net_return"] = np.where(frame["y"].eq(1), 0.2, -0.1)
    frame["universe_eligible"] = True
    frame["candidate_aligned"] = True
    return frame


def test_outer_evaluation_freezes_exact_artifact_and_is_deterministic(tmp_path: Path):
    model_dir = _bundle(tmp_path)
    lock = freeze_locked_artifacts(model_dir, ["t1"], "2026-11-27", tmp_path / "lock.json")

    first = evaluate_locked_outer_block(_outer(), lock, model_dir)
    second = evaluate_locked_outer_block(_outer(), lock, model_dir)

    assert first["status"] == "ok"
    assert first["promotion_eligible"] is False
    assert first["modes"]["t1"]["trades"] > 0
    assert first["report_id"] == second["report_id"]


def test_outer_evaluation_blocks_rows_that_overlap_cutoff(tmp_path: Path):
    model_dir = _bundle(tmp_path)
    lock = freeze_locked_artifacts(model_dir, ["t1"], "2026-11-27", tmp_path / "lock.json")
    outer = _outer()
    outer.loc[0, "date"] = "2026-11-27"

    report = evaluate_locked_outer_block(outer, lock, model_dir)

    assert report["status"] == "blocked"
    assert "outer_block_not_strictly_after_cutoff" in report["failures"]


def test_outer_evaluation_blocks_exact_artifact_mismatch(tmp_path: Path):
    model_dir = _bundle(tmp_path)
    lock = freeze_locked_artifacts(model_dir, ["t1"], "2026-11-27", tmp_path / "lock.json")
    (model_dir / "t1.joblib").write_bytes((model_dir / "t1.joblib").read_bytes() + b"changed")

    report = evaluate_locked_outer_block(_outer(), lock, model_dir)

    assert report["status"] == "blocked"
    assert "artifact_hash_mismatch:t1" in report["failures"]


def test_outer_evaluation_blocks_unproven_universe_and_alignment(tmp_path: Path):
    model_dir = _bundle(tmp_path)
    lock = freeze_locked_artifacts(model_dir, ["t1"], "2026-11-27", tmp_path / "lock.json")
    outer = _outer()
    outer.loc[0, "universe_eligible"] = False
    outer.loc[1, "candidate_aligned"] = False

    report = evaluate_locked_outer_block(outer, lock, model_dir)

    assert report["status"] == "blocked"
    assert "universe_membership_not_fully_eligible" in report["failures"]
    assert "candidate_alignment_not_proven" in report["failures"]
