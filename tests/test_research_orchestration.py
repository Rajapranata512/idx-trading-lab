from __future__ import annotations

import json
import subprocess
import sys

from src.orchestration.pipeline import run_research_foundation


def test_research_foundation_runs_ordered_stages_and_writes_manifest(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data/features.csv").write_text(
        "date,ticker,ret_1d\n2026-01-02,BBCA,0.01\n",
        encoding="utf-8",
    )
    (tmp_path / "config").mkdir()
    (tmp_path / "config/catalog.json").write_text(
        json.dumps(
            {
                "datasets": [
                    {"id": "features", "path": "data/features.csv", "kind": "derived", "format": "csv"}
                ],
                "lineage": [],
            }
        ),
        encoding="utf-8",
    )

    result = run_research_foundation(
        root=tmp_path,
        catalog_path=tmp_path / "config/catalog.json",
        warehouse_path=tmp_path / "warehouse.duckdb",
        manifest_path=tmp_path / "reports/manifest.json",
        feature_columns=["ret_1d"],
    )

    assert result["runtime_mode"] == "EXECUTION_DISABLED"
    assert result["stages"] == ["warehouse", "feature_store"]
    assert result["status"] == "success"
    manifest = json.loads((tmp_path / "reports/manifest.json").read_text(encoding="utf-8"))
    assert manifest["safety"]["execution_disabled"] is True
    assert manifest["stages"][1]["row_count"] == 1


def test_research_pipeline_cli_emits_success_manifest(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data/features.csv").write_text(
        "date,ticker,ret_1d\n2026-01-02,BBCA,0.01\n",
        encoding="utf-8",
    )
    (tmp_path / "config").mkdir()
    (tmp_path / "config/catalog.json").write_text(
        json.dumps({"datasets": [{"id": "features", "path": "data/features.csv", "format": "csv"}]}),
        encoding="utf-8",
    )
    completed = subprocess.run(
        [
            sys.executable,
            "scripts/run_research_pipeline.py",
            "--root",
            str(tmp_path),
            "--catalog",
            "config/catalog.json",
            "--features",
            "ret_1d",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert '"status": "success"' in completed.stdout
