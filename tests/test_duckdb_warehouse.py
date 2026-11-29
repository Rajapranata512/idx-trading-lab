import json

import duckdb

from src.warehouse import build_duckdb_warehouse


def test_duckdb_warehouse_materializes_catalog_and_lineage(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data/prices.csv").write_text("ticker,date,close\nBBCA,2026-11-27,6000\n", encoding="utf-8")
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports/signal.json").write_text(json.dumps({"status": "blocked"}), encoding="utf-8")
    catalog = {"datasets": [{"id": "daily_prices", "path": "data/prices.csv", "kind": "source", "format": "csv"}, {"id": "daily_signal", "path": "reports/signal.json", "kind": "serving", "format": "json"}], "lineage": [["daily_prices", "daily_signal"]]}
    catalog_path = tmp_path / "catalog.json"
    catalog_path.write_text(json.dumps(catalog), encoding="utf-8")
    result = build_duckdb_warehouse(catalog_path, tmp_path / "warehouse.duckdb", tmp_path, strict=True)
    assert result["built_count"] == 2
    with duckdb.connect(str(tmp_path / "warehouse.duckdb"), read_only=True) as connection:
        assert connection.execute("SELECT COUNT(*) FROM daily_prices").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM warehouse_lineage").fetchone()[0] == 1
        assert connection.execute("SELECT status FROM warehouse_catalog WHERE dataset_id = 'daily_signal'").fetchone()[0] == "built"
