from __future__ import annotations

from contextlib import contextmanager

from src.model_tracking.mlflow_tracker import (
    track_databricks_shadow_run,
    track_experiment_run,
)


class GuardedMlflow:
    def __init__(self):
        self.calls = []

    def set_tracking_uri(self, uri):
        self.calls.append(("set_tracking_uri", uri))

    def set_registry_uri(self, uri):
        self.calls.append(("set_registry_uri", uri))

    def set_experiment(self, name):
        self.calls.append(("set_experiment", name))

    @contextmanager
    def start_run(self):
        self.calls.append(("start_run",))
        yield type("Run", (), {"info": type("Info", (), {"run_id": "db-run-1"})()})()

    def log_params(self, params):
        self.calls.append(("log_params", params))

    def log_metrics(self, metrics):
        self.calls.append(("log_metrics", metrics))

    def set_tags(self, tags):
        self.calls.append(("set_tags", tags))

    def log_artifact(self, path):
        self.calls.append(("log_artifact", path))

    def set_registered_model_alias(self, *args):
        self.calls.append(("set_registered_model_alias", *args))

    def transition_model_version_stage(self, *args):
        self.calls.append(("transition_model_version_stage", *args))


def test_callers_cannot_override_shadow_safety_tags():
    fake = GuardedMlflow()

    track_experiment_run(
        fake,
        experiment_name="idx-trading-lab-model-v2",
        params={"mode": "t1"},
        metrics={"auc": 0.51},
        tags={"execution_disabled": "false", "promotion_state": "production"},
    )

    tag_call = next(call for call in fake.calls if call[0] == "set_tags")
    assert tag_call[1]["execution_disabled"] == "true"
    assert tag_call[1]["promotion_state"] == "shadow"


def test_databricks_shadow_run_sets_tracking_uri_without_promoting_model():
    fake = GuardedMlflow()

    result = track_databricks_shadow_run(
        fake,
        experiment_name="idx-trading-lab-model-v2",
        params={"mode": "swing"},
        metrics={"auc": 0.52},
        tags={"source": "databricks-job"},
    )

    assert result == {"run_id": "db-run-1"}
    assert ("set_tracking_uri", "databricks") in fake.calls
    assert ("set_registry_uri", "databricks-uc") in fake.calls
    assert not any(call[0] == "set_registered_model_alias" for call in fake.calls)
    assert not any(call[0] == "transition_model_version_stage" for call in fake.calls)
