from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

_SCRIPT = Path(sys.argv[0]).resolve()
_ROOT = _SCRIPT.parents[1] if _SCRIPT.parent.name == "scripts" else Path.cwd().resolve()
sys.path.insert(0, str(_ROOT))

from src.model_tracking.mlflow_tracker import track_databricks_shadow_run


def main() -> int:
    parser = argparse.ArgumentParser(description="Track a successful research pipeline as shadow-only")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--experiment", required=True)
    args = parser.parse_args()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    if manifest.get("status") != "success" or manifest.get("runtime_mode") != "EXECUTION_DISABLED":
        raise ValueError("Only successful EXECUTION_DISABLED manifests may be tracked")
    result = track_databricks_shadow_run(
        experiment_name=args.experiment,
        params={"pipeline": manifest["pipeline"], "run_id": manifest["run_id"]},
        metrics={"parity_pass": 1.0, "broker_orders_submitted": 0.0},
        tags={"source": "databricks-bundle"},
        artifact_paths=[args.manifest],
    )
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    exit_code = main()
    if exit_code:
        raise RuntimeError(f"MLflow shadow tracking exited with code {exit_code}")
