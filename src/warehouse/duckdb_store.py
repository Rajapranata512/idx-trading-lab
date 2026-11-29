from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb


_READERS = {"csv": "read_csv_auto", "parquet": "read_parquet", "json": "read_json_auto"}


def _ident(value: str) -> str:
    cleaned = "".join(char if char.isalnum() or char == "_" else "_" for char in value)
    if not cleaned or cleaned[0].isdigit():
        raise ValueError(f"Invalid warehouse dataset id: {value!r}")
    return cleaned.lower()


def _load_catalog(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload.get("datasets"), list):
        raise ValueError("Data catalog must contain a datasets list")
    return payload


def build_duckdb_warehouse(
    catalog_path: str | Path = "config/data_catalog.json",
    warehouse_path: str | Path = "warehouse/idx_trading_lab.duckdb",
    root: str | Path = ".",
    strict: bool = False,
) -> dict[str, Any]:
    """Materialize cataloged datasets and record catalog/lineage metadata."""
    catalog_file = Path(catalog_path)
    root_path = Path(root)
    output = Path(warehouse_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    catalog = _load_catalog(catalog_file)
    built_at = datetime.now(timezone.utc).isoformat()
    results: list[dict[str, Any]] = []

    with duckdb.connect(str(output)) as connection:
        connection.execute("CREATE OR REPLACE TABLE warehouse_catalog (dataset_id VARCHAR, path VARCHAR, kind VARCHAR, format VARCHAR, status VARCHAR, row_count BIGINT, built_at VARCHAR, error VARCHAR)")
        connection.execute("CREATE OR REPLACE TABLE warehouse_lineage (upstream_id VARCHAR, downstream_id VARCHAR, built_at VARCHAR)")
        for dataset in catalog["datasets"]:
            dataset_id = _ident(str(dataset["id"]))
            relative_path = Path(str(dataset["path"]))
            source = root_path / relative_path
            fmt = str(dataset.get("format", "")).lower()
            result = {"dataset_id": dataset_id, "path": relative_path.as_posix(), "kind": str(dataset.get("kind", "")), "format": fmt, "status": "missing", "row_count": 0, "built_at": built_at, "error": ""}
            try:
                if fmt not in _READERS:
                    raise ValueError(f"Unsupported catalog format: {fmt}")
                if not source.exists():
                    raise FileNotFoundError(str(relative_path))
                source_sql = str(source.resolve()).replace("'", "''")
                connection.execute(f'CREATE OR REPLACE TABLE "{dataset_id}" AS SELECT * FROM {_READERS[fmt]}(\'{source_sql}\')')
                result["status"] = "built"
                result["row_count"] = int(connection.execute(f'SELECT COUNT(*) FROM "{dataset_id}"').fetchone()[0])
            except Exception as exc:
                result["error"] = str(exc)
                if strict:
                    raise
            results.append(result)
        connection.executemany("INSERT INTO warehouse_catalog VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [tuple(item.values()) for item in results])
        lineage_rows = [(str(edge[0]), str(edge[1]), built_at) for edge in catalog.get("lineage", [])]
        if lineage_rows:
            connection.executemany("INSERT INTO warehouse_lineage VALUES (?, ?, ?)", lineage_rows)

    return {"warehouse_path": str(output), "built_at": built_at, "datasets": results, "built_count": sum(item["status"] == "built" for item in results), "missing_count": sum(item["status"] == "missing" for item in results)}
