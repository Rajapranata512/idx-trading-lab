from __future__ import annotations

import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


def _contains_sensitive_key(value) -> bool:
    if isinstance(value, dict):
        for key, nested in value.items():
            if any(part in str(key).lower() for part in ("token", "password", "secret", "credential")):
                return True
            if _contains_sensitive_key(nested):
                return True
    if isinstance(value, list):
        return any(_contains_sensitive_key(item) for item in value)
    return False


def test_lakehouse_config_is_secret_free_and_execution_disabled():
    payload = json.loads((ROOT / "config/databricks_lakehouse.json").read_text(encoding="utf-8"))

    assert payload["runtime_mode"] == "EXECUTION_DISABLED"
    assert payload["execution_disabled"] is True
    assert _contains_sensitive_key(payload) is False


def test_asset_bundle_has_shadow_tags_and_no_automatic_schedule():
    bundle = yaml.safe_load((ROOT / "databricks.yml").read_text(encoding="utf-8"))
    resources = yaml.safe_load((ROOT / "resources/idx_research_job.yml").read_text(encoding="utf-8"))
    job = resources["resources"]["jobs"]["idx_research_foundation"]

    assert bundle["bundle"]["name"] == "idx-trading-lab"
    assert job["tags"]["runtime_mode"] == "EXECUTION_DISABLED"
    assert job["tags"]["broker_execution"] == "disabled"
    assert job["tags"]["promotion_state"] == "shadow"
    assert "schedule" not in job
    assert "trigger" not in job
    assert "continuous" not in job


def test_ci_validates_databricks_assets_without_deploying_workspace():
    workflow = (ROOT / ".github/workflows/daily-run.yml").read_text(encoding="utf-8")

    assert "Validate Databricks Assets" in workflow
    assert "tests/test_databricks_assets.py" in workflow
    assert "databricks bundle deploy" not in workflow


def test_deployment_runbook_documents_validate_deploy_run_and_rollback():
    runbook = (ROOT / "docs/DATABRICKS_DEPLOYMENT.md").read_text(encoding="utf-8")

    for command in (
        "databricks bundle validate",
        "databricks bundle deploy",
        "databricks bundle run",
        "databricks bundle destroy",
    ):
        assert command in runbook
    assert "EXECUTION_DISABLED" in runbook
    assert "workspace-deployed" in runbook


def test_yaml_parser_is_declared_dependency():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")

    assert "PyYAML>=6.0" in requirements
