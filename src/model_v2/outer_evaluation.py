"""Leakage-safe locked-artifact outer evaluation for Model V2."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from src.model_v2.io import load_model_bundle
from src.model_v2.train import MODEL_FEATURES


SCHEMA_VERSION = 1
EVIDENCE_ROLE = "locked_artifact_outer_evaluation"
MIN_OUTER_ROWS = 120
REQUIRED_COLUMNS = {
    "date",
    "ticker",
    "mode",
    "y",
    "net_return",
    "universe_eligible",
    "candidate_aligned",
}


def _canonical(payload: Any) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _threshold(metadata: dict[str, Any]) -> float:
    thresholds = metadata.get("thresholds_by_regime", {})
    if not isinstance(thresholds, dict) or "default" not in thresholds:
        raise ValueError("locked artifact is missing a default threshold")
    value = float(thresholds["default"])
    if not np.isfinite(value) or not 0.0 < value < 1.0:
        raise ValueError("locked artifact has an invalid threshold")
    return value


def freeze_locked_artifacts(
    model_dir: str | Path,
    modes: list[str],
    outer_cutoff_date: str,
    output_path: str | Path,
) -> dict[str, Any]:
    """Freeze exact artifact provenance before any outer rows are inspected."""
    cutoff = pd.Timestamp(outer_cutoff_date)
    if pd.isna(cutoff):
        raise ValueError("outer cutoff date is invalid")

    locked_modes: dict[str, Any] = {}
    for raw_mode in modes:
        mode = str(raw_mode).strip().lower()
        artifact = Path(model_dir) / f"{mode}.joblib"
        metadata_path = Path(model_dir) / f"{mode}.meta.json"
        if not artifact.is_file() or not metadata_path.is_file():
            raise ValueError(f"missing exact artifact bundle for mode {mode}")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        experiment = metadata.get("experiment")
        if not isinstance(experiment, dict):
            raise ValueError(f"mode {mode} has no experiment identity")
        required_experiment = {"experiment_id", "training_frame_sha256", "features"}
        if not required_experiment.issubset(experiment):
            raise ValueError(f"mode {mode} has incomplete experiment identity")
        locked_modes[mode] = {
            "artifact_path": str(artifact),
            "artifact_sha256": sha256_file(artifact),
            "metadata_path": str(metadata_path),
            "metadata_sha256": sha256_file(metadata_path),
            "experiment_id": str(experiment["experiment_id"]),
            "training_frame_sha256": str(experiment["training_frame_sha256"]),
            "feature_contract": list(experiment["features"]),
            "calibration_method": str(metadata.get("calibration", {}).get("method", "")),
            "locked_threshold": _threshold(metadata),
        }

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "evidence_role": EVIDENCE_ROLE,
        "lock_status": "locked",
        "locked_at": datetime.now(timezone.utc).isoformat(),
        "outer_cutoff_date": cutoff.strftime("%Y-%m-%d"),
        "modes": locked_modes,
        "safety": {
            "execution_disabled": True,
            "promotion_eligible": False,
            "final_execution_eligible": False,
        },
    }
    identity_payload = {key: value for key, value in payload.items() if key != "locked_at"}
    payload["lock_id"] = hashlib.sha256(_canonical(identity_payload)).hexdigest()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")
    return payload


def _feature_frame(frame: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            column: pd.to_numeric(frame.get(column), errors="coerce")
            if column in frame.columns
            else pd.Series(np.nan, index=frame.index)
            for column in MODEL_FEATURES
        },
        index=frame.index,
    )


def _ece(y_true: pd.Series, probabilities: pd.Series, bins: int = 10) -> float | None:
    y = pd.to_numeric(y_true, errors="coerce").to_numpy(dtype=float)
    p = pd.to_numeric(probabilities, errors="coerce").to_numpy(dtype=float)
    if len(y) == 0 or not np.isfinite(y).all() or not np.isfinite(p).all():
        return None
    edges = np.linspace(0.0, 1.0, bins + 1)
    total = 0.0
    for index in range(bins):
        mask = (p >= edges[index]) & ((p < edges[index + 1]) if index < bins - 1 else (p <= edges[index + 1]))
        if mask.any():
            total += abs(float(p[mask].mean()) - float(y[mask].mean())) * (mask.sum() / len(y))
    return float(total)


def _trade_metrics(returns: pd.Series) -> dict[str, Any]:
    values = pd.to_numeric(returns, errors="coerce").dropna().astype(float)
    if values.empty:
        return {"trades": 0, "profit_factor": 0.0, "expectancy_r": 0.0, "max_drawdown_r": 0.0}
    gains = float(values[values > 0].sum())
    losses = float(-values[values < 0].sum())
    equity = values.cumsum()
    drawdown = float((equity.cummax() - equity).max())
    return {
        "trades": int(len(values)),
        "profit_factor": round(gains / losses, 6) if losses > 0 else (999.0 if gains > 0 else 0.0),
        "expectancy_r": round(float(values.mean()), 6),
        "max_drawdown_r": round(drawdown, 6),
    }


def _strict_bool(series: pd.Series) -> pd.Series:
    """Accept only actual booleans; string coercion could turn 'False' truthy."""
    return series.map(lambda value: value if isinstance(value, (bool, np.bool_)) else None)


def evaluate_locked_outer_block(
    outer: pd.DataFrame,
    lock: dict[str, Any],
    model_dir: str | Path,
    min_rows: int = MIN_OUTER_ROWS,
) -> dict[str, Any]:
    """Evaluate only rows strictly after the frozen cutoff and exact artifact lock."""
    failures: list[str] = []
    if lock.get("schema_version") != SCHEMA_VERSION or lock.get("evidence_role") != EVIDENCE_ROLE:
        failures.append("invalid_lock_schema")
    if lock.get("lock_status") != "locked":
        failures.append("artifacts_not_locked")
    if lock.get("safety", {}).get("execution_disabled") is not True:
        failures.append("execution_not_disabled")
    missing = sorted(REQUIRED_COLUMNS - set(outer.columns))
    if missing:
        failures.append(f"missing_columns:{','.join(missing)}")
        return _report(lock, failures, {})

    frame = outer.copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    if frame["date"].isna().any():
        failures.append("invalid_dates")
    if frame.duplicated(["date", "ticker", "mode"]).any():
        failures.append("duplicate_outer_rows")
    cutoff = pd.Timestamp(lock.get("outer_cutoff_date"))
    if frame.empty or frame["date"].min() <= cutoff:
        failures.append("outer_block_not_strictly_after_cutoff")
    if not frame["universe_eligible"].fillna(False).astype(bool).all():
        failures.append("universe_membership_not_fully_eligible")
    if not frame["candidate_aligned"].fillna(False).astype(bool).all():
        failures.append("candidate_alignment_not_proven")
    universe_flags = _strict_bool(frame["universe_eligible"])
    alignment_flags = _strict_bool(frame["candidate_aligned"])
    if universe_flags.isna().any() or not universe_flags.all():
        failures.append("universe_membership_not_fully_eligible")
    if alignment_flags.isna().any() or not alignment_flags.all():
        failures.append("candidate_alignment_not_proven")
    if pd.to_numeric(frame["y"], errors="coerce").isna().any() or pd.to_numeric(frame["net_return"], errors="coerce").isna().any():
        failures.append("missing_outcome_bars")
    if len(frame) < int(min_rows):
        failures.append("insufficient_outer_rows")

    mode_reports: dict[str, Any] = {}
    for mode, locked in sorted((lock.get("modes") or {}).items()):
        subset = frame[frame["mode"].astype(str).str.lower() == str(mode).lower()].copy()
        artifact = Path(model_dir) / f"{mode}.joblib"
        metadata_path = Path(model_dir) / f"{mode}.meta.json"
        if not artifact.is_file() or not metadata_path.is_file():
            failures.append(f"missing_runtime_artifact:{mode}")
            continue
        if sha256_file(artifact) != locked.get("artifact_sha256") or sha256_file(metadata_path) != locked.get("metadata_sha256"):
            failures.append(f"artifact_hash_mismatch:{mode}")
            continue
        model, metadata = load_model_bundle(model_dir, mode)
        experiment = metadata.get("experiment", {})
        if experiment.get("experiment_id") != locked.get("experiment_id") or experiment.get("training_frame_sha256") != locked.get("training_frame_sha256"):
            failures.append(f"experiment_identity_mismatch:{mode}")
            continue
        if model is None:
            failures.append(f"model_unloadable:{mode}")
            continue
        if subset.empty:
            mode_reports[mode] = {"status": "insufficient_data", "rows": 0}
            continue
        try:
            probabilities = pd.Series(model.predict_proba(_feature_frame(subset))[:, 1], index=subset.index, dtype=float)
        except Exception as exc:
            failures.append(f"inference_error:{mode}:{type(exc).__name__}")
            continue
        if not np.isfinite(probabilities).all():
            failures.append(f"non_finite_probabilities:{mode}")
            continue
        labels = pd.to_numeric(subset["y"], errors="coerce")
        returns = pd.to_numeric(subset["net_return"], errors="coerce")
        threshold = float(locked["locked_threshold"])
        selected = probabilities >= threshold
        metrics = _trade_metrics(returns[selected])
        auc = float(roc_auc_score(labels, probabilities)) if labels.nunique(dropna=True) == 2 else None
        mode_reports[mode] = {
            "status": "ok" if auc is not None else "insufficient_label_classes",
            "rows": int(len(subset)),
            "date_min": subset["date"].min().strftime("%Y-%m-%d"),
            "date_max": subset["date"].max().strftime("%Y-%m-%d"),
            "threshold": threshold,
            "probability_coverage": {"min": float(probabilities.min()), "max": float(probabilities.max()), "selected_rows": int(selected.sum())},
            "auc": round(auc, 6) if auc is not None else None,
            "ece": round(_ece(labels, probabilities) or 0.0, 6),
            **metrics,
            "abstention_reason": "below_locked_threshold" if not selected.any() else "",
        }
        if auc is None:
            failures.append(f"insufficient_label_classes:{mode}")

    return _report(lock, failures, mode_reports)


def _report(lock: dict[str, Any], failures: list[str], modes: dict[str, Any]) -> dict[str, Any]:
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "evidence_role": EVIDENCE_ROLE,
        "status": "blocked" if failures else "ok",
        "promotion_eligible": False,
        "promotion_block_reason": "Outer evidence never changes promotion state automatically.",
        "lock_id": lock.get("lock_id"),
        "failures": sorted(set(failures)),
        "modes": modes,
        "safety": {"execution_disabled": True, "final_execution_eligible": False},
    }
    report["report_id"] = hashlib.sha256(_canonical(report)).hexdigest()
    return report
