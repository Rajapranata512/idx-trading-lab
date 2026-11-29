from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


EXPECTED_ROLE = "nested_challenger_selection_research"


def build_comparison(state: dict[str, Any]) -> dict[str, Any]:
    modes: dict[str, Any] = {}
    for mode, payload in (state.get("modes") or {}).items():
        walk_forward = payload.get("walk_forward") or {}
        if walk_forward.get("evidence_role") != EXPECTED_ROLE:
            raise ValueError(f"{mode} walk-forward evidence role is not challenger research")
        folds = []
        for fold in walk_forward.get("folds") or []:
            folds.append(
                {
                    "fold": fold.get("fold"),
                    "selected_model": fold.get("selected_model"),
                    "locked_threshold": fold.get("locked_threshold"),
                    "holdout_auc": fold.get("holdout_auc"),
                    "holdout_ece": fold.get("holdout_ece"),
                    "test_probability": fold.get("test_probability") or {},
                    "abstention_reason": fold.get("abstention_reason"),
                    "metrics": fold.get("metrics") or {},
                }
            )
        calibration = payload.get("calibration") or {}
        experiment = payload.get("experiment") or {}
        modes[str(mode)] = {
            "status": payload.get("status"),
            "training_rows": payload.get("rows"),
            "holdout_auc": calibration.get("holdout_auc"),
            "holdout_ece": calibration.get("ece"),
            "experiment_id": experiment.get("experiment_id"),
            "training_frame_sha256": experiment.get("training_frame_sha256"),
            "random_seed": experiment.get("random_seed"),
            "completed_folds": walk_forward.get("completed_folds"),
            "total_oos_trades": walk_forward.get("total_oos_trades"),
            "zero_trade_folds": walk_forward.get("zero_trade_folds"),
            "abstention_reasons": walk_forward.get("abstention_reasons") or {},
            "promotion_eligible": False,
            "folds": folds,
        }
    return {
        "schema_version": "1.0",
        "source_state_at": state.get("last_success_at"),
        "evidence_role": EXPECTED_ROLE,
        "promotion_eligible": False,
        "final_execution_eligible": False,
        "runtime_mode": "EXECUTION_DISABLED",
        "modes": modes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Export bounded Model V2 challenger evidence")
    parser.add_argument("--state", default="reports/model_v2_state.json")
    parser.add_argument("--output", default="reports/model_v2_challenger_comparison.json")
    args = parser.parse_args()
    state = json.loads(Path(args.state).read_text(encoding="utf-8"))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(build_comparison(state), indent=2, ensure_ascii=True),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
