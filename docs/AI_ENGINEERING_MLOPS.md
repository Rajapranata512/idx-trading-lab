# AI Engineering and MLOps operating model

IDX Trading Lab treats model output as research evidence, not trade authorization.
This layer adds reproducible governance around the existing feature store, Model V2,
MLflow, Databricks, drift monitoring, and promotion gates.

## Automated flow

```mermaid
flowchart LR
    A[IDX ingestion] --> B[Data quality gates]
    B --> C[DuckDB / Databricks Lakehouse]
    C --> D[Versioned feature store]
    D --> E[Model V2 train and calibrate]
    E --> F[MLflow shadow experiment]
    E --> G[Advisory model registry]
    E --> H[Explainability report]
    F --> I[Locked outer evaluation]
    G --> I
    H --> J[Model card]
    I --> K[Drift and promotion gates]
    K -->|insufficient or failed| L[SHADOW / BLOCKED]
    K -->|manual approval plus all gates| M[Advisory production stage]
    M --> N[EXECUTION_DISABLED]
```

The scheduled Daily Pipeline builds the data and model outputs, then runs
`scripts/build_ai_engineering_reports.py`. It produces:

- `reports/model_registry.json`: lifecycle metadata for each mode;
- `reports/model_explainability.json`: global feature influence and abstention counts;
- `reports/model_drift.json`: labeled-window drift, or an explicit insufficient-data state;
- `reports/MODEL_V2_MODEL_CARD.md`: intended use, safety, provenance, and limitations.

The website monitoring snapshot publishes only bounded status. Exact hashes and
private workspace details remain in internal reports.

## Registry lifecycle

The lifecycle is `candidate -> validated -> shadow -> production -> rollback`.
Transitions are explicit and fail closed:

- `validated` requires passing locked-artifact outer evidence and exact identity;
- `shadow` requires experiment-tracking readiness;
- `production` requires outer evidence, stable drift, the promotion gate, and manual
  approval;
- `rollback` requires a recorded reason;
- no registry transition authorizes broker execution.

Newly discovered artifacts always enter as `candidate`. The daily job never promotes
them automatically.

## Explainability

Linear models expose normalized absolute coefficients and signed weights. Tree models
expose normalized feature importance. Unsupported artifacts report
`unsupported_model`; missing artifacts report `artifact_unavailable`. These values are
descriptive and are not causal evidence or calibrated probabilities.

Abstention counts use the reasons already produced by the shadow inference path, such
as `below_locked_threshold` or a risk gate. This preserves the project's preference for
an explicit no-trade decision when evidence is weak.

## Drift readiness

When these files exist, the scheduled report builder evaluates model drift:

- `data/processed/model_v2_drift_reference.parquet`
- `data/processed/model_v2_drift_current.parquet`

Both require `prediction` and `label`. Until resolved labels create two valid windows,
the report remains `insufficient_data`; it must not be presented as a pass.

## Reproduce locally

```powershell
python scripts/build_ai_engineering_reports.py
python scripts/track_model_v2_mlflow.py `
  --report reports/model_v2_state.json `
  --tracking-uri databricks `
  --experiment /Shared/idx-trading-lab-model-v2
```

MLflow registration is metadata only. Model rollout and broker execution remain
separate, independently gated actions.
