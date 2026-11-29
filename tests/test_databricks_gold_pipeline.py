from __future__ import annotations

import pandas as pd
import pytest

from src.features.contract import DERIVED_FEATURE_COLUMNS
from src.lakehouse.config import load_lakehouse_config
from src.lakehouse.gold_pipeline import execute_gold_parity


def _frame():
    values = {column: [float(index)] for index, column in enumerate(DERIVED_FEATURE_COLUMNS)}
    return pd.DataFrame({"ticker": ["BBCA"], "date": ["2026-11-27"], **values})


class MemoryGoldBackend:
    def __init__(self, frame):
        self.frame = frame.copy()
        self.tables = {}

    def read_snapshot(self, path):
        assert path == "features.csv"
        return self.frame.copy()

    @staticmethod
    def columns(data):
        return set(data.columns)

    @staticmethod
    def row_count(data):
        return len(data)

    @staticmethod
    def duplicate_count(data):
        return int(data.duplicated(["ticker", "date"]).sum())

    @staticmethod
    def select(data, columns):
        return data.loc[:, list(columns)].copy()

    def replace(self, table, data):
        self.tables[table] = data.copy()

    def read_table_pandas(self, table):
        return self.tables[table].copy()


def _config():
    return load_lakehouse_config("config/databricks_lakehouse.json")


def test_gold_snapshot_is_published_only_with_exact_feature_parity():
    frame = _frame()
    backend = MemoryGoldBackend(frame)

    report = execute_gold_parity(
        backend,
        _config(),
        "features.csv",
        reference_loader=lambda _: frame.copy(),
    )

    assert report["status"] == "pass"
    assert report["gold_table"] == "workspace.idx_trading_lab_gold.features_daily"
    assert report["runtime_mode"] == "EXECUTION_DISABLED"


def test_gold_snapshot_missing_contract_column_fails_closed():
    frame = _frame().drop(columns=[DERIVED_FEATURE_COLUMNS[-1]])

    with pytest.raises(ValueError, match="Missing Gold feature columns"):
        execute_gold_parity(
            MemoryGoldBackend(frame),
            _config(),
            "features.csv",
            reference_loader=lambda _: frame.copy(),
        )


def test_gold_snapshot_duplicate_entity_date_fails_closed():
    frame = pd.concat([_frame(), _frame()], ignore_index=True)

    with pytest.raises(ValueError, match="duplicate entity dates"):
        execute_gold_parity(
            MemoryGoldBackend(frame),
            _config(),
            "features.csv",
            reference_loader=lambda _: frame.copy(),
        )
