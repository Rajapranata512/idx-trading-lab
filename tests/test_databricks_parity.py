from __future__ import annotations

import pandas as pd
import pytest

from src.features.store import feature_store_contract
from src.lakehouse.parity import compare_feature_snapshots


def _frame(values=(1.0, 2.0)):
    return pd.DataFrame(
        {
            "ticker": ["BBCA", "BMRI"],
            "date": ["2026-11-27", "2026-11-27"],
            "ret_1d": list(values),
            "rsi_14": [55.0, 60.0],
        }
    )


def test_exact_feature_snapshot_parity_passes():
    report = compare_feature_snapshots(_frame(), _frame(), tolerance=1e-9)

    assert report["status"] == "pass"
    assert report["reference_rows"] == 2
    assert report["candidate_rows"] == 2
    assert report["value_mismatch_count"] == 0


def test_numeric_values_within_tolerance_pass():
    report = compare_feature_snapshots(_frame(), _frame((1.00001, 2.0)), tolerance=0.001)

    assert report["status"] == "pass"


def test_missing_entity_time_key_fails_parity():
    candidate = _frame().iloc[:1].copy()

    report = compare_feature_snapshots(_frame(), candidate, tolerance=1e-9)

    assert report["status"] == "fail"
    assert report["missing_in_candidate"] == 1
    assert report["missing_in_reference"] == 0


def test_duplicate_entity_time_keys_raise_fail_closed_error():
    duplicate = pd.concat([_frame(), _frame().iloc[:1]], ignore_index=True)

    with pytest.raises(ValueError, match="duplicate entity-time keys"):
        compare_feature_snapshots(_frame(), duplicate, tolerance=1e-9)


def test_schema_and_value_mismatch_are_machine_readable():
    schema_candidate = _frame().drop(columns=["rsi_14"])
    schema_report = compare_feature_snapshots(_frame(), schema_candidate, tolerance=1e-9)
    value_report = compare_feature_snapshots(_frame(), _frame((1.5, 2.0)), tolerance=1e-9)

    assert schema_report["status"] == "fail"
    assert schema_report["missing_candidate_columns"] == ["rsi_14"]
    assert value_report["status"] == "fail"
    assert value_report["value_mismatch_count"] == 1
    assert value_report["value_mismatches"][0]["column"] == "ret_1d"


def test_feature_store_contract_exposes_version_columns_and_entity_keys():
    contract = feature_store_contract()

    assert contract["contract_version"] == "eod-technical-v1"
    assert contract["entity_keys"] == ["ticker", "date"]
    assert "ret_1d" in contract["feature_columns"]
