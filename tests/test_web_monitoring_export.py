from __future__ import annotations

import json

from scripts.export_web_monitoring import export_web_monitoring


def test_export_web_monitoring_publishes_catalog_pipeline_and_safety(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / "reports").mkdir()
    (tmp_path / "config/data_catalog.json").write_text(
        json.dumps(
            {
                "datasets": [
                    {"id": "features", "path": "data/features.csv", "format": "csv", "kind": "derived"}
                ],
                "lineage": [["features", "daily_signal"]],
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "data/features.csv").write_text(
        "date,ticker,ret_1d\n2026-01-01,BBCA,0.01\n2026-01-02,BBCA,0.02\n2026-01-03,BBCA,0.03\n2026-01-04,BBCA,0.04\n",
        encoding="utf-8",
    )
    (tmp_path / "reports/model_registry.json").write_text(
        json.dumps({"models": {"t1": {"stage": "candidate"}}, "execution_disabled": True}),
        encoding="utf-8",
    )
    (tmp_path / "reports/model_explainability.json").write_text(
        json.dumps({"status": "partial", "advisory_only": True}), encoding="utf-8"
    )

    output = export_web_monitoring(tmp_path)
    payload = json.loads(output.read_text(encoding="utf-8"))

    assert payload["safety"]["execution_disabled"] is True
    assert payload["catalog"]["dataset_count"] == 1
    assert payload["pipeline"]["status"] == "success"
    assert payload["feature_store"]["row_count"] == 4
    assert payload["ai_engineering"]["registry"]["stages"] == {"t1": "candidate"}
    assert payload["ai_engineering"]["explainability"]["status"] == "partial"
