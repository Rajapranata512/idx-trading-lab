from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.orchestration import run_research_foundation


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the research-only warehouse pipeline")
    parser.add_argument("--root", default=".")
    parser.add_argument("--catalog", default="config/data_catalog.json")
    parser.add_argument("--warehouse", default="warehouse/idx_trading_lab.duckdb")
    parser.add_argument("--manifest", default="reports/research_pipeline_manifest.json")
    parser.add_argument("--features", nargs="+", default=None)
    args = parser.parse_args()
    result = run_research_foundation(
        root=args.root,
        catalog_path=args.catalog,
        warehouse_path=args.warehouse,
        manifest_path=args.manifest,
        feature_columns=args.features,
    )
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
