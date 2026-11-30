"""Bounded explainability reports for Model V2 artifacts and abstentions."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
from typing import Any, Iterable

import joblib
import numpy as np


def _estimator(model: Any) -> Any:
    steps = getattr(model, "named_steps", None)
    if steps:
        return list(steps.values())[-1]
    return model


def _global_importance(model: Any, features: list[str]) -> tuple[str, list[dict[str, Any]]]:
    estimator = _estimator(model)
    method = "unsupported"
    values: np.ndarray | None = None
    signed: np.ndarray | None = None
    if hasattr(estimator, "coef_"):
        raw = np.asarray(estimator.coef_, dtype=float)
        signed = raw[0] if raw.ndim > 1 else raw
        values = np.abs(signed)
        method = "linear_coefficient"
    elif hasattr(estimator, "feature_importances_"):
        values = np.asarray(estimator.feature_importances_, dtype=float)
        signed = values
        method = "tree_feature_importance"
    if values is None or len(values) != len(features) or not np.isfinite(values).all():
        return method, []
    denominator = float(values.sum())
    normalized = values / denominator if denominator > 0 else values
    rows = [
        {
            "feature": feature,
            "importance": round(float(normalized[index]), 8),
            "signed_weight": round(float(signed[index]), 8) if signed is not None else None,
        }
        for index, feature in enumerate(features)
    ]
    return method, sorted(rows, key=lambda item: item["importance"], reverse=True)


def _abstention_counts(shadow_report: dict[str, Any], mode: str) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for signal in shadow_report.get("signals", []) or []:
        if str(signal.get("mode", "")).lower() != mode.lower():
            continue
        if bool(signal.get("shadow_recommended", False)):
            continue
        reason = str(signal.get("shadow_block_reason") or signal.get("abstention_reason") or "unspecified")
        counter[reason] += 1
    return dict(sorted(counter.items()))


def build_explainability_report(
    model_dir: str | Path,
    modes: Iterable[str],
    *,
    shadow_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Explain global model influence and observed abstention reasons."""
    mode_reports: dict[str, dict[str, Any]] = {}
    for raw_mode in modes:
        mode = str(raw_mode).lower()
        abstention_reasons = _abstention_counts(shadow_report or {}, mode)
        artifact = Path(model_dir) / f"{mode}.joblib"
        metadata_path = Path(model_dir) / f"{mode}.meta.json"
        if not artifact.is_file() or not metadata_path.is_file():
            mode_reports[mode] = {
                "status": "artifact_unavailable",
                "global_importance": [],
                "abstention_reasons": abstention_reasons,
            }
            continue
        try:
            model = joblib.load(artifact)
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            features = [str(value) for value in (metadata.get("features") or [])]
            method, importance = _global_importance(model, features)
            mode_reports[mode] = {
                "status": "ok" if importance else "unsupported_model",
                "model_type": str(metadata.get("model_type", type(_estimator(model)).__name__)),
                "explanation_method": method,
                "global_importance": importance,
                "abstention_reasons": abstention_reasons,
            }
        except Exception as exc:
            mode_reports[mode] = {
                "status": "explanation_error",
                "error_type": type(exc).__name__,
                "global_importance": [],
                "abstention_reasons": abstention_reasons,
            }
    status = "ok" if mode_reports and all(value["status"] == "ok" for value in mode_reports.values()) else "partial"
    return {
        "schema_version": 1,
        "status": status,
        "advisory_only": True,
        "execution_disabled": True,
        "limitations": [
            "Global importance is not causal evidence.",
            "Linear coefficients and tree importance are not calibrated probabilities.",
        ],
        "modes": mode_reports,
    }
