from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import mlflow

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.model_tracking import log_model_state_report


def main() -> int:
    parser = argparse.ArgumentParser(description="Track a Model V2 state report in MLflow")
    parser.add_argument("--report", required=True)
    parser.add_argument("--tracking-uri", default=None)
    parser.add_argument("--experiment", default="idx-trading-lab-model-v2")
    args = parser.parse_args()
    if args.tracking_uri:
        mlflow.set_tracking_uri(args.tracking_uri)
    result = log_model_state_report(args.report, mlflow, experiment_name=args.experiment)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    exit_code = main()
    if exit_code:
        raise RuntimeError(f"MLflow model tracking exited with code {exit_code}")
