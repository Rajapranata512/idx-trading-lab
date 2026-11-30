"""Fail-closed model lifecycle registry for advisory Model V2 artifacts."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from src.utils.hashing import sha256_if_file


SCHEMA_VERSION = 1
ALLOWED_TRANSITIONS = {
    "candidate": {"validated", "rollback"},
    "validated": {"shadow", "rollback"},
    "shadow": {"production", "rollback"},
    "production": {"rollback"},
    "rollback": {"candidate"},
}
IDENTITY_FIELDS = ("experiment_id", "training_frame_sha256", "artifact_sha256")


def _registry_entry(mode: object, state: dict[str, Any]) -> dict[str, Any]:
    experiment = state.get("experiment") if isinstance(state.get("experiment"), dict) else {}
    artifact_path = str(state.get("artifact_path", ""))
    metadata_path = str(state.get("metadata_path", ""))
    return {
        "mode": str(mode),
        "stage": "candidate",
        "status": str(state.get("status", "unknown")),
        "model_type": str(state.get("model_type", "unknown")),
        "experiment_id": str(experiment.get("experiment_id", "")),
        "training_frame_sha256": str(experiment.get("training_frame_sha256", "")),
        "artifact_path": artifact_path,
        "artifact_sha256": sha256_if_file(artifact_path),
        "metadata_path": metadata_path,
        "metadata_sha256": sha256_if_file(metadata_path),
        "promotion_eligible": False,
        "trading_authorized": False,
        "execution_disabled": True,
    }


def _preserve_lifecycle(entry: dict[str, Any], previous: dict[str, Any]) -> None:
    if not previous or any(str(previous.get(key, "")) != str(entry[key]) for key in IDENTITY_FIELDS):
        return
    stage = str(previous.get("stage", "candidate"))
    if stage not in ALLOWED_TRANSITIONS:
        return
    entry["stage"] = stage
    if "transition_evidence" in previous:
        entry["transition_evidence"] = deepcopy(previous["transition_evidence"])


def build_registry_snapshot(
    model_state: dict[str, Any],
    *,
    existing_registry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Catalog discovered artifacts without promoting them."""
    models: dict[str, dict[str, Any]] = {}
    existing_models = (existing_registry or {}).get("models") or {}
    for mode, state in sorted((model_state.get("modes") or {}).items()):
        key = str(mode)
        entry = _registry_entry(mode, state)
        _preserve_lifecycle(entry, existing_models.get(key, {}))
        models[key] = entry
    return {
        "schema_version": SCHEMA_VERSION,
        "registry_type": "advisory_model_lifecycle",
        "automatic_promotion": False,
        "execution_disabled": True,
        "models": models,
    }


def transition_registry_entry(
    entry: dict[str, Any],
    target_stage: str,
    *,
    evidence: dict[str, Any],
) -> dict[str, Any]:
    """Apply an explicit lifecycle transition while retaining trading vetoes."""
    current = str(entry.get("stage", "candidate")).lower()
    target = str(target_stage).lower()
    if current not in ALLOWED_TRANSITIONS or target not in ALLOWED_TRANSITIONS:
        raise ValueError("unknown registry stage")
    if target not in ALLOWED_TRANSITIONS[current]:
        raise ValueError(f"invalid registry transition: {current} -> {target}")
    if target == "validated":
        if evidence.get("outer_evaluation_passed") is not True:
            raise ValueError("validated stage requires a passing locked-artifact outer evaluation")
        if evidence.get("artifact_identity_match") is not True:
            raise ValueError("validated stage requires exact artifact identity")
        expected_hash = str(entry.get("artifact_sha256", ""))
        evidence_hash = str(evidence.get("artifact_sha256", ""))
        if expected_hash and evidence_hash != expected_hash:
            raise ValueError("outer evaluation artifact hash does not match registry")
    if target == "shadow" and evidence.get("shadow_tracking_ready") is not True:
        raise ValueError("shadow stage requires experiment tracking readiness")
    if target == "production":
        if evidence.get("manual_approval") is not True:
            raise ValueError("production stage requires manual approval")
        if evidence.get("outer_evaluation_passed") is not True:
            raise ValueError("production stage requires passing outer evaluation")
        if evidence.get("promotion_gate_passed") is not True:
            raise ValueError("production stage requires the promotion gate")
        if evidence.get("drift_status") != "stable":
            raise ValueError("production stage requires stable drift evidence")
    if target == "rollback" and not str(evidence.get("rollback_reason", "")).strip():
        raise ValueError("rollback stage requires a rollback reason")
    if current == "rollback" and target == "candidate" and evidence.get("new_artifact") is not True:
        raise ValueError("rollback recovery requires a new artifact")

    updated = deepcopy(entry)
    updated.update(
        {
            "stage": target,
            "transition_evidence": deepcopy(evidence),
            "promotion_eligible": False,
            "trading_authorized": False,
            "execution_disabled": True,
        }
    )
    return updated
