from __future__ import annotations

from collections import Counter

from rtkey.geometry import finger_travel_distance, get_geometry
from rtkey.models import AnalysisResult, AnalyzerConfig, BucketStat, CorpusStats, Layout
from rtkey.patterns import (
    buckets_for_key_bigram,
    buckets_for_key_skipgram,
    buckets_for_key_trigram,
)
from rtkey.scoring import category_from_bucket, resolve_weight


def _mirrored_finger_name(finger: str) -> str:
    return finger.split("_", 1)[1]


def analyze_layout(layout: Layout, corpus: CorpusStats, config: AnalyzerConfig) -> AnalysisResult:
    geometry = get_geometry(layout.geometry)
    char_to_key = {char: geometry.keys[position] for char, position in layout.char_to_position.items()}

    bucket_counts: Counter[str] = Counter()
    bucket_patterns: dict[str, set[str]] = {}
    analyzed_counts = {"unigrams": 0, "bigrams": 0, "skipgrams": 0, "trigrams": 0}
    finger_counter: Counter[str] = Counter()
    hand_counter: Counter[str] = Counter()

    covered_chars = 0
    total_unigram_count = 0
    for char, count in corpus.unigrams.items():
        key = char_to_key.get(char)
        if key is None:
            continue
        covered_chars += count
        total_unigram_count += count
        analyzed_counts["unigrams"] += count
        finger_counter[key.finger] += count
        hand_counter[key.hand] += count
        position_bucket = f"position_usage:{key.id}"
        bucket_counts[position_bucket] += count
        patterns = bucket_patterns.get(position_bucket)
        if patterns is None:
            bucket_patterns[position_bucket] = {char}
        else:
            patterns.add(char)
        travel_bucket = f"finger_travel:{_mirrored_finger_name(key.finger)}"
        bucket_counts[travel_bucket] += count * finger_travel_distance(key)
        patterns = bucket_patterns.get(travel_bucket)
        if patterns is None:
            bucket_patterns[travel_bucket] = {char}
        else:
            patterns.add(char)

    total_bigram_count = 0
    for pair, count in corpus.bigrams.items():
        first = char_to_key.get(pair[0])
        if first is None:
            continue
        second = char_to_key.get(pair[1])
        if second is None:
            continue
        total_bigram_count += count
        analyzed_counts["bigrams"] += count
        for bucket in buckets_for_key_bigram(first, second):
            bucket_counts[bucket] += count
            patterns = bucket_patterns.get(bucket)
            if patterns is None:
                bucket_patterns[bucket] = {pair}
            else:
                patterns.add(pair)

    total_skipgram_count = 0
    for distance, skipgrams in corpus.skipgrams.items():
        for pair, count in skipgrams.items():
            first = char_to_key.get(pair[0])
            if first is None:
                continue
            second = char_to_key.get(pair[1])
            if second is None:
                continue
            total_skipgram_count += count
            analyzed_counts["skipgrams"] += count
            pattern = f"{distance}:{pair}"
            for bucket in buckets_for_key_skipgram(first, second, distance):
                bucket_counts[bucket] += count
                patterns = bucket_patterns.get(bucket)
                if patterns is None:
                    bucket_patterns[bucket] = {pattern}
                else:
                    patterns.add(pattern)

    total_trigram_count = 0
    for trigram, count in corpus.trigrams.items():
        first = char_to_key.get(trigram[0])
        if first is None:
            continue
        second = char_to_key.get(trigram[1])
        if second is None:
            continue
        third = char_to_key.get(trigram[2])
        if third is None:
            continue
        total_trigram_count += count
        analyzed_counts["trigrams"] += count
        for bucket in buckets_for_key_trigram((first, second, third)):
            bucket_counts[bucket] += count
            patterns = bucket_patterns.get(bucket)
            if patterns is None:
                bucket_patterns[bucket] = {trigram}
            else:
                patterns.add(trigram)

    buckets: dict[str, BucketStat] = {}
    category_scores: Counter[str] = Counter()
    raw_counts = dict(bucket_counts)
    raw_frequencies: dict[str, float] = {}
    total_score = config.score_offset

    for finger, count in finger_counter.items():
        bucket = f"finger_overload_unigram:{_mirrored_finger_name(finger)}"
        bucket_counts[bucket] += count
        patterns = bucket_patterns.get(bucket)
        if patterns is None:
            bucket_patterns[bucket] = {"usage"}
        else:
            patterns.add("usage")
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
