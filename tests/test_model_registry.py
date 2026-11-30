from __future__ import annotations

import pytest

from src.model_tracking.registry import build_registry_snapshot, transition_registry_entry


def test_registry_snapshot_registers_trained_models_as_shadow_candidates_only():
    snapshot = build_registry_snapshot(
        {
            "modes": {
                "t1": {
                    "status": "trained",
                    "model_type": "logreg",
                    "experiment": {"experiment_id": "exp-t1", "training_frame_sha256": "abc"},
                    "artifact_path": "models/model_v2/t1.joblib",
                }
            }
        }
    )

    entry = snapshot["models"]["t1"]
    assert snapshot["execution_disabled"] is True
    assert snapshot["automatic_promotion"] is False
    assert entry["stage"] == "candidate"
    assert entry["promotion_eligible"] is False


def test_registry_transition_requires_exact_outer_evidence_before_validation():
    entry = {"mode": "t1", "stage": "candidate", "artifact_sha256": "artifact-a"}

    with pytest.raises(ValueError, match="outer evaluation"):
        transition_registry_entry(entry, "validated", evidence={})

    validated = transition_registry_entry(
        entry,
        "validated",
        evidence={
            "outer_evaluation_passed": True,
            "artifact_identity_match": True,
            "artifact_sha256": "artifact-a",
        },
    )
    assert validated["stage"] == "validated"
    assert validated["execution_disabled"] is True


def test_registry_never_enters_production_without_manual_approval_and_stable_drift():
    entry = {"mode": "swing", "stage": "shadow", "artifact_sha256": "artifact-b"}

    with pytest.raises(ValueError, match="manual approval"):
        transition_registry_entry(
            entry,
            "production",
            evidence={"outer_evaluation_passed": True, "drift_status": "stable"},
        )

    production = transition_registry_entry(
        entry,
        "production",
        evidence={
            "manual_approval": True,
            "outer_evaluation_passed": True,
            "drift_status": "stable",
            "promotion_gate_passed": True,
        },
    )
    assert production["stage"] == "production"
    assert production["execution_disabled"] is True
    assert production["trading_authorized"] is False


def test_registry_rollback_requires_reason():
    with pytest.raises(ValueError, match="rollback reason"):
        transition_registry_entry({"mode": "t1", "stage": "shadow"}, "rollback", evidence={})


def test_registry_preserves_stage_only_for_the_same_model_identity():
    state = {
        "modes": {
            "t1": {
                "status": "trained",
                "experiment": {"experiment_id": "exp-1", "training_frame_sha256": "frame-1"},
            }
        }
    }
    existing = {
        "models": {
            "t1": {
                "stage": "validated",
                "experiment_id": "exp-1",
                "training_frame_sha256": "frame-1",
                "artifact_sha256": "",
            }
        }
    }

    preserved = build_registry_snapshot(state, existing_registry=existing)
    changed = build_registry_snapshot(
        {"modes": {"t1": {**state["modes"]["t1"], "experiment": {"experiment_id": "exp-2"}}}},
        existing_registry=existing,
    )

    assert preserved["models"]["t1"]["stage"] == "validated"
    assert changed["models"]["t1"]["stage"] == "candidate"

