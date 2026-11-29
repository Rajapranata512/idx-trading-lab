from __future__ import annotations

from pathlib import Path
from typing import Iterable

import duckdb
import numpy as np
import pandas as pd


def _numeric(values: pd.Series) -> np.ndarray:
    return pd.to_numeric(values, errors="coerce").dropna().to_numpy(dtype=float)


def _ks_statistic(reference: np.ndarray, current: np.ndarray) -> float:
    pooled = np.sort(np.unique(np.concatenate([reference, current])))
    reference_cdf = np.searchsorted(np.sort(reference), pooled, side="right") / len(reference)
    current_cdf = np.searchsorted(np.sort(current), pooled, side="right") / len(current)
    return float(np.max(np.abs(reference_cdf - current_cdf)))


def _psi(reference: np.ndarray, current: np.ndarray, bins: int) -> float:
    if np.all(reference == reference[0]) and np.all(current == current[0]):
        return 0.0 if reference[0] == current[0] else float("inf")
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    if len(edges) < 2:
        return 0.0 if np.isclose(np.mean(reference), np.mean(current)) else float("inf")
    edges[0] = -np.inf
    edges[-1] = np.inf
    expected = np.histogram(reference, bins=edges)[0].astype(float)
    actual = np.histogram(current, bins=edges)[0].astype(float)
    expected = np.clip(expected / len(reference), 1e-6, None)
    actual = np.clip(actual / len(current), 1e-6, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


def assess_feature_drift(
    reference: pd.DataFrame,
    current: pd.DataFrame,
    feature_columns: Iterable[str],
    *,
    psi_threshold: float = 0.2,
    ks_threshold: float = 0.1,
    bins: int = 10,
) -> dict[str, object]:
    """Compare two feature windows; result is advisory and never a promotion gate."""
    results: dict[str, dict[str, object]] = {}
    for feature in feature_columns:
        reference_values = _numeric(reference[feature])
        current_values = _numeric(current[feature])
        if len(reference_values) < 2 or len(current_values) < 2:
            results[feature] = {"status": "insufficient_data", "reference_count": len(reference_values), "current_count": len(current_values)}
            continue
        psi = _psi(reference_values, current_values, bins)
        ks = _ks_statistic(reference_values, current_values)
        drifted = psi >= psi_threshold or ks >= ks_threshold
        results[feature] = {
            "status": "drift_detected" if drifted else "stable",
            "psi": psi,
            "ks_statistic": ks,
            "reference_count": len(reference_values),
            "current_count": len(current_values),
        }
    status = "drift_detected" if any(item["status"] == "drift_detected" for item in results.values()) else "stable"
    return {
        "status": status,
        "advisory_only": True,
        "execution_disabled": True,
        "psi_threshold": psi_threshold,
        "ks_threshold": ks_threshold,
        "features": results,
    }


def assess_model_drift(
    reference: pd.DataFrame,
    current: pd.DataFrame,
    *,
    prediction_column: str = "prediction",
    label_column: str = "label",
    positive_rate_threshold: float = 0.1,
    performance_drop_threshold: float = 0.1,
) -> dict[str, object]:
    """Compare labeled model windows without making a promotion decision."""
    required = {prediction_column, label_column}
    if not required.issubset(reference.columns) or not required.issubset(current.columns):
        return {
            "status": "insufficient_data",
            "reason": "prediction_and_label_columns_required",
            "advisory_only": True,
            "execution_disabled": True,
        }
    reference_frame = reference[[prediction_column, label_column]].dropna()
    current_frame = current[[prediction_column, label_column]].dropna()
    if len(reference_frame) < 2 or len(current_frame) < 2:
        return {
            "status": "insufficient_data",
            "reason": "at_least_two_labeled_rows_per_window_required",
            "advisory_only": True,
            "execution_disabled": True,
        }
    reference_prediction = pd.to_numeric(reference_frame[prediction_column]).round().astype(int)
    current_prediction = pd.to_numeric(current_frame[prediction_column]).round().astype(int)
    reference_label = pd.to_numeric(reference_frame[label_column]).round().astype(int)
    current_label = pd.to_numeric(current_frame[label_column]).round().astype(int)
    reference_accuracy = float((reference_prediction == reference_label).mean())
    current_accuracy = float((current_prediction == current_label).mean())
    reference_positive_rate = float(reference_prediction.mean())
    current_positive_rate = float(current_prediction.mean())
    accuracy_delta = current_accuracy - reference_accuracy
    positive_rate_delta = current_positive_rate - reference_positive_rate
    drifted = (
        abs(positive_rate_delta) >= positive_rate_threshold
        or accuracy_delta <= -performance_drop_threshold
    )
    return {
        "status": "drift_detected" if drifted else "stable",
        "reference_accuracy": reference_accuracy,
        "current_accuracy": current_accuracy,
        "accuracy_delta": accuracy_delta,
        "reference_positive_rate": reference_positive_rate,
        "current_positive_rate": current_positive_rate,
        "positive_rate_delta": positive_rate_delta,
        "advisory_only": True,
        "execution_disabled": True,
    }


def _quote_identifier(value: str) -> str:
    if not value or any(not (character.isalnum() or character == "_") for character in value):
        raise ValueError(f"Invalid feature identifier: {value!r}")
    return f'"{value}"'


def monitor_feature_drift(
    warehouse_path: str | Path,
    *,
    reference_start: str,
    reference_end: str,
    current_start: str,
    current_end: str,
    feature_columns: Iterable[str],
    store_table: str = "feature_store",
) -> dict[str, object]:
    selected = list(feature_columns)
    projection = ", ".join([_quote_identifier("date"), *[_quote_identifier(item) for item in selected]])
    table = _quote_identifier(store_table)
    with duckdb.connect(str(warehouse_path), read_only=True) as connection:
        reference = connection.execute(
            f"SELECT {projection} FROM {table} WHERE date >= ? AND date <= ?",
            [reference_start, reference_end],
        ).fetchdf()
        current = connection.execute(
            f"SELECT {projection} FROM {table} WHERE date >= ? AND date <= ?",
            [current_start, current_end],
        ).fetchdf()
    result = assess_feature_drift(reference, current, selected)
    result.update(
        {
            "reference_window": [reference_start, reference_end],
            "current_window": [current_start, current_end],
            "reference_rows": len(reference),
            "current_rows": len(current),
        }
    )
    return result
