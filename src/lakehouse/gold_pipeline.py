from __future__ import annotations

from typing import Any

import pandas as pd

from src.features.contract import DERIVED_FEATURE_COLUMNS
from src.lakehouse.config import LakehouseConfig
from src.lakehouse.parity import compare_feature_snapshots


GOLD_ENTITY_COLUMNS = ("ticker", "date")


class SparkGoldBackend:
    """Small Spark boundary used by the bounded Gold parity stage."""

    def __init__(self, spark: Any):
        self.spark = spark

    def read_snapshot(self, path: str):
        if path.lower().endswith(".parquet"):
            return self.spark.read.parquet(path)
        return self.spark.read.option("header", True).option("inferSchema", True).csv(path)

    @staticmethod
    def columns(data) -> set[str]:
        return set(data.columns)

    @staticmethod
    def row_count(data) -> int:
        return int(data.count())

    @staticmethod
    def duplicate_count(data) -> int:
        return int(data.groupBy(*GOLD_ENTITY_COLUMNS).count().where("count > 1").limit(1).count())

    @staticmethod
    def select(data, columns: tuple[str, ...]):
        return data.select(*columns)

    @staticmethod
    def replace(table: str, data) -> None:
        data.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(table)

    def read_table_pandas(self, table: str) -> pd.DataFrame:
        return self.spark.table(table).toPandas()


def _reference_frame(path: str) -> pd.DataFrame:
    if path.lower().endswith(".parquet"):
        return pd.read_parquet(path)
    return pd.read_csv(path)


def execute_gold_parity(
    spark_or_backend: Any,
    config: LakehouseConfig,
    snapshot_path: str,
    *,
    tolerance: float = 1e-9,
    reference_loader=_reference_frame,
) -> dict[str, object]:
    if config.runtime_mode != "EXECUTION_DISABLED" or config.execution_disabled is not True:
        raise ValueError("Gold pipeline must remain EXECUTION_DISABLED")
    backend = spark_or_backend if hasattr(spark_or_backend, "read_snapshot") else SparkGoldBackend(spark_or_backend)
    source = backend.read_snapshot(snapshot_path)
    required = (*GOLD_ENTITY_COLUMNS, *DERIVED_FEATURE_COLUMNS)
    missing = sorted(set(required) - backend.columns(source))
    if missing:
        raise ValueError(f"Missing Gold feature columns: {missing}")
    if backend.row_count(source) == 0:
        raise ValueError("Gold feature snapshot is empty")
    duplicates = backend.duplicate_count(source)
    if duplicates:
        raise ValueError(f"Gold feature snapshot has duplicate entity dates: {duplicates}")

    selected = backend.select(source, required)
    table = config.table("gold", "features_daily")
    backend.replace(table, selected)
    candidate = backend.read_table_pandas(table)
    reference = reference_loader(snapshot_path).loc[:, list(required)]
    report = compare_feature_snapshots(reference, candidate, tolerance=tolerance)
    report.update(
        {
            "contract_version": config.feature_contract_version,
            "gold_table": table,
            "runtime_mode": "EXECUTION_DISABLED",
        }
    )
    return report
