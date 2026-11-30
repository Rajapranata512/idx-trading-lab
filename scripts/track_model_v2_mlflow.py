from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _add_project_root(project_root: str | Path) -> None:
    root = str(Path(project_root).resolve())
    if root not in sys.path:
        sys.path.insert(0, root)


def main() -> int:
    parser = argparse.ArgumentParser(description="Track a Model V2 state report in MLflow")
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--tracking-uri", default=None)
    parser.add_argument("--experiment", default="idx-trading-lab-model-v2")
    args = parser.parse_args()
    _add_project_root(args.project_root)
    import mlflow

    from src.model_tracking import log_model_state_report

    if args.tracking_uri:
        mlflow.set_tracking_uri(args.tracking_uri)
    result = log_model_state_report(args.report, mlflow, experiment_name=args.experiment)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    exit_code = main()
    if exit_code:
        raise RuntimeError(f"MLflow model tracking exited with code {exit_code}")
