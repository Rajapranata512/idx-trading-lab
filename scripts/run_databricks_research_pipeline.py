from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

_SCRIPT = Path(sys.argv[0]).resolve()
_ROOT = _SCRIPT.parents[1] if _SCRIPT.parent.name == "scripts" else Path.cwd().resolve()
sys.path.insert(0, str(_ROOT))

from src.lakehouse.config import load_lakehouse_config
from src.lakehouse.delta_pipeline import (
    build_bronze_silver_plan,
    ensure_lakehouse_namespaces,
    execute_bronze_silver_plan,
)


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the research-only Databricks lakehouse pipeline")
    parser.add_argument(
        "--config",
        default=str(_ROOT / "config" / "databricks_lakehouse.json"),
    )
    parser.add_argument("--daily-prices", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--stage-output", required=True)
    return parser.parse_args()


def main() -> int:
    args = _arguments()
    started_at = datetime.now(timezone.utc).isoformat()
    config = load_lakehouse_config(args.config)
    plan = build_bronze_silver_plan(
        config,
        {"daily_prices": args.daily_prices},
        run_id=args.run_id,
    )
    try:
        from pyspark.sql import SparkSession

        spark = SparkSession.builder.getOrCreate()
        ensure_lakehouse_namespaces(spark, config)
        result = execute_bronze_silver_plan(spark, plan)
        stage = {"name": "bronze_silver", "status": "success", "started_at": started_at, **result}
    except ValueError as exc:
        stage = {
            "name": "bronze_silver",
            "status": "blocked",
            "reason": str(exc),
            "run_id": plan.run_id,
            "started_at": started_at,
        }
    except Exception as exc:
        stage = {
            "name": "bronze_silver",
            "status": "failed",
            "reason": type(exc).__name__,
            "run_id": plan.run_id,
            "started_at": started_at,
        }
    stage["finished_at"] = datetime.now(timezone.utc).isoformat()
    output = Path(args.stage_output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(stage, indent=2, ensure_ascii=True), encoding="utf-8")
    print(json.dumps(stage, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    exit_code = main()
    if exit_code:
        raise RuntimeError(f"research pipeline exited with code {exit_code}")
