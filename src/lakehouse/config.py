from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from types import MappingProxyType
from typing import Mapping


_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_REQUIRED_SCHEMAS = frozenset({"bronze", "silver", "gold", "ml", "monitoring"})


def _safe_identifier(value: object, field: str) -> str:
    text = str(value or "")
    if not _IDENTIFIER.fullmatch(text):
        raise ValueError(f"Invalid Databricks identifier for {field}: {text!r}")
    return text


@dataclass(frozen=True)
class LakehouseConfig:
    version: str
    runtime_mode: str
    execution_disabled: bool
    catalog: str
    schemas: Mapping[str, str]
    tables: Mapping[str, Mapping[str, str]]
    feature_contract_version: str

    def table(self, layer: str, name: str) -> str:
        try:
            schema = self.schemas[layer]
            table = self.tables[layer][name]
        except KeyError as exc:
            raise KeyError(f"Unknown lakehouse table: {layer}.{name}") from exc
        return f"{self.catalog}.{schema}.{table}"


def load_lakehouse_config(path: str | Path = "config/databricks_lakehouse.json") -> LakehouseConfig:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    runtime_mode = str(payload.get("runtime_mode", ""))
    execution_disabled = payload.get("execution_disabled")
    if runtime_mode != "EXECUTION_DISABLED" or execution_disabled is not True:
        raise ValueError("Databricks runtime must remain EXECUTION_DISABLED")

    raw_schemas = payload.get("schemas")
    if not isinstance(raw_schemas, dict):
        raise ValueError("schemas must be an object")
    missing = sorted(_REQUIRED_SCHEMAS - set(raw_schemas))
    if missing:
        raise ValueError(f"Missing required schemas: {missing}")
    schemas = {
        _safe_identifier(layer, "schema key"): _safe_identifier(name, f"schemas.{layer}")
        for layer, name in raw_schemas.items()
    }

    raw_tables = payload.get("tables")
    if not isinstance(raw_tables, dict):
        raise ValueError("tables must be an object")
    table_layers: dict[str, Mapping[str, str]] = {}
    for layer in _REQUIRED_SCHEMAS:
        layer_tables = raw_tables.get(layer)
        if not isinstance(layer_tables, dict) or not layer_tables:
            raise ValueError(f"Missing table mappings for schema: {layer}")
        table_layers[layer] = MappingProxyType(
            {
                _safe_identifier(key, f"tables.{layer} key"): _safe_identifier(
                    value, f"tables.{layer}.{key}"
                )
                for key, value in layer_tables.items()
            }
        )

    return LakehouseConfig(
        version=str(payload.get("version", "")),
        runtime_mode=runtime_mode,
        execution_disabled=True,
        catalog=_safe_identifier(payload.get("catalog"), "catalog"),
        schemas=MappingProxyType(schemas),
        tables=MappingProxyType(table_layers),
        feature_contract_version=str(payload.get("feature_contract_version", "")),
    )
