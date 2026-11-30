# IDX Trading Lab Model V2 Card

## Intended use

Decision-support research for Indonesian equities. It does not guarantee returns and does not authorize broker orders.

## Safety status

- Runtime: `EXECUTION_DISABLED`
- Automatic promotion: disabled
- Trading authorization: false
- T1 and Swing are governed independently.

## Registered candidates

| Mode | Stage | Model | Experiment | Explainability |
|---|---|---|---|---|
| swing | candidate | logreg | 53143d11eb680a61b040914ae6838beb219a5d8565d7909e944ce111d9a85abe | unsupported_model |
| t1 | candidate | logreg | 1cd51a57af0e7b7ba57f978f543f0f30af7168219389cb7105f5090354fae619 | unsupported_model |

## Evidence boundaries

- Training, calibration, threshold selection, and outer evaluation must remain separate.
- A registry entry is metadata only; it never bypasses the promotion gate.
- Global feature importance is descriptive, not causal.
- Promotion remains blocked until exact-artifact post-lock outer evidence exists.

## Reproducibility

- Model-state schema modes: swing, t1
- Registry schema: `advisory_model_lifecycle/v1`
- Explainability schema: `v1`
