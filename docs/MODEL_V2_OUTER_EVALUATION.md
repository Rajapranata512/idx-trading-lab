# Model V2 locked-artifact outer evaluation

This runbook implements `MODEL-05B`. It separates artifact locking from evaluation
so that no outer row can influence fitting, calibration, threshold selection, or
challenger selection.

## Sequence

1. Produce a new completed IDX-session candidate/outcome dataset after the latest
   training artifact cutoff. It must contain `date`, `ticker`, `mode`, `y`,
   `net_return`, `universe_eligible=true`, and `candidate_aligned=true` for every
   evaluated row. Missing outcome bars are rejected.
2. Freeze the exact saved artifacts before opening the outer dataset:

   ```powershell
   python scripts/evaluate_model_v2_outer.py freeze `
     --model-dir models/model_v2 `
     --modes t1 swing `
     --outer-cutoff-date 2026-11-27 `
     --output reports/model_v2_outer_lock.json
   ```

3. Evaluate the chronological outer block:

   ```powershell
   python scripts/evaluate_model_v2_outer.py evaluate `
     --model-dir models/model_v2 `
     --lock reports/model_v2_outer_lock.json `
     --outer-data data/processed/model_v2_outer_candidates.parquet `
     --output reports/model_v2_outer_evaluation.json
   ```

The evaluator exits non-zero and writes `status=blocked` when rows overlap the
cutoff, artifacts differ from the lock, provenance is incomplete, outcomes are
missing, probabilities are non-finite, the point-in-time gates are not proven, or
the sample is below the minimum. It always writes `promotion_eligible=false`,
`execution_disabled=true`, and `final_execution_eligible=false`; a passing report
is evidence only and cannot promote or execute a model.

The current repository has no post-lock outer block yet. Therefore no outer metric
is claimed until new completed IDX sessions are available.
