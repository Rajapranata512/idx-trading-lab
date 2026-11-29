# Experiment Tracking and Drift Monitoring

## MLflow

Install the declared dependency before using the real backend:

```powershell
pip install -r requirements.txt
```

`track_experiment_run` logs parameters, metrics, tags, and optional artifacts.
It can register an already-logged model version, but registration is metadata
only. Every run is tagged `execution_disabled=true` and
`promotion_state=shadow`; independent Model V2 promotion remains authoritative.

To track the existing per-mode Model V2 state report:

```powershell
python scripts/track_model_v2_mlflow.py `
  --report reports/model_v2_state.json `
  --tracking-uri sqlite:///mlflow.db
```

## Drift

Run advisory PSI and KS monitoring over two point-in-time feature windows:

```powershell
python scripts/monitor_feature_drift.py `
  --reference-start 2026-07-01 --reference-end 2026-08-31 `
  --current-start 2026-09-01 --current-end 2026-09-30 `
  --features ret_1d ma_20 rsi_14 `
  --output reports/feature_drift.json
```

`drift_detected` is an investigation signal, not a promotion or execution
decision. The report always states `advisory_only=true` and
`execution_disabled=true`.

For labeled model outputs, `assess_model_drift` compares accuracy and predicted
positive-rate between reference and current windows. Missing labels produce
`insufficient_data`; they never get interpreted as model success.
