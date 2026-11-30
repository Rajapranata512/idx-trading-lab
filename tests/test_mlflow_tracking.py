from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path

from src.model_tracking.mlflow_tracker import log_model_state_report, track_experiment_run


def test_model_tracking_script_bootstraps_without_file(tmp_path):
    source = (Path(__file__).parents[1] / "scripts/track_model_v2_mlflow.py").read_text(encoding="utf-8")
    namespace = {"__name__": "track_model_v2_mlflow_test"}

    exec(compile(source, "track_model_v2_mlflow.py", "exec"), namespace)
    namespace["_add_project_root"](tmp_path)

    assert str(tmp_path) == namespace["sys"].path[0]


def test_model_tracking_script_configures_unity_catalog_registry_for_databricks():
    source = (Path(__file__).parents[1] / "scripts/track_model_v2_mlflow.py").read_text(encoding="utf-8")
    namespace = {"__name__": "track_model_v2_mlflow_test"}
    exec(compile(source, "track_model_v2_mlflow.py", "exec"), namespace)

    class FakeMlflow:
        def __init__(self):
            self.calls = []

        def set_tracking_uri(self, value):
            self.calls.append(("tracking", value))

        def set_registry_uri(self, value):
            self.calls.append(("registry", value))

    fake = FakeMlflow()
    namespace["_configure_mlflow"](fake, "databricks")

    assert fake.calls == [("tracking", "databricks"), ("registry", "databricks-uc")]


class FakeMlflow:
    def __init__(self):
        self.calls = []

    def set_experiment(self, name):
        self.calls.append(("set_experiment", name))

    @contextmanager
    def start_run(self):
        self.calls.append(("start_run",))
        yield type("Run", (), {"info": type("Info", (), {"run_id": "run-123"})()})()

    def log_params(self, params):
        self.calls.append(("log_params", params))

    def log_metrics(self, metrics):
        self.calls.append(("log_metrics", metrics))

    def set_tags(self, tags):
        self.calls.append(("set_tags", tags))

    def register_model(self, model_uri, name):
        self.calls.append(("register_model", model_uri, name))
        return type("Version", (), {"version": "7", "name": name})()

    def log_artifact(self, path):
        self.calls.append(("log_artifact", path))


class SearchableFakeMlflow(FakeMlflow):
    def get_experiment_by_name(self, name):
        return type("Experiment", (), {"experiment_id": "exp-1"})()

    def search_runs(self, experiment_ids, filter_string, max_results, output_format):
        self.calls.append(("search_runs", experiment_ids, filter_string, max_results, output_format))
        return [type("ExistingRun", (), {"info": type("Info", (), {"run_id": "existing-7"})()})()]


def test_track_experiment_run_logs_metrics_and_registers_model_without_promotion():
    fake = FakeMlflow()

    result = track_experiment_run(
        fake,
        experiment_name="idx-trading-lab",
        params={"mode": "t1", "seed": 42},
        metrics={"auc": 0.53},
        model_uri="runs:/run-123/model",
        registered_model_name="idx-t1-shadow",
    )

    assert result == {"run_id": "run-123", "registered_model": "idx-t1-shadow", "version": "7"}
    assert ("set_tags", {"execution_disabled": "true", "promotion_state": "shadow"}) in fake.calls
    assert ("register_model", "runs:/run-123/model", "idx-t1-shadow") in fake.calls


def test_log_model_state_report_tracks_each_mode_as_shadow(tmp_path):
    report = tmp_path / "model_state.json"
    report.write_text(
        json.dumps(
            {
                "modes": {
                    "t1": {"status": "trained", "model_type": "logreg", "rows": 10, "cv_auc": 0.53},
                    "swing": {"status": "blocked", "model_type": "none", "rows": 0},
                }
            }
        ),
        encoding="utf-8",
    )
    fake = FakeMlflow()

    result = log_model_state_report(report, fake)

    assert set(result) == {"t1", "swing"}
    assert sum(call[0] == "start_run" for call in fake.calls) == 2


def test_log_model_state_report_reuses_existing_model_identity(tmp_path):
    report = tmp_path / "model_state.json"
    report.write_text(
        json.dumps(
            {
                "modes": {
                    "t1": {
                        "status": "trained",
                        "model_type": "logreg",
                        "experiment": {
                            "experiment_id": "model-exp-1",
                            "training_frame_sha256": "frame-sha-1",
                        },
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    fake = SearchableFakeMlflow()

    result = log_model_state_report(report, fake)

    assert result["t1"] == {"run_id": "existing-7", "reused": "true"}
    assert not any(call[0] == "start_run" for call in fake.calls)
