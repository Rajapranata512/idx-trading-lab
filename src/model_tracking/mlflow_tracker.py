from __future__ import annotations

from collections.abc import Mapping, Sequence
import hashlib
import json
from pathlib import Path
from typing import Any


def _file_sha256(path: Any) -> str:
    source = Path(str(path)) if path else None
    if source is None or not source.is_file():
        return ""
    digest = hashlib.sha256()
    with source.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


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
        experiment = state.get("experiment") if isinstance(state.get("experiment"), dict) else {}
        identity_source = "|".join(
            [
                str(mode),
                str(experiment.get("experiment_id", "")),
                str(experiment.get("training_frame_sha256", "")),
                str(state.get("artifact_sha256", "") or _file_sha256(state.get("artifact_path"))),
            ]
        )
        model_identity = hashlib.sha256(identity_source.encode("utf-8")).hexdigest()
        existing_run_id = _find_existing_identity_run(
            mlflow_module,
            experiment_name=experiment_name,
            model_identity=model_identity,
        )
        if existing_run_id:
            outputs[str(mode)] = {"run_id": existing_run_id, "reused": "true"}
            continue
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
            tags={"model_identity": model_identity},
            artifact_paths=[str(report_file)],
        )
    return outputs


def _find_existing_identity_run(
    mlflow_module: Any,
    *,
    experiment_name: str,
    model_identity: str,
) -> str:
    """Return an existing run for an immutable model identity when search is available."""
    get_experiment = getattr(mlflow_module, "get_experiment_by_name", None)
    search_runs = getattr(mlflow_module, "search_runs", None)
    if not callable(get_experiment) or not callable(search_runs):
        return ""
    experiment = get_experiment(experiment_name)
    experiment_id = getattr(experiment, "experiment_id", "") if experiment is not None else ""
    if not experiment_id:
        return ""
    matches = search_runs(
        experiment_ids=[str(experiment_id)],
        filter_string=f"tags.model_identity = '{model_identity}'",
        max_results=1,
        output_format="list",
    )
    if not matches:
        return ""
    return str(matches[0].info.run_id)
