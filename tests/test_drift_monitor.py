from __future__ import annotations

import duckdb
import pandas as pd

from src.monitoring.drift import assess_feature_drift, assess_model_drift, monitor_feature_drift


def test_assess_feature_drift_is_advisory_and_flags_shifted_feature():
    reference = pd.DataFrame({"ret_1d": [0.0, 0.01, 0.02, 0.01], "ma_20": [10, 10, 11, 10]})
    current = pd.DataFrame({"ret_1d": [0.30, 0.40, 0.35, 0.50], "ma_20": [10, 10, 11, 10]})

    result = assess_feature_drift(reference, current, ["ret_1d", "ma_20"])

    assert result["advisory_only"] is True
    assert result["status"] == "drift_detected"
    assert result["features"]["ret_1d"]["status"] == "drift_detected"
    assert result["execution_disabled"] is True


def test_monitor_feature_drift_uses_point_in_time_windows(tmp_path):
    warehouse = tmp_path / "warehouse.duckdb"
    with duckdb.connect(str(warehouse)) as connection:
        connection.execute(
            "CREATE TABLE feature_store AS SELECT * FROM (VALUES "
            "('2026-01-01'::DATE, 'BBCA', 0.0), "
            "('2026-01-02'::DATE, 'BBCA', 0.01), "
            "('2026-02-01'::DATE, 'BBCA', 0.4), "
            "('2026-02-02'::DATE, 'BBCA', 0.5)"
            ") AS t(date, ticker, ret_1d)"
        )

    result = monitor_feature_drift(
        warehouse,
        reference_start="2026-01-01",
        reference_end="2026-01-31",
        current_start="2026-02-01",
        current_end="2026-02-28",
        feature_columns=["ret_1d"],
    )

    assert result["reference_rows"] == 2
    assert result["current_rows"] == 2
    assert result["status"] == "drift_detected"


def test_assess_model_drift_flags_performance_regression_advisory_only():
    reference = pd.DataFrame({"prediction": [1, 1, 0, 0], "label": [1, 1, 0, 0]})
    current = pd.DataFrame({"prediction": [1, 1, 1, 1], "label": [0, 0, 1, 0]})

    result = assess_model_drift(reference, current)

    assert result["status"] == "drift_detected"
    assert result["reference_accuracy"] == 1.0
    assert result["current_accuracy"] == 0.25
    assert result["advisory_only"] is True
    assert result["execution_disabled"] is True
