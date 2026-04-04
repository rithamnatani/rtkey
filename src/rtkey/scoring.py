from __future__ import annotations

from rtkey.models import AnalyzerConfig


def category_from_bucket(bucket: str) -> str:
    return bucket.split(":", 1)[0]


def resolve_weight(bucket: str, config: AnalyzerConfig) -> float:
    segments = bucket.split(":")
    for length in range(len(segments), 1, -1):
        candidate = ":".join(segments[:length])
        if candidate in config.exact_weights:
            return config.exact_weights[candidate]
    category = category_from_bucket(bucket)
    return config.category_weights.get(category, 0.0)
