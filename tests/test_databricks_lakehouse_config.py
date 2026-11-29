from __future__ import annotations

import json

import pytest

from src.lakehouse.config import load_lakehouse_config


def _payload() -> dict[str, object]:
    return {
        "version": "1.0",
        "runtime_mode": "EXECUTION_DISABLED",
        "catalog": "workspace",
        "schemas": {
            "bronze": "idx_trading_lab_bronze",
            "silver": "idx_trading_lab_silver",
            "gold": "idx_trading_lab_gold",
            "ml": "idx_trading_lab_ml",
            "monitoring": "idx_trading_lab_monitoring",
        },
        "tables": {
            "bronze": {"daily_prices_raw": "daily_prices_raw"},
            "silver": {"daily_prices_validated": "daily_prices_validated"},
            "gold": {"features_daily": "features_daily"},
            "ml": {"feature_metadata": "feature_metadata"},
            "monitoring": {"pipeline_runs": "pipeline_runs"},
        },
        "feature_contract_version": "eod-technical-v1",
        "execution_disabled": True,
    }


def _write(tmp_path, payload: dict[str, object]):
    path = tmp_path / "lakehouse.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_loads_safe_lakehouse_config_and_resolves_qualified_table(tmp_path):
    config = load_lakehouse_config(_write(tmp_path, _payload()))

    assert config.runtime_mode == "EXECUTION_DISABLED"
    assert config.execution_disabled is True
    assert config.table("gold", "features_daily") == "workspace.idx_trading_lab_gold.features_daily"


def test_rejects_invalid_databricks_identifier(tmp_path):
    payload = _payload()
    payload["catalog"] = "idx-trading-lab"

    with pytest.raises(ValueError, match="identifier"):
        load_lakehouse_config(_write(tmp_path, payload))


def test_rejects_missing_required_schema(tmp_path):
    payload = _payload()
    del payload["schemas"]["monitoring"]

    with pytest.raises(ValueError, match="Missing required schemas"):
        load_lakehouse_config(_write(tmp_path, payload))


@pytest.mark.parametrize(
    ("field", "value"),
    [("execution_disabled", False), ("runtime_mode", "FINAL_EXECUTION")],
)
def test_rejects_any_execution_enabled_configuration(tmp_path, field, value):
    payload = _payload()
    payload[field] = value

    with pytest.raises(ValueError, match="EXECUTION_DISABLED"):
        load_lakehouse_config(_write(tmp_path, payload))
