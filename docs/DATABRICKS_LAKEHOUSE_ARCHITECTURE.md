# Databricks Lakehouse Target Architecture

Status: target architecture; implementation and workspace deployment require independent verification.

## Objective

IDX Trading Lab will use Databricks as its target data and ML platform while retaining the local DuckDB pipeline as a reproducible fallback and parity oracle. Databricks adoption does not authorize broker execution, model promotion, universe promotion, or weaker evidence gates.

Databricks Free Edition maps these layers to project-prefixed schemas inside the
managed `workspace` catalog (`idx_trading_lab_bronze`, `idx_trading_lab_silver`,
`idx_trading_lab_gold`, `idx_trading_lab_ml`, and `idx_trading_lab_monitoring`).
This preserves project isolation while using the account's Default Storage.

## Non-Negotiable Safety Contract

- Runtime mode remains `EXECUTION_DISABLED` by default.
- Databricks jobs may ingest, validate, transform, train shadow candidates, evaluate, and publish research metadata only.
- No notebook, job, SQL statement, model registry operation, or dashboard may submit a broker order.
- OpenFIGI identities remain candidates until price, liquidity, listing, corporate-action, event-risk, and point-in-time checks pass.
- Model registration is metadata-only. Promotion requires the existing holdout, walk-forward, calibration, risk, paper/live reconciliation, and human authorization gates.
- Missing or invalid evidence produces a blocked result; it never triggers an optimistic fallback.

## Target Data Model

Catalog: `idx_trading_lab`

Schemas:

- `bronze`: immutable provider payloads and ingestion metadata.
- `silver`: validated prices, point-in-time membership, event risk, and reconciliation results.
- `gold`: feature vectors, shadow signal candidates, research decisions, and aggregate reports.
- `ml`: feature metadata, experiment references, registered candidate metadata, and promotion evidence.
- `monitoring`: pipeline runs, data quality, feature drift, model drift, and public snapshot metadata.

Initial Delta tables:

- `bronze.daily_prices_raw`
- `bronze.provider_runs`
- `silver.daily_prices_validated`
- `silver.universe_membership_history`
- `silver.event_risk_blacklist`
- `gold.features_daily`
- `gold.signal_candidates`
- `gold.execution_plan_shadow`
- `monitoring.data_quality_metrics`
- `monitoring.feature_drift_metrics`
- `monitoring.pipeline_runs`

Every mutable derived table must expose a run identifier and UTC build timestamp. Source tables additionally retain provider, source timestamp, source path or URI, and content hash when available.

## Pipeline

```text
ingest raw data
  -> validate and reconcile
  -> apply point-in-time universe and event-risk gates
  -> build features
  -> run shadow models
  -> apply existing risk and promotion gates
  -> compute data/model drift
  -> export research-only website snapshot
```

The Databricks workflow must stop on failed validation. Retry behavior must not duplicate entity-date rows or overwrite immutable raw evidence.

## ML Lifecycle

- MLflow experiment: `idx-trading-lab-model-v2`.
- T1 and Swing are separate runs and candidate lifecycles.
- All runs receive `execution_disabled=true` and `promotion_state=shadow` tags.
- Registry versions are candidates only and cannot change the active promotion state.
- Feature Store rows use `(ticker, date)` as the entity-time key and preserve contract version `eod-technical-v1` until a separately reviewed migration changes it.

## Website Boundary

The public website remains static and read-only. Databricks writes a bounded monitoring snapshot that the existing export process converts to `web/public_monitoring.json`. The public artifact must exclude credentials, private paths, raw licensed archives, and model binaries.

## Local Parity Contract

DuckDB remains the local reference implementation during migration. For the same frozen input snapshot, Databricks and DuckDB must agree on:

- accepted and rejected entity-date keys;
- feature contract and feature values within documented numeric tolerance;
- row counts and duplicate counts;
- gate status and research/shadow runtime state;
- monitoring summary fields consumed by the website.

Databricks becomes the primary analytical backend only after parity evidence is machine-readable and passing. Local fallback remains supported for development and incident recovery.

## Delivery Milestones

1. Repository contract and deterministic deployment plan.
2. Bronze/Silver Delta ingestion with fail-closed validation.
3. Gold feature store with DuckDB parity checks.
4. Databricks Job orchestration and monitoring tables.
5. MLflow experiment and candidate registry integration.
6. Website observability snapshot sourced from Databricks.
7. Workspace deployment and controlled shadow runs.
8. Primary-backend cutover only after parity and operational evidence pass.

## Acceptance Gates

- Focused and full repository tests pass.
- Databricks configuration parses without secrets.
- Generated SQL and job definitions are deterministic and safety-tagged.
- A workspace dry run creates no broker side effects and no promotion override.
- Delta key uniqueness, schema, freshness, and point-in-time validations pass.
- DuckDB/Databricks parity report passes for a frozen dataset.
- The website snapshot renders while preserving `EXECUTION_DISABLED`.
- Deployment state is reported separately as local, committed, pushed, workspace-deployed, and scheduled.

