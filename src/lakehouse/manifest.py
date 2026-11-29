from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def build_run_manifest(
    stages: Sequence[Mapping[str, Any]],
    parity: Mapping[str, Any],
    *,
    run_id: str,
    started_at: str,
    finished_at: str,
) -> dict[str, object]:
    stage_statuses = [str(stage.get("status", "failed")) for stage in stages]
    parity_status = str(parity.get("status", "not_run"))
    if "failed" in stage_statuses:
        status = "failed"
    elif "blocked" in stage_statuses or parity_status == "fail":
        status = "blocked"
    elif stage_statuses and all(value == "success" for value in stage_statuses) and parity_status == "pass":
        status = "success"
    else:
        status = "blocked"
    return {
        "schema_version": "1.0",
        "pipeline": "databricks_research_foundation",
        "run_id": str(run_id),
        "status": status,
        "runtime_mode": "EXECUTION_DISABLED",
        "started_at": str(started_at),
        "finished_at": str(finished_at),
        "stages": [dict(stage) for stage in stages],
        "parity": dict(parity),
        "safety": {
            "execution_disabled": True,
            "broker_orders_submitted": False,
            "promotion_override": False,
            "risk_gates_modified": False,
        },
    }
