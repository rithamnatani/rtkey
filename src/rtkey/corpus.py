from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

from rtkey.models import CorpusStats


_CORPUS_CHAR_SWAPS: dict[str, str] = {
    "´": "'",
    "‘": "'",
    "’": "'",
    "÷": "/",
    "‐": "-",
    "–": "-",
    "—": "-",
    "«": "'",
    "»": "'",
    "“": "'",
    "”": "'",
    "…": "...",
}


def normalize_corpus_text(text: str) -> str:
    return "".join(token for token in _corpus_tokens(text))


def _normalize_corpus_line(line: str) -> str:
    normalized = line.lower()
    for source, replacement in _CORPUS_CHAR_SWAPS.items():
        normalized = normalized.replace(source, replacement)
    return normalized


def _corpus_tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for line in text.splitlines():
        normalized_line = _normalize_corpus_line(line)
        tokens.extend(token for token in normalized_line.split(" ") if token)
    return tokens


def build_corpus_stats_for_chars(
    text: str,
    allowed_chars: set[str],
    max_skip_distance: int = 1,
) -> CorpusStats:
    normalized_allowed = {char.lower() for char in allowed_chars}
    if not normalized_allowed:
        raise ValueError("Allowed character set cannot be empty.")

    tokens: list[str] = []
    for line in text.splitlines():
        normalized_line = _normalize_corpus_line(line)
        current: list[str] = []
        for char in normalized_line:
            if char in normalized_allowed:
                current.append(char)
            elif current:
                tokens.append("".join(current))
                current = []
        if current:
            tokens.append("".join(current))

    return _build_corpus_stats_from_tokens(tokens, max_skip_distance=max_skip_distance)


def build_corpus_stats(text: str, max_skip_distance: int = 1) -> CorpusStats:
    return _build_corpus_stats_from_tokens(_corpus_tokens(text), max_skip_distance=max_skip_distance)


def _build_corpus_stats_from_tokens(tokens: list[str], *, max_skip_distance: int) -> CorpusStats:
    normalized = "".join(tokens)
    if not normalized:
        raise ValueError("Corpus does not contain any supported characters after normalization.")

    unigrams = Counter(normalized)
    bigrams: Counter[str] = Counter()
    trigrams: Counter[str] = Counter()

    skipgrams: dict[int, dict[str, int]] = {}
    for distance in range(1, max_skip_distance + 1):
        skipgrams[distance] = Counter()

    for token in tokens:
        bigrams.update(token[index : index + 2] for index in range(len(token) - 1))
        trigrams.update(token[index : index + 3] for index in range(len(token) - 2))
        for distance in range(1, max_skip_distance + 1):
            window = distance + 2
            skipgrams[distance].update(
                token[index] + token[index + distance + 1]
                for index in range(len(token) - window + 1)
            )

    return CorpusStats(
        normalized_text=normalized,
        total_chars=len(normalized),
        unigrams=dict(unigrams),
        bigrams=dict(bigrams),
        skipgrams={distance: dict(counter) for distance, counter in skipgrams.items()},
        trigrams=dict(trigrams),
    )


@lru_cache(maxsize=32)
def _load_corpus_cached(
    resolved_path: str,
    max_skip_distance: int,
    modified_time_ns: int,
    file_size: int,
) -> CorpusStats:
    del modified_time_ns, file_size
    text = Path(resolved_path).read_text(encoding="utf-8")
    return build_corpus_stats(text, max_skip_distance=max_skip_distance)


def load_corpus(path: str | Path, max_skip_distance: int = 1) -> CorpusStats:
    path = Path(path).resolve()
    if path.suffix.lower() == ".json":
        stat = path.stat()
        return _load_corpus_json_cached(
            str(path),
            max_skip_distance,
            stat.st_mtime_ns,
            stat.st_size,
        )

    preprocessed_path = path.with_suffix(".json")
    if preprocessed_path.exists() and max_skip_distance <= 3:
        json_stat = preprocessed_path.stat()
        return _load_corpus_json_cached(
            str(preprocessed_path),
            max_skip_distance,
            json_stat.st_mtime_ns,
            json_stat.st_size,
        )

    stat = path.stat()
    return _load_corpus_cached(
        str(path),
        max_skip_distance,
        stat.st_mtime_ns,
        stat.st_size,
    )


