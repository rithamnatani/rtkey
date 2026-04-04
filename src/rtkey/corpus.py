from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

from rtkey.models import CorpusStats


def normalize_corpus_text(text: str) -> str:
    return "".join(_normalize_char(char) for char in text if _is_corpus_char(char))


def _is_corpus_char(char: str) -> bool:
    return char.isalpha() or (char.isprintable() and not char.isspace() and not char.isdigit())


def _normalize_char(char: str) -> str:
    return char.lower() if char.isalpha() else char


def _corpus_tokens(text: str) -> list[str]:
    return _tokens_from_text(text, _is_corpus_char)


def build_corpus_stats_for_chars(
    text: str,
    allowed_chars: set[str],
    max_skip_distance: int = 1,
) -> CorpusStats:
    normalized_allowed = {_normalize_char(char) for char in allowed_chars}
    if not normalized_allowed:
        raise ValueError("Allowed character set cannot be empty.")

    return _build_corpus_stats_from_tokens(
        _tokens_from_text(
            text,
            lambda char: _normalize_char(char) in normalized_allowed,
        ),
        max_skip_distance=max_skip_distance,
    )


def _tokens_from_text(text: str, include_char: Callable[[str], bool]) -> list[str]:
    tokens: list[str] = []
    current: list[str] = []
    for char in text:
        if include_char(char):
            current.append(_normalize_char(char))
        elif current:
            tokens.append("".join(current))
            current = []
    if current:
        tokens.append("".join(current))
    return tokens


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
