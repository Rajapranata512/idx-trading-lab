from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from src.lakehouse.config import load_lakehouse_config
from src.lakehouse.delta_pipeline import build_bronze_silver_plan, execute_bronze_silver_plan
from src.lakehouse.manifest import build_run_manifest


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the research-only Databricks lakehouse pipeline")
    parser.add_argument("--config", default="config/databricks_lakehouse.json")
    parser.add_argument("--daily-prices", required=True)
    parser.add_argument("--manifest-output", required=True)
    return parser.parse_args()


def main() -> int:
    args = _arguments()
    started_at = datetime.now(timezone.utc).isoformat()
    config = load_lakehouse_config(args.config)
    plan = build_bronze_silver_plan(config, {"daily_prices": args.daily_prices})
    stages: list[dict[str, object]] = []
    parity: dict[str, object] = {"status": "not_run", "reason": "gold parity task pending"}
    try:
        from pyspark.sql import SparkSession

        result = execute_bronze_silver_plan(SparkSession.getActiveSession(), plan)
        stages.append({"name": "bronze_silver", "status": "success", **result})
    except ValueError as exc:
        stages.append({"name": "bronze_silver", "status": "blocked", "reason": str(exc)})
    except Exception as exc:
        stages.append({"name": "bronze_silver", "status": "failed", "reason": type(exc).__name__})
    manifest = build_run_manifest(
        stages,
        parity,
        run_id=plan.run_id,
        started_at=started_at,
        finished_at=datetime.now(timezone.utc).isoformat(),
    )
    output = Path(args.manifest_output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2, ensure_ascii=True), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=True))
    return 0 if manifest["status"] in {"success", "blocked"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
