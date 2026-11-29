# Feature Store Contract

The local feature store is a research artifact, not an execution service. It is
built from the DuckDB `features` table and follows the `eod-technical-v1`
contract in `src/features/contract.py`.

```text
data/processed/features.parquet
          |
          v
DuckDB: features
          |
          | validate ticker/date uniqueness
          | select DERIVED_FEATURE_COLUMNS only
          v
DuckDB: feature_store + feature_store_metadata
```

Build it after the warehouse:

```powershell
python scripts/build_duckdb_warehouse.py
python scripts/build_feature_store.py
```

Or run both ordered foundation stages and write a manifest:

```powershell
python scripts/run_research_pipeline.py
```

The lookup contract is point-in-time: `get_feature_vector(warehouse, ticker,
as_of)` returns the latest feature row whose date is less than or equal to the
requested date. It never looks forward. Missing entities return `None`.

The store does not promote models, publish signals, activate broker execution,
or change any risk gate. `EXECUTION_DISABLED` remains the runtime default.
