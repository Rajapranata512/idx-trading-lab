# IDX Trading Lab

Explainable AI trading decision-support platform for Indonesian stocks (IDX),
built as an AI Engineering, Data Engineering, and MLOps portfolio project.

The platform combines a governed Databricks Lakehouse, reproducible feature and
model pipelines, MLflow tracking, risk and data-quality gates, and a bilingual
Dashboard Copilot that explains the public website without giving direct trading
instructions.

Public dashboard: <https://idx-trading-lab.vercel.app/>

Core flow:

`Data Ingestion -> Bronze/Silver/Gold -> Feature Engineering -> Model Training -> MLflow -> Model Registry -> Monitoring -> Dashboard -> Dashboard Copilot`

Current runtime is research-only. `EXECUTION_DISABLED` remains active and Model
V2 remains `SHADOW/BLOCKED`; the project does not submit broker orders or promise
profit.

## Project control documents

- `PRD.md` is the product source of truth: current state, requirements,
  final-decision gates, roadmap, blockers, and next action.
- `AGENTS.md` is the token-efficient operating contract for AI agents. It
  prevents full-repository rereads and defines safe autonomous work and handoff.

## What this project does

This project generates explainable research outputs and gated decision-support
signals. It does **not** execute broker orders directly. `PRD.md` defines a
future gated `FINAL_EXECUTION` state, but the current runtime remains
`EXECUTION_DISABLED`.

It generates:

- top candidates by mode (`top_t1`, `top_swing`)
- suggested entry / stop / TP1 / TP2 / position size
- HTML / CSV / JSON reports
- optional Telegram summary

It supports two independently evaluated modes:

- `T1` / `T+1`: short-horizon next-session research signal;
- `Swing`: multi-session research signal.

The signal score is a ranking value, not a probability. `P(win)` is a calibrated
model estimate under the configured label rules, and `E[R]` is an expected
risk-multiple estimate after configured entry, stop, target, fee, and slippage
assumptions. All outputs remain subject to regime, data-quality, and risk gates.

## AI Engineer and MLOps capabilities

- point-in-time feature engineering and label alignment;
- separate calibration, threshold, holdout, and outer-evaluation windows;
- T1 and Swing model evaluation as independent tracks;
- MLflow experiment tracking and model identity metadata;
- model lifecycle controls: `candidate -> validated -> shadow -> production`;
- model card, explainability, abstention, and promotion-gate artifacts;
- data drift, feature drift, prediction drift, and model monitoring foundations;
- hybrid Dashboard Copilot responses grounded in an approved knowledge layer and
  sanitized dashboard snapshot, with deterministic fallback when AI is unavailable.

## Data Engineer capabilities

- Databricks Lakehouse Bronze/Silver/Gold architecture;
- data catalog and lineage metadata;
- automated ingestion, validation, reconciliation, and quality gates;
- DuckDB local warehouse and parity oracle for reproducible development;
- point-in-time feature store foundation;
- scheduled pipeline, CI validation, and Vercel dashboard publishing.

## Dashboard Copilot

The public website includes a bilingual (`Bahasa Indonesia` / `English`) assistant
for dashboard users. It explains:

- Overview, Signals, Performance, Risk & Regime, Model V2, and Operations;
- signal funnel, regime, kill switch, score, `P(win)`, `E[R]`, and threshold;
- model status, data freshness, pipeline freshness, and data-quality warnings;
- why a question cannot be answered when the required dashboard context is absent.

Unsupported questions are gated instead of guessed and are stored locally as
unanswered questions for later knowledge-base review. The assistant does not
expose credentials, raw datasets, broker actions, code, or GitHub operations.

An optional Hybrid RAG path can use a server-side LLM to handle natural-language
paraphrases. Retrieval is limited to the approved bilingual knowledge layer and a
sanitized aggregate snapshot. Sensitive questions are rejected before any provider
call, generated output is safety-checked, and every error falls back to the existing
deterministic assistant. See `docs/DASHBOARD_ASSISTANT_RAG.md` for configuration and
production enablement gates.

## Current model status

Snapshot last verified on **2026-11-30**:

