# Databricks Lakehouse Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a tested, deployable Databricks Lakehouse backend for IDX Trading Lab while preserving DuckDB parity and the `EXECUTION_DISABLED` safety contract.

**Architecture:** Add a backend-neutral lakehouse contract and Spark/Delta adapter beside the existing DuckDB implementation. Package Databricks Asset Bundle resources for Bronze/Silver/Gold, monitoring, and MLflow shadow jobs; keep the website behind a bounded static snapshot and require machine-readable parity before any backend cutover.

**Tech Stack:** Python 3.11, PySpark/Delta Lake in Databricks, DuckDB parity reference, MLflow, Databricks Asset Bundles YAML, pytest.

**Spec:** `docs/DATABRICKS_LAKEHOUSE_ARCHITECTURE.md`

## Global Constraints

- `EXECUTION_DISABLED` remains the default and cannot be overridden by Databricks configuration.
- No broker, Telegram, rollout, model promotion, universe promotion, or external message side effect is introduced.
- No secret, token, workspace credential, licensed archive, or model binary is committed.
- DuckDB remains the parity oracle and local fallback during migration.
- OpenFIGI candidates and point-in-time membership gates retain their existing fail-closed behavior.
- The public website receives only a bounded, sanitized monitoring snapshot.

## Review Focus

- Configuration attempts to set execution enabled must fail validation; covered in Task 1.
- Duplicate `(ticker, date)` Delta rows must block Silver/Gold publication; covered in Task 2.
- Missing required source or feature columns must fail closed; covered in Tasks 2 and 3.
- Partial job failures must emit a blocked/failed run record without publishing a success snapshot; covered in Task 4.
- Registry calls must never alter promotion state or active model aliases; covered in Task 5.

---

### Task 1: Lakehouse Configuration and Deployment Plan

**Files:**
- Create: `config/databricks_lakehouse.json`
- Create: `src/lakehouse/__init__.py`
- Create: `src/lakehouse/config.py`
- Create: `tests/test_databricks_lakehouse_config.py`
- Modify: `config/data_catalog.json`

**Interfaces:**
- Produces: `load_lakehouse_config(path: str | Path) -> LakehouseConfig` and `LakehouseConfig.table(layer: str, name: str) -> str`.
- Produces: deterministic catalog/schema/table names consumed by Tasks 2-6.

- [ ] Write tests for valid defaults, invalid identifiers, missing schemas, and any execution-enabled value.
- [ ] Run `python -m pytest tests/test_databricks_lakehouse_config.py -q` and verify RED because the module does not exist.
- [ ] Implement immutable configuration models and strict JSON loading without adding a new YAML dependency.
- [ ] Add Databricks targets to the data catalog without replacing local paths.
- [ ] Run the focused test and full `python -m pytest -q` to GREEN.
- [ ] Commit `feat: add databricks lakehouse contract`.

### Task 2: Bronze and Silver Delta Adapter

**Files:**
- Create: `src/lakehouse/delta_pipeline.py`
- Create: `tests/test_databricks_delta_pipeline.py`

**Interfaces:**
- Consumes: `LakehouseConfig` from Task 1.
- Produces: `build_bronze_silver_plan(config, source_paths) -> DeltaPipelinePlan` and `execute_bronze_silver_plan(spark, plan) -> dict[str, object]`.

- [ ] Write tests for deterministic stage order, required metadata, duplicate-key blocking, missing-column blocking, and no execution side effect.
- [ ] Run the focused test and verify RED.
- [ ] Implement a pure plan builder plus an injected Spark executor; avoid importing PySpark at local module import time.
- [ ] Ensure raw ingestion is append-only and validated Silver publication is atomic per run identifier.
- [ ] Run focused and full tests to GREEN.
- [ ] Commit `feat: add bronze silver delta pipeline`.

### Task 3: Gold Feature Store and Parity Evidence

**Files:**
- Create: `src/lakehouse/parity.py`
- Create: `tests/test_databricks_parity.py`
- Modify: `src/features/store.py`

**Interfaces:**
- Consumes: Task 1 table names and existing `FEATURE_CONTRACT_VERSION`/`DERIVED_FEATURE_COLUMNS`.
- Produces: `compare_feature_snapshots(local_frame, remote_frame, *, tolerance: float) -> dict[str, object]`.

- [ ] Write tests for exact parity, numeric tolerance, missing keys, duplicate keys, schema mismatch, and value mismatch.
- [ ] Run the focused test and verify RED.
- [ ] Implement normalized entity-time comparison and machine-readable mismatch summaries.
- [ ] Expose the existing feature-store contract without changing local DuckDB behavior.
- [ ] Run focused and full tests to GREEN.
- [ ] Commit `feat: add lakehouse feature parity gate`.

