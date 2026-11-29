from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.monitoring import monitor_feature_drift


def main() -> int:
    parser = argparse.ArgumentParser(description="Run advisory point-in-time feature drift monitoring")
    parser.add_argument("--warehouse", default="warehouse/idx_trading_lab.duckdb")
    parser.add_argument("--reference-start", required=True)
    parser.add_argument("--reference-end", required=True)
    parser.add_argument("--current-start", required=True)
    parser.add_argument("--current-end", required=True)
    parser.add_argument("--features", nargs="+", required=True)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    result = monitor_feature_drift(
        args.warehouse,
        reference_start=args.reference_start,
        reference_end=args.reference_end,
        current_start=args.current_start,
        current_end=args.current_end,
        feature_columns=args.features,
    )
    payload = json.dumps(result, indent=2, ensure_ascii=True)
    print(payload)
    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(payload, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