| Track | Labeled rows | Status |
| --- | ---: | --- |
| T1 | 1,748 | Research-only; shadow/blocked |
| Swing | 554 | Research-only; shadow/blocked |

The model cannot be promoted until the locked-artifact outer evaluation has a
chronological post-lock dataset with completed outcomes and sufficient
out-of-sample evidence. Thresholds are not lowered to manufacture signals.

## Portfolio evidence

- focused JavaScript Dashboard Copilot tests, including bilingual, safety,
  unsupported-question, context, and false-positive coverage;
- Python regression and integration tests through GitHub Actions;
- Databricks bundle and deployment documentation;
- MLflow tracking and model-state artifacts;
- data-quality, lineage, reconciliation, and model-card reports;
- public Vercel dashboard deployment.

The product source of truth, blockers, acceptance criteria, and next action are
maintained in `PRD.md`.

## Data Engineer + AI Engineer foundation

The repository also includes a reproducible research foundation for portfolio
and ML engineering review:

- data catalog and lineage: `config/data_catalog.json`;
- DuckDB warehouse: `python scripts/build_duckdb_warehouse.py`;
- point-in-time feature store: `python scripts/build_feature_store.py`;
- ordered foundation pipeline: `python scripts/run_research_pipeline.py`;
- MLflow tracking/registry: `python scripts/track_model_v2_mlflow.py`;

### Databricks target platform

Databricks is the target governed Lakehouse backend for Bronze/Silver/Gold
data, orchestration, feature lifecycle, MLflow shadow experiments, drift
monitoring, and website observability. DuckDB remains the local fallback and
parity oracle until a frozen-input comparison passes.

- Architecture: `docs/DATABRICKS_LAKEHOUSE_ARCHITECTURE.md`.
- Deployment runbook: `docs/DATABRICKS_DEPLOYMENT.md`.
- Bundle entrypoint: `databricks.yml`.
- Safety posture: `EXECUTION_DISABLED`; no schedule or broker side effect is
  enabled by the bundle.
- advisory feature/model drift monitoring: `python scripts/monitor_feature_drift.py`.

All tracking and monitoring artifacts remain research-only. They cannot promote
Model V2, weaken risk gates, or activate broker execution. The runtime remains
`EXECUTION_DISABLED`.

## Runtime config

Primary runtime config:

- `config/settings.json`
- optional conservative profile: `config/settings.beginner.json`

Schema is validated by pydantic (`src/config.py`).

Default setup now uses:

- primary REST provider: EODHD (`base_url_template`)
- token from env placeholder: `${EODHD_API_TOKEN}`
- automatic fallback chain: `REST -> yfinance -> CSV`

Risk sizing now supports:

- ATR + realized volatility blend (`risk.volatility_realized_weight`)
- dynamic market-vol regime cap (`calm/normal/high/stress`)
- configurable regime caps for position-size multiplier
- mode-level execution caps and priority (`risk.max_positions_t1`, `risk.max_positions_swing`, `risk.execution_mode_priority`)
- liquidity-aware cost estimate (`backtest.liq_bucket_*`, `backtest.slippage_multiplier_*`)

Model and coaching layer:

- model_v2 scaffolding in shadow mode (`model_v2.enabled`, `model_v2.shadow_mode`)
- auto promotion gate + rollback (`model_v2.promotion.*`) for gradual v2 rollout
- automatic weekly KPI snapshot and beginner coaching note (`coaching.*`)

## Data contract

Canonical price columns:

- `date,ticker,open,high,low,close,volume,source,ingested_at`

Universe file:

- `data/reference/universe_lq45_idx30.csv`
- optional event-risk blocklist: `data/reference/event_risk_blacklist.csv` (local live file, git-ignored)
- tracked baseline snapshot: `data/reference/event_risk_blacklist.sample.csv`
- optional auto-update feeds for event-risk: `pipeline.event_risk.auto_update`
- optional live fills import: `data/live/trade_fills.csv` (template: `data/live/trade_fills.sample.csv`)

## CLI

