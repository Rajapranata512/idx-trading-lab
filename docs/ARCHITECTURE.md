# IDX Trading Lab Architecture

## Platform view

```mermaid
flowchart TB
  R[Official IDX references and market providers] --> I[Ingestion]
  I --> Q[Data quality validation]
  Q --> U[Point-in-time universe gate]
  U --> F[Feature engineering]
  F --> S[Point-in-time feature store]
  S --> M[Scoring and Model V2 shadow]
  S --> V[PSI/KS drift monitor]
  M --> L[MLflow experiment and registry metadata]
  M --> B[Backtest, regime, risk and promotion gates]
  B --> O[Reports and signal snapshots]
  O --> X[Static export]
  X --> D[Research-only dashboard]
  B --> N[Optional notification]
  K[EXECUTION_DISABLED] -.-> B
  V -. advisory only .-> B
  L -. no promotion override .-> B
```

## Current and target responsibilities

- Current pipeline orchestration is the CLI workflow `python -m src.cli run-daily`.
- The data catalog and lineage contract live in `config/data_catalog.json`.
- The analytical warehouse target is DuckDB first, with PostgreSQL as a later multi-user deployment option.
- The current warehouse build is reproducible with `python scripts/build_duckdb_warehouse.py`; it materializes cataloged inputs and records dataset status plus lineage in `warehouse_catalog` and `warehouse_lineage`.
- The point-in-time feature store is reproducible with `python scripts/build_feature_store.py`; it materializes only `DERIVED_FEATURE_COLUMNS`, enforces one row per `ticker/date`, and supports lookup at or before an as-of date.
- The research foundation orchestration is `python scripts/run_research_pipeline.py`; it runs warehouse then feature store in order and writes a machine-readable manifest with safety state.
- MLflow tracking is an optional adapter in `src/model_tracking/mlflow_tracker.py`; it records experiment metadata and registry versions with `execution_disabled=true` and `promotion_state=shadow` tags.
- Existing Model V2 state reports can be tracked per mode with `python scripts/track_model_v2_mlflow.py`; this records evidence and does not alter the promotion state file.
- Drift monitoring is advisory in `src/monitoring/drift.py`; PSI/KS feature drift and labeled model-performance drift are reported but cannot promote a model, weaken a gate, or activate execution.
- MLflow should track experiments and model artifacts without changing the live promotion gates.
- Drift monitoring must be advisory until its thresholds are reviewed; it must not weaken freshness, risk, or execution controls.

## Non-negotiable controls

1. `EXECUTION_DISABLED` remains the default.
2. No signal quantity target may override quality or risk gates.
3. OpenFIGI candidates remain separate from the active universe.
4. Every published dashboard snapshot must be traceable to a source/config revision and run log.
