import json
from pathlib import Path


def test_data_catalog_is_valid_and_lineage_references_known_datasets():
    root = Path(__file__).resolve().parents[1]
    catalog = json.loads((root / "config/data_catalog.json").read_text(encoding="utf-8"))
    dataset_ids = {item["id"] for item in catalog["datasets"]}

    assert catalog["runtime_mode"] == "EXECUTION_DISABLED"
    assert dataset_ids == {
        "daily_prices",
        "universe_history",
        "event_risk_blacklist",
        "features",
        "daily_signal",
        "dashboard_snapshot",
    }
    assert all(len(edge) == 2 and set(edge) <= dataset_ids for edge in catalog["lineage"])
    assert all(item["path"] and item["format"] for item in catalog["datasets"])
