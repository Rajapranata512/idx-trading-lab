from __future__ import annotations

import json
from pathlib import Path

from src.model_tracking.reporting import build_ai_engineering_reports


def test_ai_engineering_reports_create_registry_explainability_and_model_card(tmp_path: Path):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    model_state = reports_dir / "model_v2_state.json"
    model_state.write_text(
        json.dumps(
            {
                "modes": {
                    "t1": {
                        "status": "trained",
                        "model_type": "logreg",
                        "experiment": {"experiment_id": "exp-t1", "training_frame_sha256": "sha-t1"},
                        "calibration": {"holdout_auc": 0.51, "ece": 0.08},
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    result = build_ai_engineering_reports(
        model_state_path=model_state,
        model_dir=tmp_path / "missing-models",
        reports_dir=reports_dir,
    )

    assert result["status"] == "ok"
    assert Path(result["registry_path"]).exists()
    assert Path(result["explainability_path"]).exists()
    drift = json.loads(Path(result["model_drift_path"]).read_text(encoding="utf-8"))
    assert drift["status"] == "insufficient_data"
    assert drift["execution_disabled"] is True
    card = Path(result["model_card_path"]).read_text(encoding="utf-8")
    assert "# IDX Trading Lab Model V2 Card" in card
    assert "EXECUTION_DISABLED" in card
    assert "exp-t1" in card


def test_ai_engineering_reports_evaluate_model_drift_when_labeled_windows_exist(tmp_path: Path):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    state = reports_dir / "model_v2_state.json"
    state.write_text(json.dumps({"modes": {}}), encoding="utf-8")
    reference = tmp_path / "reference.csv"
    current = tmp_path / "current.csv"
    reference.write_text("prediction,label\n1,1\n0,0\n1,1\n0,0\n", encoding="utf-8")
    current.write_text("prediction,label\n1,0\n1,0\n1,1\n1,0\n", encoding="utf-8")

    result = build_ai_engineering_reports(
        model_state_path=state,
        model_dir=tmp_path / "models",
        reports_dir=reports_dir,
        drift_reference_path=reference,
        drift_current_path=current,
    )

    drift = json.loads(Path(result["model_drift_path"]).read_text(encoding="utf-8"))
    assert drift["status"] == "drift_detected"
    assert drift["advisory_only"] is True
