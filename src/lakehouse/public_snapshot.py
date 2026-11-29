from __future__ import annotations

from collections.abc import Mapping
import re
from typing import Any


_SENSITIVE_KEY_PARTS = ("token", "password", "secret", "credential", "authorization")
_WINDOWS_ABSOLUTE = re.compile(r"^[A-Za-z]:[\\/]")


def _private_absolute_path(value: object) -> bool:
    if not isinstance(value, str):
        return False
    normalized = value.replace("\\", "/")
    return bool(_WINDOWS_ABSOLUTE.match(value)) or normalized.startswith(
        ("/Users/", "/home/", "/root/", "/tmp/")
    )


def _sanitize(value: Any) -> Any:
    if isinstance(value, Mapping):
        output: dict[str, Any] = {}
        for raw_key, nested in value.items():
            key = str(raw_key)
            lowered = key.lower()
            if any(part in lowered for part in _SENSITIVE_KEY_PARTS):
                continue
            if (lowered == "path" or lowered.endswith("_path")) and _private_absolute_path(nested):
                continue
            output[key] = _sanitize(nested)
        return output
    if isinstance(value, list):
        return [_sanitize(item) for item in value]
    if isinstance(value, tuple):
        return [_sanitize(item) for item in value]
    return value


def sanitize_public_snapshot(payload: Mapping[str, object]) -> dict[str, object]:
    safety = payload.get("safety")
    if not isinstance(safety, Mapping):
        raise ValueError("Databricks snapshot violates the research-only safety contract")
    if safety.get("execution_disabled") is not True:
        raise ValueError("Databricks snapshot violates the research-only safety contract")
    if safety.get("broker_orders_submitted") is not False:
        raise ValueError("Databricks snapshot violates the research-only safety contract")
    if payload.get("runtime_mode", "EXECUTION_DISABLED") != "EXECUTION_DISABLED":
        raise ValueError("Databricks snapshot violates the research-only safety contract")
    return _sanitize(payload)
