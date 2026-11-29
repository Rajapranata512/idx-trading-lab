from __future__ import annotations

import json

import pytest

from src.lakehouse.config import load_lakehouse_config
from src.lakehouse.delta_pipeline import (
    build_bronze_silver_plan,
    ensure_lakehouse_namespaces,
    execute_bronze_silver_plan,
)


class MemoryDeltaBackend:
    def __init__(self, rows):
        self.rows = list(rows)
        self.appends = []
        self.replacements = []

    def bronze_run_exists(self, table, run_id):
        return any(
            appended_table == table
            and any(row.get("_lakehouse_run_id") == run_id for row in rows)
            for appended_table, rows in self.appends
        )

    def read_rows(self, path):
        assert path == "prices.csv"
        return [dict(row) for row in self.rows]

    def append_rows(self, table, rows):
        self.appends.append((table, list(rows)))

    def replace_rows(self, table, rows):
        self.replacements.append((table, list(rows)))


def _config():
    return load_lakehouse_config("config/databricks_lakehouse.json")


def _row(**overrides):
    row = {
        "date": "2026-11-27",
        "ticker": "BBCA",
        "open": 9000.0,
        "high": 9100.0,
        "low": 8950.0,
        "close": 9050.0,
        "volume": 1000000,
        "source": "frozen-test",
        "ingested_at": "2026-11-29T08:00:00Z",
    }
    row.update(overrides)
    return row


def test_builds_deterministic_bronze_silver_stage_order():
    plan = build_bronze_silver_plan(
        _config(), {"daily_prices": "prices.csv"}, run_id="run-001"
    )

    assert [stage.name for stage in plan.stages] == ["bronze_daily_prices", "silver_daily_prices"]
    assert plan.stages[0].target_table == "idx_trading_lab.bronze.daily_prices_raw"
    assert plan.stages[1].target_table == "idx_trading_lab.silver.daily_prices_validated"
    assert plan.required_metadata == ("_lakehouse_run_id", "_lakehouse_ingested_at_utc")
    assert plan.runtime_mode == "EXECUTION_DISABLED"


def test_executes_append_only_bronze_and_atomic_silver_publication():
    backend = MemoryDeltaBackend([_row()])
    plan = build_bronze_silver_plan(
        _config(), {"daily_prices": "prices.csv"}, run_id="run-001"
    )

    result = execute_bronze_silver_plan(backend, plan)

    assert len(backend.appends) == 1
    assert len(backend.replacements) == 1
    assert backend.appends[0][1][0]["_lakehouse_run_id"] == "run-001"
    assert result["status"] == "success"
    assert result["bronze_written"] is True
    assert result["safety"] == {
        "execution_disabled": True,
        "broker_orders_submitted": False,
        "promotion_override": False,
    }


def test_retry_with_same_run_id_does_not_duplicate_bronze_rows():
    backend = MemoryDeltaBackend([_row()])
    plan = build_bronze_silver_plan(
        _config(), {"daily_prices": "prices.csv"}, run_id="run-retry"
    )

    first = execute_bronze_silver_plan(backend, plan)
    second = execute_bronze_silver_plan(backend, plan)

    assert first["bronze_written"] is True
    assert second["bronze_written"] is False
    assert len(backend.appends) == 1
    assert len(backend.replacements) == 2


def test_missing_required_columns_block_silver_publication():
    row = _row()
    del row["close"]
    backend = MemoryDeltaBackend([row])
    plan = build_bronze_silver_plan(
        _config(), {"daily_prices": "prices.csv"}, run_id="run-002"
    )

    with pytest.raises(ValueError, match="Missing required daily price columns"):
        execute_bronze_silver_plan(backend, plan)

    assert len(backend.appends) == 1
    assert backend.replacements == []


def test_duplicate_entity_dates_block_silver_publication():
    backend = MemoryDeltaBackend([_row(), _row(close=9060.0)])
    plan = build_bronze_silver_plan(
        _config(), {"daily_prices": "prices.csv"}, run_id="run-003"
    )

    with pytest.raises(ValueError, match="Duplicate daily price entity dates"):
        execute_bronze_silver_plan(backend, plan)

    assert len(backend.appends) == 1
    assert backend.replacements == []


def test_plan_requires_daily_price_source():
    with pytest.raises(ValueError, match="daily_prices"):
        build_bronze_silver_plan(_config(), {}, run_id="run-004")


def test_namespace_bootstrap_is_bounded_to_validated_catalog_and_schemas():
    class SqlRecorder:
        def __init__(self):
            self.statements = []

        def sql(self, statement):
            self.statements.append(statement)

    spark = SqlRecorder()

    ensure_lakehouse_namespaces(spark, _config())

    assert spark.statements[0] == "CREATE CATALOG IF NOT EXISTS `idx_trading_lab`"
    assert len(spark.statements) == 6
    assert "CREATE SCHEMA IF NOT EXISTS `idx_trading_lab`.`bronze`" in spark.statements
    assert "CREATE SCHEMA IF NOT EXISTS `idx_trading_lab`.`monitoring`" in spark.statements
