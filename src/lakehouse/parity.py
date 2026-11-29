from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


ENTITY_KEYS = ("ticker", "date")
MAX_MISMATCH_DETAILS = 100


def _normalize(frame: pd.DataFrame, label: str) -> pd.DataFrame:
    missing_keys = sorted(set(ENTITY_KEYS) - set(frame.columns))
    if missing_keys:
        raise ValueError(f"{label} missing entity-time columns: {missing_keys}")
    normalized = frame.copy()
    normalized["ticker"] = normalized["ticker"].astype(str)
    normalized["date"] = pd.to_datetime(normalized["date"], errors="raise").dt.strftime("%Y-%m-%d")
    duplicate_count = int(normalized.duplicated(list(ENTITY_KEYS), keep=False).sum())
    if duplicate_count:
        raise ValueError(f"{label} has duplicate entity-time keys: {duplicate_count}")
    return normalized


def compare_feature_snapshots(
    local_frame: pd.DataFrame,
    remote_frame: pd.DataFrame,
    *,
    tolerance: float,
) -> dict[str, Any]:
    if tolerance < 0:
        raise ValueError("tolerance must be non-negative")
    reference = _normalize(local_frame, "reference")
    candidate = _normalize(remote_frame, "candidate")
    reference_features = set(reference.columns) - set(ENTITY_KEYS)
    candidate_features = set(candidate.columns) - set(ENTITY_KEYS)
    missing_candidate_columns = sorted(reference_features - candidate_features)
    extra_candidate_columns = sorted(candidate_features - reference_features)

    common_features = sorted(reference_features & candidate_features)
    merged = reference.merge(
        candidate,
        on=list(ENTITY_KEYS),
        how="outer",
        suffixes=("_reference", "_candidate"),
        indicator=True,
    )
    missing_in_candidate = int((merged["_merge"] == "left_only").sum())
    missing_in_reference = int((merged["_merge"] == "right_only").sum())
    common = merged.loc[merged["_merge"] == "both"]

    mismatches: list[dict[str, object]] = []
    mismatch_count = 0
    for column in common_features:
        left = common[f"{column}_reference"]
        right = common[f"{column}_candidate"]
        if pd.api.types.is_numeric_dtype(left) and pd.api.types.is_numeric_dtype(right):
            equal = np.isclose(
                left.to_numpy(dtype=float),
                right.to_numpy(dtype=float),
                rtol=0.0,
                atol=tolerance,
                equal_nan=True,
            )
        else:
            equal = (left.eq(right) | (left.isna() & right.isna())).to_numpy()
        bad_positions = np.flatnonzero(~equal)
        mismatch_count += int(len(bad_positions))
        for position in bad_positions:
            if len(mismatches) >= MAX_MISMATCH_DETAILS:
                break
            row = common.iloc[int(position)]
            mismatches.append(
                {
                    "ticker": row["ticker"],
                    "date": row["date"],
                    "column": column,
                    "reference": row[f"{column}_reference"],
                    "candidate": row[f"{column}_candidate"],
                }
            )

    passed = not any(
        (
            missing_candidate_columns,
            extra_candidate_columns,
            missing_in_candidate,
            missing_in_reference,
            mismatch_count,
        )
    )
    return {
        "status": "pass" if passed else "fail",
        "tolerance": float(tolerance),
        "reference_rows": int(len(reference)),
        "candidate_rows": int(len(candidate)),
        "missing_candidate_columns": missing_candidate_columns,
        "extra_candidate_columns": extra_candidate_columns,
        "missing_in_candidate": missing_in_candidate,
        "missing_in_reference": missing_in_reference,
        "value_mismatch_count": mismatch_count,
        "value_mismatches": mismatches,
    }
