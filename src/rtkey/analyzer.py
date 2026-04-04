from __future__ import annotations

from collections import Counter

from rtkey.geometry import finger_travel_distance, get_geometry
from rtkey.models import AnalysisResult, AnalyzerConfig, BucketStat, CorpusStats, Layout
from rtkey.patterns import (
    buckets_for_bigram,
    buckets_for_skipgram,
    buckets_for_trigram,
)
from rtkey.scoring import category_from_bucket, resolve_weight


def _mirrored_finger_name(finger: str) -> str:
    return finger.split("_", 1)[1]


def analyze_layout(layout: Layout, corpus: CorpusStats, config: AnalyzerConfig) -> AnalysisResult:
    geometry = get_geometry(layout.geometry)
    supported_chars = set(layout.char_to_position)

    bucket_counts: Counter[str] = Counter()
    bucket_patterns: dict[str, set[str]] = {}
    analyzed_counts = {"unigrams": 0, "bigrams": 0, "skipgrams": 0, "trigrams": 0}
    finger_counter: Counter[str] = Counter()
    hand_counter: Counter[str] = Counter()

    covered_chars = 0
    total_unigram_count = 0
    for char, count in corpus.unigrams.items():
        if char not in supported_chars:
            continue
        covered_chars += count
        total_unigram_count += count
        analyzed_counts["unigrams"] += count
        key = geometry.keys[layout.char_to_position[char]]
        finger_counter[key.finger] += count
        hand_counter[key.hand] += count
        position_bucket = f"position_usage:{key.id}"
        bucket_counts[position_bucket] += count
        bucket_patterns.setdefault(position_bucket, set()).add(char)
        travel_bucket = f"finger_travel:{_mirrored_finger_name(key.finger)}"
        bucket_counts[travel_bucket] += count * finger_travel_distance(key)
        bucket_patterns.setdefault(travel_bucket, set()).add(char)

    total_bigram_count = 0
    for pair, count in corpus.bigrams.items():
        if any(char not in supported_chars for char in pair):
            continue
        total_bigram_count += count
        analyzed_counts["bigrams"] += count
        for bucket in buckets_for_bigram(layout, pair):
            bucket_counts[bucket] += count
            bucket_patterns.setdefault(bucket, set()).add(pair)

    total_skipgram_count = 0
    for distance, skipgrams in corpus.skipgrams.items():
        for pair, count in skipgrams.items():
            if any(char not in supported_chars for char in pair):
                continue
            total_skipgram_count += count
            analyzed_counts["skipgrams"] += count
            for bucket in buckets_for_skipgram(layout, pair, distance):
                bucket_counts[bucket] += count
                bucket_patterns.setdefault(bucket, set()).add(f"{distance}:{pair}")

    total_trigram_count = 0
    for trigram, count in corpus.trigrams.items():
        if any(char not in supported_chars for char in trigram):
            continue
        total_trigram_count += count
        analyzed_counts["trigrams"] += count
        for bucket in buckets_for_trigram(layout, trigram):
            bucket_counts[bucket] += count
            bucket_patterns.setdefault(bucket, set()).add(trigram)

    buckets: dict[str, BucketStat] = {}
    category_scores: Counter[str] = Counter()
    raw_counts = dict(bucket_counts)
    raw_frequencies: dict[str, float] = {}
    total_score = config.score_offset

    for bucket, count in sorted(bucket_counts.items()):
        category = category_from_bucket(bucket)
        denominator = _denominator_for_category(
            category=category,
            total_unigram_count=total_unigram_count,
            total_bigram_count=total_bigram_count,
            total_skipgram_count=total_skipgram_count,
            total_trigram_count=total_trigram_count,
        )
        frequency = count / denominator if denominator else 0.0
        weight = resolve_weight(bucket, config)
        score = frequency * weight
        raw_frequencies[bucket] = frequency
        buckets[bucket] = BucketStat(
            category=category,
            bucket=bucket,
            count=count,
            frequency=frequency,
            weight=weight,
            score=score,
            distinct_patterns=len(bucket_patterns.get(bucket, set())),
        )
        total_score += score
        category_scores[category] += score

    finger_usage = _normalize_counter(finger_counter)
    hand_usage = _normalize_counter(hand_counter)
    corpus_coverage = covered_chars / corpus.total_chars if corpus.total_chars else 0.0

    return AnalysisResult(
        total_score=total_score,
        category_scores=dict(sorted(category_scores.items())),
        buckets=buckets,
        raw_counts=raw_counts,
        raw_frequencies=raw_frequencies,
        finger_usage=finger_usage,
        hand_usage=hand_usage,
        corpus_coverage=corpus_coverage,
        analyzed_counts=analyzed_counts,
    )


def _normalize_counter(counter: Counter[str]) -> dict[str, float]:
    total = sum(counter.values())
    if total == 0:
        return {}
    return {key: value / total for key, value in sorted(counter.items())}


def _denominator_for_category(
    *,
    category: str,
    total_unigram_count: int,
    total_bigram_count: int,
    total_skipgram_count: int,
    total_trigram_count: int,
) -> int:
    if category in {"finger_travel", "position_usage"}:
        return total_unigram_count
    if category.endswith("_bigram") or category in {"same_row_adjacent_finger"}:
        return total_bigram_count
    if category.endswith("_skipgram"):
        return total_skipgram_count
    return total_trigram_count
