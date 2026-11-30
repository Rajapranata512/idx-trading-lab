"""Reproducible AI engineering governance artifacts."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from src.model_tracking.explainability import build_explainability_report
from src.model_tracking.registry import build_registry_snapshot
from src.monitoring.drift import assess_model_drift
from src.utils.io import atomic_write_json, atomic_write_text


INSUFFICIENT_DRIFT_DATA = {
    "schema_version": 1,
    "status": "insufficient_data",
    "reason": "resolved_labeled_reference_and_current_windows_not_available",
    "advisory_only": True,
    "execution_disabled": True,
}


def _load_json(path: str | Path, default: Any) -> Any:
    source = Path(path)
    if not source.is_file():
        return default
    try:
        return json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _load_frame(path: str | Path) -> pd.DataFrame:
    source = Path(path)
    required = ["prediction", "label"]
    if source.suffix.lower() == ".parquet":
        import pyarrow.parquet as parquet

        available = set(parquet.ParquetFile(source).schema.names)
        return pd.read_parquet(source, columns=[column for column in required if column in available])
    available = set(pd.read_csv(source, nrows=0).columns)
    return pd.read_csv(source, usecols=[column for column in required if column in available])


def _model_card(registry: dict[str, Any], explainability: dict[str, Any]) -> str:
    lines = [
        "# IDX Trading Lab Model V2 Card",
        "",
        "## Intended use",
        "",
        "Decision-support research for Indonesian equities. It does not guarantee returns and does not authorize broker orders.",
        "",
        "## Safety status",
        "",
        "- Runtime: `EXECUTION_DISABLED`",
        "- Automatic promotion: disabled",
        "- Trading authorization: false",
        "- T1 and Swing are governed independently.",
        "",
        "## Registered candidates",
        "",
        "| Mode | Stage | Model | Experiment | Explainability |",
        "|---|---|---|---|---|",
    ]
    for mode, entry in sorted((registry.get("models") or {}).items()):
        explanation = (explainability.get("modes") or {}).get(mode, {})
        lines.append(
            f"| {mode} | {entry.get('stage', 'candidate')} | {entry.get('model_type', 'unknown')} | "
            f"{entry.get('experiment_id', '')} | {explanation.get('status', 'not_run')} |"
        )
    lines.extend(
        [
            "",
            "## Evidence boundaries",
            "",
            "- Training, calibration, threshold selection, and outer evaluation must remain separate.",
            "- A registry entry is metadata only; it never bypasses the promotion gate.",
            "- Global feature importance is descriptive, not causal.",
            "- Promotion remains blocked until exact-artifact post-lock outer evidence exists.",
            "",
            "## Reproducibility",
            "",
            f"- Model-state schema modes: {', '.join(sorted((registry.get('models') or {}).keys())) or 'none'}",
            "- Registry schema: `advisory_model_lifecycle/v1`",
            "- Explainability schema: `v1`",
            "",
        ]
    )
    return "\n".join(lines)


def _drift_report(reference_path: str | Path, current_path: str | Path) -> dict[str, Any]:
    if not Path(reference_path).is_file() or not Path(current_path).is_file():
        return dict(INSUFFICIENT_DRIFT_DATA)
    return assess_model_drift(_load_frame(reference_path), _load_frame(current_path))


def build_ai_engineering_reports(
    *,
    model_state_path: str | Path = "reports/model_v2_state.json",
    model_dir: str | Path = "models/model_v2",
    reports_dir: str | Path = "reports",
    shadow_report_path: str | Path = "reports/model_v2_shadow_signals.json",
    drift_reference_path: str | Path = "data/processed/model_v2_drift_reference.parquet",
    drift_current_path: str | Path = "data/processed/model_v2_drift_current.parquet",
) -> dict[str, Any]:
    model_state = _load_json(model_state_path, {"modes": {}})
    modes = sorted((model_state.get("modes") or {}).keys())
    output = Path(reports_dir)
    output.mkdir(parents=True, exist_ok=True)
    registry = build_registry_snapshot(
        model_state,
        existing_registry=_load_json(output / "model_registry.json", {}),
    )
    explainability = build_explainability_report(
        model_dir,
        modes,
        shadow_report=_load_json(shadow_report_path, {}),
    )
    drift_path = output / "model_drift.json"
    atomic_write_json(drift_path, _drift_report(drift_reference_path, drift_current_path))
    registry_path = atomic_write_json(output / "model_registry.json", registry)
    explainability_path = atomic_write_json(output / "model_explainability.json", explainability)
    model_card_path = atomic_write_text(
        output / "MODEL_V2_MODEL_CARD.md",
        _model_card(registry, explainability),
    )
    return {
        "status": "ok",
        "registry_path": registry_path,
        "explainability_path": explainability_path,
        "model_drift_path": str(drift_path),
        "model_card_path": model_card_path,
        "execution_disabled": True,
    }
