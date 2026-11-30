from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import pandas as pd

_SCRIPT = Path(sys.argv[0]).resolve()
_ROOT = _SCRIPT.parents[1] if _SCRIPT.parent.name == "scripts" else Path.cwd().resolve()
sys.path.insert(0, str(_ROOT))

from src.model_v2.outer_evaluation import evaluate_locked_outer_block, freeze_locked_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Freeze or evaluate Model V2 locked-artifact outer evidence")
    subparsers = parser.add_subparsers(dest="command", required=True)

    freeze = subparsers.add_parser("freeze")
    freeze.add_argument("--model-dir", required=True)
    freeze.add_argument("--modes", nargs="+", required=True)
    freeze.add_argument("--outer-cutoff-date", required=True)
    freeze.add_argument("--output", required=True)

    evaluate = subparsers.add_parser("evaluate")
    evaluate.add_argument("--model-dir", required=True)
    evaluate.add_argument("--lock", required=True)
    evaluate.add_argument("--outer-data", required=True)
    evaluate.add_argument("--output", required=True)
    evaluate.add_argument("--min-rows", type=int, default=120)
    args = parser.parse_args()

    if args.command == "freeze":
        payload = freeze_locked_artifacts(args.model_dir, args.modes, args.outer_cutoff_date, args.output)
    else:
        lock = json.loads(Path(args.lock).read_text(encoding="utf-8"))
        outer = pd.read_parquet(args.outer_data) if Path(args.outer_data).suffix.lower() == ".parquet" else pd.read_csv(args.outer_data)
        payload = evaluate_locked_outer_block(outer, lock, args.model_dir, min_rows=args.min_rows)
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")
        if payload["status"] != "ok":
            return 2
    print(json.dumps(payload, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
