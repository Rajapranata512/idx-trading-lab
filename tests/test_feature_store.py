from __future__ import annotations

import subprocess
import sys

import duckdb
import pytest

from src.features.store import build_feature_store, get_feature_vector


def test_feature_store_materializes_contract_and_supports_point_in_time_lookup(tmp_path):
    warehouse = tmp_path / "warehouse.duckdb"
    with duckdb.connect(str(warehouse)) as connection:
        connection.execute(
            "CREATE TABLE features AS SELECT * FROM (VALUES "
            "('2026-01-02'::DATE, 'BBCA', 0.01, 10.0), "
            "('2026-01-03'::DATE, 'BBCA', 0.02, 11.0), "
            "('2026-01-02'::DATE, 'BBRI', 0.03, 12.0)"
            ") AS t(date, ticker, ret_1d, ma_20)"
        )

    result = build_feature_store(warehouse, feature_columns=["ret_1d", "ma_20"])

    assert result["row_count"] == 3
    assert result["feature_count"] == 2
    assert get_feature_vector(warehouse, "BBCA", "2026-01-02")["ret_1d"] == 0.01
    assert get_feature_vector(warehouse, "BBCA", "2026-01-03")["ret_1d"] == 0.02


def test_feature_store_rejects_duplicate_entity_dates(tmp_path):
    warehouse = tmp_path / "warehouse.duckdb"
    with duckdb.connect(str(warehouse)) as connection:
        connection.execute(
            "CREATE TABLE features AS SELECT * FROM (VALUES "
            "('2026-01-02'::DATE, 'BBCA', 0.01), "
            "('2026-01-02'::DATE, 'BBCA', 0.02)"
            ") AS t(date, ticker, ret_1d)"
        )

    with pytest.raises(ValueError, match="duplicate entity dates"):
        build_feature_store(warehouse, feature_columns=["ret_1d"])


def test_feature_store_cli_builds_requested_warehouse(tmp_path):
    warehouse = tmp_path / "warehouse.duckdb"
    with duckdb.connect(str(warehouse)) as connection:
        connection.execute(
            "CREATE TABLE features AS SELECT * FROM (VALUES "
            "('2026-01-02'::DATE, 'BBCA', 0.01)"
            ") AS t(date, ticker, ret_1d)"
        )

    completed = subprocess.run(
        [
            sys.executable,
            "scripts/build_feature_store.py",
            "--warehouse",
            str(warehouse),
            "--features",
            "ret_1d",
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    assert '"row_count": 1' in completed.stdout
