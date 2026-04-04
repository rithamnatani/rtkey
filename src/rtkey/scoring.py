from __future__ import annotations

from rtkey.models import AnalyzerConfig


def category_from_bucket(bucket: str) -> str:
    return bucket.split(":", 1)[0]


def resolve_weight(bucket: str, config: AnalyzerConfig) -> float:
    if bucket.startswith("same_finger_skipgram:"):
        base_bucket = "same_finger_bigram:" + bucket[len("same_finger_skipgram:") :]
        return config.skip_multiplier * _resolve_base_weight(base_bucket, config)
    if bucket.startswith("skip_scissor_skipgram:"):
        base_bucket = "scissor_bigram:" + bucket[len("skip_scissor_skipgram:") :]
        return config.skip_multiplier * _resolve_base_weight(base_bucket, config)
    return _resolve_base_weight(bucket, config)


def _resolve_base_weight(bucket: str, config: AnalyzerConfig) -> float:
    segments = bucket.split(":")
    for length in range(len(segments), 1, -1):
        candidate = ":".join(segments[:length])
        if candidate in config.exact_weights:
            return config.exact_weights[candidate]
    category = category_from_bucket(bucket)
    return config.category_weights.get(category, 0.0)
