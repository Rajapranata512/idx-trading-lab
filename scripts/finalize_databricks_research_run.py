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
from src.lakehouse.manifest import build_run_manifest


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Finalize the bounded Databricks research manifest")
    parser.add_argument(
        "--config",
        default=str(_ROOT / "config" / "databricks_lakehouse.json"),
    )
    parser.add_argument("--bronze-stage", required=True)
    parser.add_argument("--parity-report", required=True)
    parser.add_argument("--manifest-output", required=True)
    return parser.parse_args()


def main() -> int:
    args = _arguments()
    config = load_lakehouse_config(args.config)
    stage = json.loads(Path(args.bronze_stage).read_text(encoding="utf-8"))
    parity = json.loads(Path(args.parity_report).read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc).isoformat()
    manifest = build_run_manifest(
        [stage],
        parity,
        run_id=str(stage.get("run_id", "unknown")),
        started_at=str(stage.get("started_at", now)),
        finished_at=now,
    )
    output = Path(args.manifest_output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2, ensure_ascii=True), encoding="utf-8")

    from pyspark.sql import SparkSession

    SparkSession.builder.getOrCreate().createDataFrame(
        [{
            "run_id": manifest["run_id"],
            "status": manifest["status"],
            "runtime_mode": manifest["runtime_mode"],
            "finished_at": manifest["finished_at"],
            "manifest_json": json.dumps(manifest, ensure_ascii=True),
        }]
    ).write.format("delta").mode("append").saveAsTable(config.table("monitoring", "pipeline_runs"))
    print(json.dumps(manifest, ensure_ascii=True))
    return 0 if manifest["status"] == "success" else 1


if __name__ == "__main__":
    exit_code = main()
    if exit_code:
        raise RuntimeError(f"manifest finalization exited with code {exit_code}")
