from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping
from uuid import uuid4

from src.lakehouse.config import LakehouseConfig


DAILY_PRICE_COLUMNS = (
    "date",
    "ticker",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "source",
    "ingested_at",
)
LAKEHOUSE_METADATA = ("_lakehouse_run_id", "_lakehouse_ingested_at_utc")


@dataclass(frozen=True)
class DeltaStage:
    name: str
    source_path: str
    target_table: str
    write_mode: str


@dataclass(frozen=True)
class DeltaPipelinePlan:
    run_id: str
    runtime_mode: str
    execution_disabled: bool
    required_columns: tuple[str, ...]
    required_metadata: tuple[str, ...]
    stages: tuple[DeltaStage, ...]


def build_bronze_silver_plan(
    config: LakehouseConfig,
    source_paths: Mapping[str, str],
    *,
    run_id: str | None = None,
) -> DeltaPipelinePlan:
    source_path = str(source_paths.get("daily_prices", "")).strip()
    if not source_path:
        raise ValueError("source_paths must include daily_prices")
    return DeltaPipelinePlan(
        run_id=run_id or str(uuid4()),
        runtime_mode=config.runtime_mode,
        execution_disabled=config.execution_disabled,
        required_columns=DAILY_PRICE_COLUMNS,
        required_metadata=LAKEHOUSE_METADATA,
        stages=(
            DeltaStage(
                name="bronze_daily_prices",
                source_path=source_path,
                target_table=config.table("bronze", "daily_prices_raw"),
                write_mode="append",
            ),
            DeltaStage(
                name="silver_daily_prices",
                source_path=source_path,
                target_table=config.table("silver", "daily_prices_validated"),
                write_mode="replace",
            ),
        ),
    )


class _RowBackendAdapter:
    def __init__(self, backend: Any):
        self.backend = backend

    def load_source(self, path: str) -> list[dict[str, object]]:
        return self.backend.read_rows(path)

    @staticmethod
    def columns(data: list[dict[str, object]]) -> set[str]:
        if not data:
            return set()
        return set.intersection(*(set(row) for row in data))

    @staticmethod
    def add_metadata(data, run_id: str, ingested_at: str):
        return [
            {
                **row,
                "_lakehouse_run_id": run_id,
                "_lakehouse_ingested_at_utc": ingested_at,
            }
            for row in data
        ]

    def append_once(self, table: str, data, run_id: str) -> bool:
        if self.backend.bronze_run_exists(table, run_id):
            return False
        self.backend.append_rows(table, data)
        return True

    @staticmethod
    def duplicate_count(data, keys: tuple[str, ...]) -> int:
        seen: set[tuple[object, ...]] = set()
        duplicates = 0
        for row in data:
            key = tuple(row.get(column) for column in keys)
            if key in seen:
                duplicates += 1
            seen.add(key)
        return duplicates

    def replace(self, table: str, data) -> None:
        self.backend.replace_rows(table, data)

    @staticmethod
    def row_count(data) -> int:
        return len(data)


class SparkDeltaBackend:
    """Narrow Spark adapter; PySpark is supplied by the Databricks runtime."""

    def __init__(self, spark: Any):
        self.spark = spark

    def load_source(self, path: str):
        return self.spark.read.option("header", True).option("inferSchema", True).csv(path)

    @staticmethod
    def columns(data) -> set[str]:
        return set(data.columns)

    @staticmethod
    def add_metadata(data, run_id: str, ingested_at: str):
        safe_run_id = run_id.replace("'", "''")
        safe_ingested_at = ingested_at.replace("'", "''")
        return data.selectExpr(
            "*",
            f"'{safe_run_id}' AS _lakehouse_run_id",
            f"'{safe_ingested_at}' AS _lakehouse_ingested_at_utc",
        )

    def append_once(self, table: str, data, run_id: str) -> bool:
        if self.spark.catalog.tableExists(table):
            safe_run_id = run_id.replace("'", "''")
            already_written = (
                self.spark.table(table)
                .where(f"_lakehouse_run_id = '{safe_run_id}'")
                .limit(1)
                .count()
            )
            if already_written:
                return False
        data.write.format("delta").mode("append").saveAsTable(table)
        return True

    @staticmethod
    def duplicate_count(data, keys: tuple[str, ...]) -> int:
        return int(data.groupBy(*keys).count().where("count > 1").limit(1).count())

    @staticmethod
    def replace(table: str, data) -> None:
        data.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(table)

    @staticmethod
    def row_count(data) -> int:
        return int(data.count())


def _coerce_backend(spark_or_backend: Any):
    if hasattr(spark_or_backend, "read_rows"):
        return _RowBackendAdapter(spark_or_backend)
    return SparkDeltaBackend(spark_or_backend)


def ensure_lakehouse_namespaces(spark: Any, config: LakehouseConfig) -> None:
    """Create only the governed catalog and schemas declared by validated config."""
    if config.catalog != "workspace":
        spark.sql(f"CREATE CATALOG IF NOT EXISTS `{config.catalog}`")
    for schema in config.schemas.values():
        spark.sql(f"CREATE SCHEMA IF NOT EXISTS `{config.catalog}`.`{schema}`")


def execute_bronze_silver_plan(spark: Any, plan: DeltaPipelinePlan) -> dict[str, object]:
    if plan.runtime_mode != "EXECUTION_DISABLED" or plan.execution_disabled is not True:
        raise ValueError("Delta pipeline must remain EXECUTION_DISABLED")
    backend = _coerce_backend(spark)
    source = backend.load_source(plan.stages[0].source_path)
    ingested_at = datetime.now(timezone.utc).isoformat()
    enriched = backend.add_metadata(source, plan.run_id, ingested_at)
    bronze_written = backend.append_once(plan.stages[0].target_table, enriched, plan.run_id)

    missing = sorted(set(plan.required_columns) - backend.columns(source))
    if missing:
        raise ValueError(f"Missing required daily price columns: {missing}")
    duplicate_count = backend.duplicate_count(source, ("ticker", "date"))
    if duplicate_count:
        raise ValueError(f"Duplicate daily price entity dates: {duplicate_count}")
    if backend.row_count(source) == 0:
        raise ValueError("Daily price source is empty")

    backend.replace(plan.stages[1].target_table, enriched)
    return {
        "status": "success",
        "runtime_mode": "EXECUTION_DISABLED",
        "run_id": plan.run_id,
        "bronze_written": bronze_written,
        "row_count": backend.row_count(source),
        "stages": [stage.name for stage in plan.stages],
        "safety": {
            "execution_disabled": True,
            "broker_orders_submitted": False,
            "promotion_override": False,
        },
    }
