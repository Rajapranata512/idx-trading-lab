from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.warehouse import build_duckdb_warehouse


def main() -> int:
    parser = argparse.ArgumentParser(description="Materialize the data catalog into DuckDB")
    parser.add_argument("--catalog", default="config/data_catalog.json")
    parser.add_argument("--warehouse", default="warehouse/idx_trading_lab.duckdb")
    parser.add_argument("--root", default=".")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    result = build_duckdb_warehouse(args.catalog, args.warehouse, args.root, args.strict)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
