from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.features.store import build_feature_store


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the point-in-time DuckDB feature store")
    parser.add_argument("--warehouse", default="warehouse/idx_trading_lab.duckdb")
    parser.add_argument("--source-table", default="features")
    parser.add_argument("--store-table", default="feature_store")
    parser.add_argument("--features", nargs="+", default=None)
    args = parser.parse_args()
    result = build_feature_store(
        args.warehouse,
        source_table=args.source_table,
        store_table=args.store_table,
        feature_columns=args.features,
    )
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
