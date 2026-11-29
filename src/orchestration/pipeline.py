from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from src.features.store import build_feature_store
from src.warehouse import build_duckdb_warehouse


def run_research_foundation(
    root: str | Path = ".",
    catalog_path: str | Path = "config/data_catalog.json",
    warehouse_path: str | Path = "warehouse/idx_trading_lab.duckdb",
    manifest_path: str | Path = "reports/research_pipeline_manifest.json",
    feature_columns: Iterable[str] | None = None,
) -> dict[str, object]:
    """Run the ordered, research-only warehouse and feature-store stages."""
    root_path = Path(root)
    catalog_file = Path(catalog_path)
    if not catalog_file.is_absolute():
        catalog_file = root_path / catalog_file
    warehouse_file = Path(warehouse_path)
    if not warehouse_file.is_absolute():
        warehouse_file = root_path / warehouse_file
    manifest_file = Path(manifest_path)
    if not manifest_file.is_absolute():
        manifest_file = root_path / manifest_file
    started_at = datetime.now(timezone.utc).isoformat()

    warehouse_result = build_duckdb_warehouse(
        catalog_path=catalog_file,
        warehouse_path=warehouse_file,
        root=root_path,
        strict=True,
    )
    feature_result = build_feature_store(
        warehouse_path=warehouse_file,
        feature_columns=feature_columns,
    )
    manifest = {
        "pipeline": "research_foundation",
        "status": "success",
        "runtime_mode": "EXECUTION_DISABLED",
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "stages": [
            {"name": "warehouse", **warehouse_result},
            {"name": "feature_store", **feature_result},
        ],
        "safety": {
            "execution_disabled": True,
            "broker_orders_submitted": False,
            "risk_gates_modified": False,
        },
    }
    manifest_file.parent.mkdir(parents=True, exist_ok=True)
    manifest_file.write_text(json.dumps(manifest, indent=2, ensure_ascii=True), encoding="utf-8")
    return {
        "status": "success",
        "runtime_mode": "EXECUTION_DISABLED",
        "stages": ["warehouse", "feature_store"],
        "manifest_path": str(manifest_file),
    }
