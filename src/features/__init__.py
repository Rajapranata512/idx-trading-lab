from src.features.compute_features import compute_features


def build_feature_store(*args, **kwargs):
    from src.features.store import build_feature_store as implementation

    return implementation(*args, **kwargs)


def get_feature_vector(*args, **kwargs):
    from src.features.store import get_feature_vector as implementation

    return implementation(*args, **kwargs)

__all__ = ["build_feature_store", "compute_features", "get_feature_vector"]