### Task 4: Databricks Workflow and Run Manifest

**Files:**
- Create: `databricks.yml`
- Create: `resources/idx_research_job.yml`
- Create: `scripts/run_databricks_research_pipeline.py`
- Create: `src/lakehouse/manifest.py`
- Create: `tests/test_databricks_manifest.py`

**Interfaces:**
- Consumes: Tasks 1-3 plan and parity outputs.
- Produces: `build_run_manifest(stages, parity, *, run_id, started_at, finished_at) -> dict[str, object]`.

- [ ] Write tests for success, blocked validation, failed stage, failed parity, and immutable safety fields.
- [ ] Run the focused test and verify RED.
- [ ] Implement fail-closed manifest generation and a Databricks runtime entrypoint.
- [ ] Add Asset Bundle job stages for Bronze/Silver, Gold/parity, monitoring, and MLflow with no schedule enabled by default.
- [ ] Parse JSON and YAML assets in tests or CI and run focused/full tests to GREEN.
- [ ] Commit `feat: orchestrate databricks research workflow`.

### Task 5: MLflow Shadow Registry Guard

**Files:**
- Modify: `src/model_tracking/mlflow_tracker.py`
- Create: `tests/test_databricks_mlflow_guard.py`

**Interfaces:**
- Consumes: existing shadow metrics and artifacts.
- Produces: `track_databricks_shadow_run(...) -> dict[str, str]` with immutable safety tags and no alias/stage transition.

- [ ] Write tests proving safety tags cannot be overridden and no promotion/alias API is called.
- [ ] Run the focused test and verify RED.
- [ ] Implement Databricks-aware tracking URI/experiment selection through injected MLflow while retaining local behavior.
- [ ] Run focused and full tests to GREEN.
- [ ] Commit `feat: guard databricks mlflow shadow runs`.

### Task 6: Website Monitoring Source and Sanitization

**Files:**
- Modify: `scripts/export_web_monitoring.py`
- Create: `src/lakehouse/public_snapshot.py`
- Modify: `tests/test_web_monitoring_export.py`
- Create: `tests/test_databricks_public_snapshot.py`

**Interfaces:**
- Consumes: Task 4 run manifest and monitoring table export.
- Produces: `sanitize_public_snapshot(payload: Mapping[str, object]) -> dict[str, object]`.

- [ ] Write tests that remove credentials/private paths, preserve catalog/lineage/drift/safety, and reject execution-enabled payloads.
- [ ] Run focused tests and verify RED.
- [ ] Add optional Databricks snapshot input while retaining DuckDB as default/fallback.
- [ ] Run focused, JavaScript, and full Python tests to GREEN.
- [ ] Commit `feat: publish databricks observability snapshot`.

### Task 7: CI, Documentation, and PRD Target State

**Files:**
- Modify: `.github/workflows/daily-run.yml`
- Modify: `PRD.md`
- Modify: `README.md`
- Create: `docs/DATABRICKS_DEPLOYMENT.md`
- Create: `tests/test_databricks_assets.py`

**Interfaces:**
- Consumes: all repository assets from Tasks 1-6.
- Produces: validated deployment instructions and CI asset checks; deployment remains opt-in until workspace credentials and parity evidence exist.

- [ ] Write tests that parse bundle/config assets and assert no secret values or enabled execution state.
- [ ] Run the focused test and verify RED where assets are not yet wired.
- [ ] Document local validation, workspace authentication, dry run, deploy, run, rollback, and state reporting.
- [ ] Add non-secret CI validation; do not add workspace deployment credentials or an automatic production schedule.
- [ ] Update PRD target architecture and retain its single current next action.
- [ ] Run focused tests, `python -m pytest -q`, JSON parsing, YAML parsing, and `git diff --check`.
- [ ] Commit `docs: define databricks lakehouse delivery`.

### Task 8: Workspace Dry Run and Deployment Evidence

**Files:**
- Create after execution: `reports/databricks_deployment_state.json`
- Create after execution: `reports/databricks_parity_report.json`

**Interfaces:**
- Consumes: the reviewed Asset Bundle and an authenticated Databricks CLI/API session.
- Produces: machine-readable validation, deployment, run, and parity evidence without secrets.

- [ ] Validate the bundle against the authenticated workspace.
- [ ] Deploy only the research/shadow job with no schedule.
- [ ] Run one bounded frozen-input dry run.
- [ ] Export run manifest and parity report; verify zero broker side effects and `EXECUTION_DISABLED`.
- [ ] If parity fails, leave DuckDB primary and record blockers.
- [ ] If parity passes, mark workspace deployed but do not enable a schedule or backend cutover without a separate reviewed change.

