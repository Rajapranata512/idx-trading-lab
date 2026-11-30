from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.features.contract import DERIVED_FEATURE_COLUMNS
from src.monitoring import monitor_feature_drift
from src.orchestration import run_research_foundation
from src.lakehouse.public_snapshot import sanitize_public_snapshot


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _feature_columns(warehouse: Path) -> list[str]:
    with duckdb.connect(str(warehouse), read_only=True) as connection:
        available = {
            row[0]
            for row in connection.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'features'"
            ).fetchall()
        }
    return [column for column in DERIVED_FEATURE_COLUMNS if column in available]


def _catalog_feature_columns(root: Path) -> list[str]:
    catalog = _load_json(root / "config/data_catalog.json", {})
    feature_entry = next((item for item in catalog.get("datasets", []) if item.get("id") == "features"), None)
    if not feature_entry:
        return []
    source = root / str(feature_entry.get("path", ""))
    if not source.exists():
        return []
    frame = pd.read_csv(source, nrows=0) if source.suffix.lower() == ".csv" else pd.read_parquet(source).head(0)
    return [column for column in DERIVED_FEATURE_COLUMNS if column in frame.columns]


def _drift_report(warehouse: Path, columns: list[str]) -> dict[str, object]:
    if not columns:
        return {"status": "insufficient_data", "reason": "no_feature_columns", "advisory_only": True, "execution_disabled": True}
    with duckdb.connect(str(warehouse), read_only=True) as connection:
        dates = [row[0].strftime("%Y-%m-%d") for row in connection.execute("SELECT DISTINCT date FROM feature_store ORDER BY date").fetchall()]
    if len(dates) < 4:
        return {"status": "insufficient_data", "reason": "fewer_than_four_sessions", "advisory_only": True, "execution_disabled": True, "reference_rows": 0, "current_rows": 0}
    if len(dates) >= 60:
        reference_dates = dates[-60:-30]
        current_dates = dates[-30:]
    else:
        midpoint = max(2, len(dates) // 2)
        reference_dates = dates[:midpoint]
        current_dates = dates[midpoint:]
    return monitor_feature_drift(
        warehouse,
        reference_start=reference_dates[0],
        reference_end=reference_dates[-1],
        current_start=current_dates[0],
        current_end=current_dates[-1],
        feature_columns=columns,
    )


def _table_row_count(warehouse: Path, table: str) -> int:
    with duckdb.connect(str(warehouse), read_only=True) as connection:
        return int(connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])


def _ai_engineering_summary(root: Path) -> dict[str, object]:
    registry = _load_json(root / "reports/model_registry.json", {})
    explainability = _load_json(root / "reports/model_explainability.json", {})
    drift = _load_json(root / "reports/model_drift.json", {})
    return {
        "registry": {
            "status": "available" if registry else "not_run",
            "stages": {
                str(mode): str(entry.get("stage", "unknown"))
                for mode, entry in (registry.get("models") or {}).items()
            },
            "automatic_promotion": bool(registry.get("automatic_promotion", False)),
        },
        "explainability": {
            "status": str(explainability.get("status", "not_run")),
            "advisory_only": bool(explainability.get("advisory_only", True)),
        },
        "model_drift": {
            "status": str(drift.get("status", "not_run")),
            "advisory_only": bool(drift.get("advisory_only", True)),
        },
        "model_card": {
            "status": "available" if (root / "reports/MODEL_V2_MODEL_CARD.md").is_file() else "not_run",
            "path": "reports/MODEL_V2_MODEL_CARD.md",
        },
        "execution_disabled": True,
    }


def export_web_monitoring(
    root: str | Path = ".",
    output_path: str | Path = "web/public_monitoring.json",
    *,
    databricks_snapshot_path: str | Path | None = None,
) -> Path:
    root_path = Path(root)
    output = root_path / output_path if not Path(output_path).is_absolute() else Path(output_path)
    if databricks_snapshot_path is not None:
        source = Path(databricks_snapshot_path)
        if not source.is_absolute():
            source = root_path / source
        source_payload = json.loads(source.read_text(encoding="utf-8"))
        payload = sanitize_public_snapshot(source_payload)
        payload["source_backend"] = "databricks"
        payload["ai_engineering"] = _ai_engineering_summary(root_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")
        return output

    warehouse = root_path / "warehouse/idx_trading_lab.duckdb"
    requested_columns = _catalog_feature_columns(root_path)
    pipeline = run_research_foundation(
        root=root_path,
        catalog_path=root_path / "config/data_catalog.json",
        warehouse_path=warehouse,
        manifest_path=root_path / "reports/research_pipeline_manifest.json",
        feature_columns=requested_columns,
    )
    columns = _feature_columns(warehouse)
    drift = _drift_report(warehouse, columns)
    catalog = _load_json(root_path / "config/data_catalog.json", {})
    model_state = _load_json(root_path / "reports/model_v2_state.json", {})
    promotion = _load_json(root_path / "reports/model_v2_promotion_state.json", {})
    payload = {
        "generated_at": pipeline.get("manifest_path"),
        "pipeline": pipeline,
        "catalog": {
            "version": catalog.get("catalog_version", "unknown"),
            "dataset_count": len(catalog.get("datasets", [])),
            "lineage_count": len(catalog.get("lineage", [])),
            "datasets": catalog.get("datasets", []),
            "lineage": catalog.get("lineage", []),
        },
        "warehouse": {"status": "built", "path": "warehouse/idx_trading_lab.duckdb"},
        "feature_store": {
            "status": "built",
            "row_count": _table_row_count(warehouse, "feature_store"),
            "feature_count": len(columns),
            "contract_version": "eod-technical-v1",
        },
        "feature_drift": drift,
        "model_drift": _load_json(root_path / "reports/model_drift.json", {"status": "not_run", "advisory_only": True, "execution_disabled": True}),
        "mlflow": {
            "status": "available" if importlib.util.find_spec("mlflow") else "dependency_not_installed",
            "experiment_script": "scripts/track_model_v2_mlflow.py",
            "promotion_state": promotion.get("status", "shadow"),
            "model_state": model_state.get("updated", False),
        },
        "ai_engineering": _ai_engineering_summary(root_path),
        "safety": {
            "execution_disabled": True,
            "promotion_override": False,
            "broker_orders_submitted": False,
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export the public observability snapshot")
    parser.add_argument(
        "--databricks-snapshot",
        help="Use a validated Databricks manifest instead of rebuilding the local snapshot",
    )
    args = parser.parse_args()
    print(export_web_monitoring(databricks_snapshot_path=args.databricks_snapshot))
