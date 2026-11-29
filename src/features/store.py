from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Iterable

import duckdb

from src.features.contract import DERIVED_FEATURE_COLUMNS, FEATURE_CONTRACT_VERSION


def feature_store_contract() -> dict[str, object]:
    """Return the immutable entity-time and feature contract for backend parity."""
    return {
        "contract_version": FEATURE_CONTRACT_VERSION,
        "entity_keys": ["ticker", "date"],
        "feature_columns": list(DERIVED_FEATURE_COLUMNS),
    }


def _quote_identifier(value: str) -> str:
    if not value or any(not (character.isalnum() or character == "_") for character in value):
        raise ValueError(f"Invalid feature-store identifier: {value!r}")
    return f'"{value}"'


def _columns(connection: duckdb.DuckDBPyConnection, table: str) -> set[str]:
    rows = connection.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = ?",
        [table],
    ).fetchall()
    return {str(row[0]) for row in rows}


def build_feature_store(
    warehouse_path: str | Path = "warehouse/idx_trading_lab.duckdb",
    source_table: str = "features",
    store_table: str = "feature_store",
    feature_columns: Iterable[str] | None = None,
) -> dict[str, object]:
    """Build a point-in-time feature table from the cataloged feature dataset."""
    selected = list(feature_columns or DERIVED_FEATURE_COLUMNS)
    if not selected or len(set(selected)) != len(selected):
        raise ValueError("feature_columns must be non-empty and unique")
    source_identifier = _quote_identifier(source_table)
    store_identifier = _quote_identifier(store_table)
    selected_identifiers = [_quote_identifier(column) for column in selected]
    built_at = datetime.now(timezone.utc).isoformat()

    with duckdb.connect(str(warehouse_path)) as connection:
        available = _columns(connection, source_table)
        required = {"date", "ticker", *selected}
        missing = sorted(required - available)
        if missing:
            raise ValueError(f"Feature contract columns missing: {missing}")
        duplicate_count = connection.execute(
            f"SELECT COUNT(*) FROM (SELECT ticker, date FROM {source_identifier} "
            "GROUP BY ticker, date HAVING COUNT(*) > 1)"
        ).fetchone()[0]
        if duplicate_count:
            raise ValueError(f"Feature store has duplicate entity dates: {duplicate_count}")
        projection = ", ".join(["ticker", "date", *selected_identifiers])
        connection.execute(
            f"CREATE OR REPLACE TABLE {store_identifier} AS "
            f"SELECT {projection} FROM {source_identifier} ORDER BY ticker, date"
        )
        row_count = int(connection.execute(f"SELECT COUNT(*) FROM {store_identifier}").fetchone()[0])
        connection.execute(
            "CREATE OR REPLACE TABLE feature_store_metadata "
            "(store_table VARCHAR, source_table VARCHAR, contract_version VARCHAR, "
            "feature_count INTEGER, row_count BIGINT, built_at VARCHAR)"
        )
        connection.execute(
            "INSERT INTO feature_store_metadata VALUES (?, ?, ?, ?, ?, ?)",
            [store_table, source_table, FEATURE_CONTRACT_VERSION, len(selected), row_count, built_at],
        )
    return {
        "warehouse_path": str(warehouse_path),
        "store_table": store_table,
        "source_table": source_table,
        "contract_version": FEATURE_CONTRACT_VERSION,
        "feature_count": len(selected),
        "row_count": row_count,
        "built_at": built_at,
    }


def get_feature_vector(
    warehouse_path: str | Path,
    ticker: str,
    as_of: str,
    store_table: str = "feature_store",
) -> dict[str, object] | None:
    """Return the latest feature vector at or before ``as_of`` for one ticker."""
    table_identifier = _quote_identifier(store_table)
    with duckdb.connect(str(warehouse_path), read_only=True) as connection:
        row = connection.execute(
            f"SELECT * FROM {table_identifier} WHERE ticker = ? AND date <= ? "
            "ORDER BY date DESC LIMIT 1",
            [ticker, as_of],
        ).fetchone()
        if row is None:
            return None
        columns = [description[0] for description in connection.description]
    return {
        column: float(value) if isinstance(value, Decimal) else value
        for column, value in zip(columns, row)
    }
