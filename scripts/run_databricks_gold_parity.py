from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

_SCRIPT = Path(sys.argv[0]).resolve()
_ROOT = _SCRIPT.parents[1] if _SCRIPT.parent.name == "scripts" else Path.cwd().resolve()
sys.path.insert(0, str(_ROOT))

from src.lakehouse.config import load_lakehouse_config
from src.lakehouse.gold_pipeline import execute_gold_parity


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Publish a frozen Gold snapshot and verify parity")
    parser.add_argument(
        "--config",
        default=str(_ROOT / "config" / "databricks_lakehouse.json"),
    )
    parser.add_argument("--feature-snapshot", required=True)
    parser.add_argument("--parity-output", required=True)
    parser.add_argument("--tolerance", type=float, default=1e-9)
    return parser.parse_args()


def main() -> int:
    args = _arguments()
    try:
        from pyspark.sql import SparkSession

        report = execute_gold_parity(
            SparkSession.builder.getOrCreate(),
            load_lakehouse_config(args.config),
            args.feature_snapshot,
            tolerance=args.tolerance,
        )
    except ValueError as exc:
        report = {"status": "fail", "reason": str(exc), "runtime_mode": "EXECUTION_DISABLED"}
    except Exception as exc:
        report = {"status": "fail", "reason": type(exc).__name__, "runtime_mode": "EXECUTION_DISABLED"}
    output = Path(args.parity_output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=True), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    exit_code = main()
    if exit_code:
        raise RuntimeError(f"Gold parity exited with code {exit_code}")
