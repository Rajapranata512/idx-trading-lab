from __future__ import annotations

import json

import pytest

from scripts.export_web_monitoring import export_web_monitoring
from src.lakehouse.public_snapshot import sanitize_public_snapshot


def _payload():
    return {
        "runtime_mode": "EXECUTION_DISABLED",
        "catalog": {"dataset_count": 6, "lineage": [["prices", "features"]]},
        "feature_drift": {"status": "pass"},
        "model_drift": {"status": "not_run"},
        "workspace_token": "secret-value",
        "artifact_path": "C:\\Users\\ACER\\private\\model.pkl",
        "nested": {"password": "hidden", "relative_path": "reports/parity.json"},
        "safety": {
            "execution_disabled": True,
            "broker_orders_submitted": False,
            "promotion_override": False,
        },
    }


def test_sanitizer_removes_credentials_and_private_absolute_paths():
    result = sanitize_public_snapshot(_payload())

    serialized = json.dumps(result)
    assert "secret-value" not in serialized
    assert "hidden" not in serialized
    assert "C:\\\\Users" not in serialized
    assert result["nested"]["relative_path"] == "reports/parity.json"
    assert result["catalog"]["lineage"] == [["prices", "features"]]
    assert result["feature_drift"]["status"] == "pass"


@pytest.mark.parametrize(
    "safety",
    [
        {"execution_disabled": False, "broker_orders_submitted": False},
        {"execution_disabled": True, "broker_orders_submitted": True},
    ],
)
def test_sanitizer_rejects_execution_enabled_payloads(safety):
    payload = _payload()
    payload["safety"] = safety

    with pytest.raises(ValueError, match="research-only safety contract"):
        sanitize_public_snapshot(payload)


def test_exporter_can_publish_sanitized_databricks_snapshot(tmp_path):
    source = tmp_path / "databricks_snapshot.json"
    source.write_text(json.dumps(_payload()), encoding="utf-8")

    output = export_web_monitoring(tmp_path, databricks_snapshot_path=source)
    result = json.loads(output.read_text(encoding="utf-8"))

    assert result["source_backend"] == "databricks"
    assert result["safety"]["execution_disabled"] is True
    assert "workspace_token" not in result
