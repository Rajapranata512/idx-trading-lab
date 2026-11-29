"""Analytical warehouse adapters for reproducible research data."""

from src.warehouse.duckdb_store import build_duckdb_warehouse

__all__ = ["build_duckdb_warehouse"]