```bash
python -m src.cli update-universe --force
python -m src.cli update-event-risk --force
python -m src.cli recalibrate-volatility --force
python -m src.cli ingest-daily
python -m src.cli backfill-history --years 2
python -m src.cli compute-features
python -m src.cli build-research-manifest
python -m src.cli validate-research-manifest
python -m src.cli score
python -m src.cli backtest
python -m src.cli model-v2-promotion
python -m src.cli reconcile-live
python -m src.cli send-telegram
python -m src.cli run-daily
```

PowerShell automation:

```bash
powershell -ExecutionPolicy Bypass -File scripts/validate_env.ps1
powershell -ExecutionPolicy Bypass -File scripts/backfill_2y.ps1
powershell -ExecutionPolicy Bypass -File scripts/run_daily_retry.ps1
powershell -ExecutionPolicy Bypass -File scripts/run_daily_retry.ps1 -SettingsPath config/settings.beginner.json
powershell -ExecutionPolicy Bypass -File scripts/reconcile_live.ps1
powershell -ExecutionPolicy Bypass -File scripts/trade_gate_swing.ps1
powershell -ExecutionPolicy Bypass -File scripts/trade_gate_swing.ps1 -DebugReasons
powershell -ExecutionPolicy Bypass -File scripts/trade_gate_beginner.ps1
powershell -ExecutionPolicy Bypass -File scripts/trade_gate_beginner.ps1 -DebugReasons
```

Local n8n setup guide:

- `docs/N8N_LOCAL_SETUP.md`
- `docs/LIVE_RECONCILIATION.md`

Model v2 integration blueprint:

- `docs/MODEL_V2_BLUEPRINT.md`
- `docs/TRADER_BEGINNER_PLAYBOOK.md`

Research dataset identity:

- `docs/RESEARCH_DATASET_MANIFEST.md`

Backward compatibility:

```bash
python -m src.run_daily run-daily
```

## Output files

- `data/raw/prices_daily.csv`
- `data/processed/features.parquet`
- `reports/top_t1.csv`
- `reports/top_swing.csv`
- `reports/daily_report.csv`
- `reports/execution_plan.csv`
- `reports/daily_report.html`
- `reports/daily_signal.json`
- `reports/backtest_metrics.json`
- `reports/research_dataset_manifest.json`
- `reports/event_risk_active.csv`
- `reports/event_risk_excluded.csv`
- `reports/universe_update_state.json`
- `reports/model_v2_shadow_signals.csv`
- `reports/model_v2_shadow_signals.json`
- `reports/model_v2_ab_test.json`
- `reports/model_v2_state.json`
- `reports/model_v2_promotion_state.json`
- `reports/weekly_kpi.json`
- `reports/weekly_kpi.md`
- `reports/beginner_coaching.md`
- `reports/snapshots/signals_*.json`
- `reports/live_reconciliation.json`
- `reports/live_reconciliation.md`
- `reports/live_reconciliation_details.csv`
- `reports/live_reconciliation_unmatched_entries.csv`
- `reports/run_log_YYYYMMDD.json`

## Daily operational flow

1. Run `python -m src.cli run-daily` (auto includes weekly universe refresh attempt and event-risk auto-refresh if enabled).
2. Optional manual refresh: `python -m src.cli update-event-risk --force`.
3. Review `reports/daily_report.html`.
4. Select max 1-3 signals.
5. Place manual order in Stockbit and set Auto Order/Bracket.
6. Do not override stop unless invalidation rule is met.

For first setup, run one-time historical bootstrap first:

1. Set `EODHD_API_TOKEN` (optional if you rely on yfinance fallback).
2. Run `python -m src.cli backfill-history --years 2`.
3. Then run `python -m src.cli run-daily`.

## Notes

- This is research infrastructure, not financial advice.
- No strategy can guarantee profit.

## Public Repo Safety

- Keep secrets in environment variables only (`.env` is ignored, `.env.example` is safe template).
- `n8n/workflows/idx_trading_daily.json` uses `{{$env.TELEGRAM_CHAT_ID}}` and does not store local credential IDs.
- Raw local market dump `data/raw/prices_daily.csv` is intentionally ignored for public publishing.
- If a secret was ever committed, rotate it immediately (EODHD and Telegram token/chat access).
