# Databricks Research Deployment Runbook

This runbook deploys the research-only Lakehouse job. It does not activate a schedule, model promotion, universe promotion, Telegram delivery, or broker execution.

## Automatic Daily Publish

The GitHub Actions daily workflow now performs the controlled handoff after the local
pipeline and research manifest pass: it uploads `prices_daily.csv` and
`features.parquet` to the governed volumes, validates and deploys the bundle, waits for
the bounded four-stage job, downloads parity and manifest evidence, and only then uses
the sanitized Databricks manifest for the public observability snapshot.

Configure these repository secrets once in GitHub Actions; never commit their values:

- `DATABRICKS_HOST`: the workspace URL;
- `DATABRICKS_TOKEN`: a least-privilege non-interactive credential for bundle and volume operations.

When either secret is absent, the workflow writes a visible pending status to the run
summary and continues the local DuckDB pipeline. It does not upload, skip safety gates,
or claim that Databricks ran. The Databricks bundle itself remains unscheduled.

## Required State

- Repository tests and Databricks asset tests pass.
- The workspace identity is authenticated outside Git.
- `config/databricks_lakehouse.json` reports `EXECUTION_DISABLED`.
- The input is a frozen, authorized data snapshot in a workspace file or volume.
- A frozen local feature snapshot contains the complete `eod-technical-v1` contract and is used as the DuckDB parity oracle.
- The manifest output is a non-public workspace file or volume path.
- Free Edition uses project-prefixed schemas in the managed `workspace` catalog because Default Storage does not support CLI creation of a separate managed catalog.

Never place a personal access token, OAuth refresh token, password, or client secret in the repository, bundle variables, reports, or website artifacts.

## Authenticate

Use the Databricks CLI OAuth flow on the operator workstation:

```powershell
databricks auth login --host https://dbc-2a36bc1f-bbbb.cloud.databricks.com
```

Authentication is a user-controlled security step. Browser login alone does not prove the CLI profile is authorized.

## Validate

```powershell
databricks bundle validate -t development `
  --var="daily_prices_source=/Volumes/workspace/idx_trading_lab_bronze/inputs/prices_daily.csv" `
  --var="feature_snapshot_source=/Volumes/workspace/idx_trading_lab_gold/inputs/features.parquet" `
  --var="bronze_stage_output=/Volumes/workspace/idx_trading_lab_monitoring/runs/bronze_stage.json" `
  --var="parity_output=/Volumes/workspace/idx_trading_lab_monitoring/runs/parity.json" `
  --var="manifest_output=/Volumes/workspace/idx_trading_lab_monitoring/manifests/research_run.json"
```

Validation must show the research job without a schedule and with the `EXECUTION_DISABLED`, `broker_execution=disabled`, and `promotion_state=shadow` tags.

## Deploy

```powershell
databricks bundle deploy -t development `
  --var="daily_prices_source=/Volumes/workspace/idx_trading_lab_bronze/inputs/prices_daily.csv" `
  --var="feature_snapshot_source=/Volumes/workspace/idx_trading_lab_gold/inputs/features.parquet" `
  --var="bronze_stage_output=/Volumes/workspace/idx_trading_lab_monitoring/runs/bronze_stage.json" `
  --var="parity_output=/Volumes/workspace/idx_trading_lab_monitoring/runs/parity.json" `
  --var="manifest_output=/Volumes/workspace/idx_trading_lab_monitoring/manifests/research_run.json"
```

Deployment changes the state from `pushed` to `workspace-deployed`. It does not mean data parity passed and does not make Databricks the primary backend.

## Run One Bounded Dry Run

```powershell
databricks bundle run idx_research_foundation -t development `
  --var="daily_prices_source=/Volumes/workspace/idx_trading_lab_bronze/inputs/prices_daily.csv" `
  --var="feature_snapshot_source=/Volumes/workspace/idx_trading_lab_gold/inputs/features.parquet" `
  --var="bronze_stage_output=/Volumes/workspace/idx_trading_lab_monitoring/runs/bronze_stage.json" `
  --var="parity_output=/Volumes/workspace/idx_trading_lab_monitoring/runs/parity.json" `
  --var="manifest_output=/Volumes/workspace/idx_trading_lab_monitoring/manifests/research_run.json"
```

Accept the run only when the manifest confirms:

- `runtime_mode=EXECUTION_DISABLED`;
- zero broker orders and zero promotion override;
- Bronze ingestion completed;
- Silver validation either passed or blocked explicitly;
- retrying the same `run_id` did not duplicate Bronze rows;
- Gold contains the complete feature contract and the frozen DuckDB parity result passes;
- the parity result is present before backend cutover.

The job has four serverless stages in dependency order: Bronze/Silver, Gold/parity,
monitoring manifest, and MLflow shadow tracking. The bundle has no schedule. MLflow
records metadata only and cannot assign a model alias or promotion stage.

## Roll Back

If validation, deployment, or the dry run fails, keep DuckDB primary and remove the development bundle:

```powershell
databricks bundle destroy -t development
```

Destroying the bundle must not be used to delete source evidence or governed Delta data. Data cleanup requires a separate reviewed retention decision.

## State Reporting

Always report these states independently:

- `local`: files exist only in the worktree;
- `committed`: changes are in a local Git commit;
- `pushed`: branch exists on GitHub;
- `workspace-deployed`: bundle resources exist in Databricks;
- `scheduled`: a recurring trigger is enabled.

The initial delivery must stop at `workspace-deployed`; `scheduled` remains false until a later reviewed change and successful parity evidence.

