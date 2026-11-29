from __future__ import annotations

from src.lakehouse.manifest import build_run_manifest


def _manifest(stages, parity):
    return build_run_manifest(
        stages,
        parity,
        run_id="run-001",
        started_at="2026-11-29T08:00:00+00:00",
        finished_at="2026-11-29T08:05:00+00:00",
    )


def test_success_requires_all_stages_and_parity_to_pass():
    manifest = _manifest(
        [{"name": "bronze_silver", "status": "success"}],
        {"status": "pass", "value_mismatch_count": 0},
    )

    assert manifest["status"] == "success"
    assert manifest["runtime_mode"] == "EXECUTION_DISABLED"


def test_blocked_validation_stage_blocks_manifest():
    manifest = _manifest(
        [{"name": "bronze_silver", "status": "blocked", "reason": "duplicates"}],
        {"status": "not_run"},
    )

    assert manifest["status"] == "blocked"


def test_failed_stage_has_precedence_over_blocked_state():
    manifest = _manifest(
        [
            {"name": "bronze_silver", "status": "blocked"},
            {"name": "monitoring", "status": "failed"},
        ],
        {"status": "fail"},
    )

    assert manifest["status"] == "failed"


def test_failed_parity_blocks_otherwise_successful_run():
    manifest = _manifest(
        [{"name": "bronze_silver", "status": "success"}],
        {"status": "fail", "value_mismatch_count": 1},
    )

    assert manifest["status"] == "blocked"


def test_manifest_safety_fields_are_immutable():
    manifest = _manifest([], {"status": "not_run"})

    assert manifest["safety"] == {
        "execution_disabled": True,
        "broker_orders_submitted": False,
        "promotion_override": False,
        "risk_gates_modified": False,
    }
