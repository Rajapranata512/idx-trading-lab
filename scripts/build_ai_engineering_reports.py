from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.model_tracking.reporting import build_ai_engineering_reports


def main() -> None:
    parser = argparse.ArgumentParser(description="Build fail-closed AI engineering governance reports")
    parser.add_argument("--model-state", default="reports/model_v2_state.json")
    parser.add_argument("--model-dir", default="models/model_v2")
    parser.add_argument("--reports-dir", default="reports")
    parser.add_argument("--shadow-report", default="reports/model_v2_shadow_signals.json")
    parser.add_argument("--drift-reference", default="data/processed/model_v2_drift_reference.parquet")
    parser.add_argument("--drift-current", default="data/processed/model_v2_drift_current.parquet")
    args = parser.parse_args()
    result = build_ai_engineering_reports(
        model_state_path=args.model_state,
        model_dir=args.model_dir,
        reports_dir=args.reports_dir,
        shadow_report_path=args.shadow_report,
        drift_reference_path=args.drift_reference,
        drift_current_path=args.drift_current,
    )
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
