from __future__ import annotations

from collections.abc import Mapping, Sequence
import json
from pathlib import Path
from typing import Any


def _load_mlflow() -> Any:
    try:
        import mlflow
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "MLflow is optional at runtime. Install requirements.txt before tracking experiments."
        ) from exc
    return mlflow


def track_experiment_run(
    mlflow_module: Any | None = None,
    *,
    experiment_name: str,
    params: Mapping[str, Any],
    metrics: Mapping[str, float],
    tags: Mapping[str, str] | None = None,
    artifact_paths: Sequence[str] = (),
    model_uri: str | None = None,
    registered_model_name: str | None = None,
) -> dict[str, str]:
    """Log a shadow experiment and optionally register its already-logged model.

    This adapter never changes promotion state. Registry registration is metadata
    only; callers must still pass the independent Model V2 promotion gate.
    """
    client = mlflow_module or _load_mlflow()
    client.set_experiment(experiment_name)
    run_tags = dict(tags or {})
    run_tags.update({"execution_disabled": "true", "promotion_state": "shadow"})
    with client.start_run() as run:
        client.log_params(dict(params))
        client.log_metrics({key: float(value) for key, value in metrics.items()})
        client.set_tags(run_tags)
        for artifact_path in artifact_paths:
            client.log_artifact(artifact_path)
        run_id = str(run.info.run_id)
    result = {"run_id": run_id}
    if model_uri and registered_model_name:
        version = client.register_model(model_uri, registered_model_name)
        result.update({"registered_model": str(version.name), "version": str(version.version)})
    return result


def track_databricks_shadow_run(
    mlflow_module: Any | None = None,
    *,
    experiment_name: str,
    params: Mapping[str, Any],
    metrics: Mapping[str, float],
    tags: Mapping[str, str] | None = None,
    artifact_paths: Sequence[str] = (),
    tracking_uri: str = "databricks",
    registry_uri: str = "databricks-uc",
) -> dict[str, str]:
    """Track a Databricks run without exposing registry promotion operations."""
    client = mlflow_module or _load_mlflow()
    client.set_tracking_uri(tracking_uri)
    client.set_registry_uri(registry_uri)
    return track_experiment_run(
        client,
        experiment_name=experiment_name,
        params=params,
        metrics=metrics,
        tags=tags,
        artifact_paths=artifact_paths,
    )


def log_model_state_report(
    report_path: str | Path,
    mlflow_module: Any | None = None,
    *,
    experiment_name: str = "idx-trading-lab-model-v2",
) -> dict[str, dict[str, str]]:
    """Track each mode in a Model V2 state report as an independent shadow run."""
    report_file = Path(report_path)
    payload = json.loads(report_file.read_text(encoding="utf-8"))
    outputs: dict[str, dict[str, str]] = {}
    for mode, state in (payload.get("modes") or {}).items():
        params = {
            "mode": str(mode),
            "status": str(state.get("status", "unknown")),
            "model_type": str(state.get("model_type", "unknown")),
            "feature_count": str(len(state.get("features") or [])),
        }
        metrics = {
            key: float(state[key])
            for key in ("auc_train", "cv_auc", "rows", "train_rows", "fit_rows")
            if isinstance(state.get(key), (int, float))
        }
        outputs[str(mode)] = track_experiment_run(
            mlflow_module,
            experiment_name=experiment_name,
            params=params,
            metrics=metrics,
            artifact_paths=[str(report_file)],
        )
    return outputs
