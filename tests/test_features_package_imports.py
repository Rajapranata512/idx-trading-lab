from pathlib import Path


def test_features_package_does_not_eagerly_import_duckdb_store():
    package_source = Path("src/features/__init__.py").read_text(encoding="utf-8")

    assert "from src.features.store import build_feature_store, get_feature_vector" not in package_source
    assert "def build_feature_store" in package_source
    assert "def get_feature_vector" in package_source
