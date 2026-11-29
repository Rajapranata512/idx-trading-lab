# Data Catalog and Lineage

This catalog is the first metadata contract for the IDX Trading Lab data platform. The machine-readable source is `config/data_catalog.json`.

## Core lineage

```mermaid
flowchart LR
  P[data/raw/prices_daily.csv] --> F[data/processed/features.parquet]
  U[data/reference/universe_history.csv] --> G[Point-in-time universe gate]
  G --> F
  E[data/reference/event_risk_blacklist.csv] --> S[reports/daily_signal.json]
  F --> S
  S --> W[web/public_dashboard.json]
  F --> W
```

## Dataset responsibilities

| Dataset | Role | Quality owner | Downstream use |
|---|---|---|---|
| `daily_prices` | Canonical OHLCV input | Ingestion validation | Features and backtests |
| `universe_history` | Point-in-time LQ45/IDX30 membership | Universe freshness gate | Ticker selection and features |
| `event_risk_blacklist` | Operational event exclusions | Event-risk gate | Signal filtering |
| `features` | Derived technical and liquidity features | Feature engineering | Scoring and model evaluation |
| `daily_signal` | Final research decision snapshot | Live/model gates | Dashboard and reconciliation |
| `dashboard_snapshot` | Static serving artifact | Export validation | Public research dashboard |

Every production-facing dataset must retain its source, effective date, and validation status where applicable. Missing or stale reference data must block the run; it must never be replaced silently with a newer or current-period approximation.