@lru_cache(maxsize=32)
def _load_corpus_for_chars_cached(
    resolved_path: str,
    allowed_chars: tuple[str, ...],
    max_skip_distance: int,
    modified_time_ns: int,
    file_size: int,
) -> CorpusStats:
    del modified_time_ns, file_size
    text = Path(resolved_path).read_text(encoding="utf-8")
    return build_corpus_stats_for_chars(
        text,
        set(allowed_chars),
        max_skip_distance=max_skip_distance,
    )


def load_corpus_for_chars(
    path: str | Path,
    allowed_chars: set[str],
    max_skip_distance: int = 1,
) -> CorpusStats:
    path = Path(path).resolve()
    stat = path.stat()
    return _load_corpus_for_chars_cached(
        str(path),
        tuple(sorted(allowed_chars)),
        max_skip_distance,
        stat.st_mtime_ns,
        stat.st_size,
    )


@lru_cache(maxsize=32)
def _load_corpus_json_cached(
    resolved_path: str,
    max_skip_distance: int,
    modified_time_ns: int,
    file_size: int,
) -> CorpusStats:
    del modified_time_ns, file_size
    data = json.loads(Path(resolved_path).read_text(encoding="utf-8"))
    return _build_corpus_stats_from_preprocessed_json(data, max_skip_distance=max_skip_distance)


def _build_corpus_stats_from_preprocessed_json(data: dict[str, object], *, max_skip_distance: int) -> CorpusStats:
    if "total_chars" in data:
        return _build_corpus_stats_from_rtkey_json(data, max_skip_distance=max_skip_distance)
    return _build_corpus_stats_from_oxeylyzer_json(data, max_skip_distance=max_skip_distance)


def _build_corpus_stats_from_rtkey_json(data: dict[str, object], *, max_skip_distance: int) -> CorpusStats:
    total_chars = int(data["total_chars"])
    normalized_text = str(data.get("normalized_text", ""))
    unigrams = {str(char): int(count) for char, count in dict(data.get("unigrams", {})).items()}
    bigrams = {str(pair): int(count) for pair, count in dict(data.get("bigrams", {})).items()}
    trigrams = {str(trigram): int(count) for trigram, count in dict(data.get("trigrams", {})).items()}
    raw_skipgrams = dict(data.get("skipgrams", {}))
    skipgrams = {
        int(distance): {str(pair): int(count) for pair, count in dict(skipgram_counts).items()}
        for distance, skipgram_counts in raw_skipgrams.items()
        if int(distance) <= max_skip_distance
    }
    for distance in range(1, max_skip_distance + 1):
        skipgrams.setdefault(distance, {})
    return CorpusStats(
        normalized_text=normalized_text,
        total_chars=total_chars,
        unigrams=unigrams,
        bigrams=bigrams,
        skipgrams=skipgrams,
        trigrams=trigrams,
    )


def _build_corpus_stats_from_oxeylyzer_json(
    data: dict[str, object],
    *,
    max_skip_distance: int,
) -> CorpusStats:
    total_chars = int(data["char_total"])
    total_bigrams = int(data["bigram_total"])
    total_trigrams = int(data["trigram_total"])
    normalized_text = ""
    unigrams = _scaled_counts(dict(data.get("chars", {})), total_chars)
    bigrams = _scaled_counts(dict(data.get("bigrams", {})), total_bigrams)
    trigrams = _scaled_counts(dict(data.get("trigrams", {})), total_trigrams)
    skipgrams: dict[int, dict[str, int]] = {}
    if max_skip_distance >= 1:
        skipgrams[1] = _scaled_counts(dict(data.get("skipgrams", {})), int(data.get("skipgram_total", 0)))
    if max_skip_distance >= 2:
        skipgrams[2] = _scaled_counts(dict(data.get("skipgrams2", {})), int(data.get("skipgram2_total", 0)))
    if max_skip_distance >= 3:
        skipgrams[3] = _scaled_counts(dict(data.get("skipgrams3", {})), int(data.get("skipgram3_total", 0)))
    return CorpusStats(
        normalized_text=normalized_text,
        total_chars=total_chars,
        unigrams=unigrams,
        bigrams=bigrams,
        skipgrams=skipgrams,
        trigrams=trigrams,
    )


def _scaled_counts(values: dict[object, object], total: int) -> dict[str, int]:
    if not values:
        return {}
    if total <= 0:
        return {str(key): int(value) for key, value in values.items()}

    scale = total / 100.0
    counts = {str(key): int(round(float(value) * scale)) for key, value in values.items()}
    current_total = sum(counts.values())
    delta = total - current_total
    if delta:
        # Preserve the corpus total when rounding reconstructed counts.
        first_key = next(iter(counts))
        counts[first_key] += delta
    return counts
