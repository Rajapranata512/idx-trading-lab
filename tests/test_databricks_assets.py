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
    assert job["environments"][0]["environment_key"] == "default"
    assert job["environments"][0]["spec"]["environment_version"] == "2"
    assert [task["task_key"] for task in job["tasks"]] == [
        "bronze_silver",
        "gold_parity",
        "monitoring_manifest",
        "mlflow_shadow",
        "mlflow_model_v2",
    ]
    assert all(task["environment_key"] == "default" for task in job["tasks"])
    assert job["tasks"][1]["depends_on"] == [{"task_key": "bronze_silver"}]
    assert job["tasks"][2]["depends_on"] == [{"task_key": "gold_parity"}]
    assert job["tasks"][3]["depends_on"] == [{"task_key": "monitoring_manifest"}]
    assert job["tasks"][4]["depends_on"] == [{"task_key": "monitoring_manifest"}]
    bronze_parameters = job["tasks"][0]["spark_python_task"]["parameters"]
    assert bronze_parameters[bronze_parameters.index("--run-id") + 1] == "{{job.run_id}}"
    model_parameters = job["tasks"][4]["spark_python_task"]["parameters"]
    assert model_parameters[model_parameters.index("--project-root") + 1] == "${workspace.file_path}"
    assert model_parameters[model_parameters.index("--report") + 1] == (
        "${workspace.file_path}/reports/model_v2_state.json"
    )


def test_bundle_includes_all_bounded_workspace_artifacts():
    bundle = yaml.safe_load((ROOT / "databricks.yml").read_text(encoding="utf-8"))
    variables = bundle["variables"]

    for name in (
        "daily_prices_source",
        "feature_snapshot_source",
        "bronze_stage_output",
        "parity_output",
        "manifest_output",
        "mlflow_experiment",
    ):
        assert name in variables
    assert "model_state_source" not in variables
    for script in (
        "run_databricks_research_pipeline.py",
        "run_databricks_gold_parity.py",
        "finalize_databricks_research_run.py",
        "track_databricks_pipeline_shadow.py",
        "track_model_v2_mlflow.py",
    ):
        assert (ROOT / "scripts" / script).is_file()

    script_text = [
        (ROOT / "scripts" / script).read_text(encoding="utf-8")
        for script in (
            "run_databricks_research_pipeline.py",
            "run_databricks_gold_parity.py",
            "finalize_databricks_research_run.py",
            "track_databricks_pipeline_shadow.py",
            "track_model_v2_mlflow.py",
        )
    ]
    assert all("raise SystemExit" not in text for text in script_text)


def test_ci_has_guarded_databricks_publish_after_local_validation():
    workflow = (ROOT / ".github/workflows/daily-run.yml").read_text(encoding="utf-8")

    assert "Validate Databricks Assets" in workflow
    assert "tests/test_databricks_assets.py" in workflow
    assert "Publish validated snapshot to Databricks" in workflow
    assert "databricks/setup-cli@main" in workflow
    assert "databricks fs cp data/raw/prices_daily.csv" in workflow
    assert "databricks fs cp reports/model_v2_state.json" not in workflow
    assert "model_state_source" not in workflow
    assert "Track Model V2 state in Databricks MLflow" not in workflow
    assert 'volume_base="/Volumes/workspace/idx_trading_lab"' in workflow
    assert 'dbfs_base="dbfs:${volume_base}"' in workflow
    assert "databricks bundle deploy" in workflow
    assert "EXECUTION_DISABLED" in workflow


def test_bundle_uses_synced_model_state_without_unity_catalog_volume():
    bundle = yaml.safe_load((ROOT / "databricks.yml").read_text(encoding="utf-8"))
    resources = yaml.safe_load((ROOT / "resources/idx_research_job.yml").read_text(encoding="utf-8"))

    assert "reports/model_v2_state.json" in bundle["sync"]["include"]
    assert "volumes" not in resources["resources"]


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
    assert "feature_snapshot_source" in runbook
    assert "bronze_stage_output" in runbook
    assert "parity_output" in runbook


def test_yaml_parser_is_declared_dependency():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")

    assert "PyYAML>=6.0" in requirements
