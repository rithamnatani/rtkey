from __future__ import annotations

from dataclasses import dataclass
import math
import random

from rtkey.analyzer import analyze_layout
from rtkey.corpus import CorpusStats
from rtkey.geometry import get_geometry
from rtkey.layouts import build_layout
from rtkey.models import AnalyzerConfig, GeneratedLayout, Layout
from rtkey.patterns import (
    buckets_for_key_bigram,
    buckets_for_key_skipgram,
    buckets_for_key_trigram,
)
from rtkey.scoring import resolve_weight


_EPSILON = 1e-12


@dataclass(frozen=True)
class _BigramEntry:
    first: int
    second: int
    count: int


@dataclass(frozen=True)
class _SkipgramEntry:
    first: int
    second: int
    count: int
    distance: int


@dataclass(frozen=True)
class _TrigramEntry:
    first: int
    second: int
    third: int
    count: int


@dataclass(frozen=True)
class _UnigramEntry:
    char_index: int
    count: int


@dataclass(frozen=True)
class _AffectedEntries:
    unigram_indices: tuple[int, ...]
    bigram_indices: tuple[int, ...]
    skipgram_indices: tuple[int, ...]
    trigram_indices: tuple[int, ...]


_SEARCH_OBJECTIVE_CACHE: dict[tuple[object, ...], "_SearchObjective"] = {}
_EXACT_LAYOUT_SCORE_CACHE: dict[tuple[object, ...], float] = {}


def _mirrored_finger_name(finger: str) -> str:
    return finger.split("_", 1)[1]


class _SearchObjective:
    def __init__(
        self,
        layout: Layout,
        corpus: CorpusStats,
        config: AnalyzerConfig,
        *,
        trigram_precision: int | None,
    ) -> None:
        geometry = get_geometry(layout.geometry)
        supported_positions = set(layout.char_to_position.values())

        self.base_layout = layout
        self.fixed_position_to_char = {
            position: char
            for position, char in layout.position_to_char.items()
            if position not in supported_positions
        }
        self.positions = [
            position
            for row in geometry.rows
            for position in row
            if position in supported_positions
        ]
        self.position_index_by_id = {position: index for index, position in enumerate(self.positions)}
        self.keys = [geometry.keys[position] for position in self.positions]
        self.chars = [layout.position_to_char[position] for position in self.positions]
        self.char_index_by_char = {char: index for index, char in enumerate(self.chars)}
        self.score_offset = config.score_offset
        self.fingers = sorted({_mirrored_finger_name(key.finger) for key in self.keys})
        self.finger_index_by_name = {finger: index for index, finger in enumerate(self.fingers)}
        self.position_finger_indices = [
            self.finger_index_by_name[_mirrored_finger_name(key.finger)]
            for key in self.keys
        ]

        supported_chars = set(self.char_index_by_char)
        total_unigrams = sum(
            count
            for char, count in corpus.unigrams.items()
            if char in supported_chars
        )
        self.total_unigrams = total_unigrams
        self.finger_overload_weights = [
            resolve_weight(f"finger_overload_unigram:{finger}", config)
            for finger in self.fingers
        ]
        total_bigrams = sum(
            count
            for pair, count in corpus.bigrams.items()
            if pair[0] in supported_chars and pair[1] in supported_chars
        )
        total_skipgrams = sum(
            count
            for skipgrams in corpus.skipgrams.values()
            for pair, count in skipgrams.items()
            if pair[0] in supported_chars and pair[1] in supported_chars
        )
        filtered_trigrams = [
            (trigram, count)
            for trigram, count in corpus.trigrams.items()
            if all(char in supported_chars for char in trigram)
        ]
        filtered_trigrams.sort(key=lambda item: (-item[1], item[0]))
        if trigram_precision is not None and trigram_precision > 0:
            filtered_trigrams = filtered_trigrams[:trigram_precision]
        total_trigrams = sum(count for _, count in filtered_trigrams)

        self.unigram_scores = self._build_unigram_scores(config, total_unigrams)
        self.bigram_scores = self._build_bigram_scores(config, total_bigrams)
        self.skipgram_scores = self._build_skipgram_scores(config, total_skipgrams, corpus.skipgrams)
        self.trigram_scores = self._build_trigram_scores(config, total_trigrams)

        self.unigram_entries: list[_UnigramEntry] = []
        self.bigram_entries: list[_BigramEntry] = []
        self.skipgram_entries: list[_SkipgramEntry] = []
        self.trigram_entries: list[_TrigramEntry] = []
        self.unigram_entry_indices = [[] for _ in self.chars]
        self.bigram_entry_indices = [[] for _ in self.chars]
        self.skipgram_entry_indices = [[] for _ in self.chars]
        self.trigram_entry_indices = [[] for _ in self.chars]

        for char, count in corpus.unigrams.items():
            if char not in supported_chars:
                continue
            char_index = self.char_index_by_char[char]
            entry_index = len(self.unigram_entries)
            self.unigram_entries.append(_UnigramEntry(char_index=char_index, count=count))
            self.unigram_entry_indices[char_index].append(entry_index)
        self.char_unigram_counts = [0 for _ in self.chars]
        for entry in self.unigram_entries:
            self.char_unigram_counts[entry.char_index] += entry.count

        for pair, count in corpus.bigrams.items():
            if pair[0] not in supported_chars or pair[1] not in supported_chars:
                continue
            first = self.char_index_by_char[pair[0]]
            second = self.char_index_by_char[pair[1]]
            entry_index = len(self.bigram_entries)
            self.bigram_entries.append(_BigramEntry(first=first, second=second, count=count))
            for char_index in {first, second}:
                self.bigram_entry_indices[char_index].append(entry_index)

        for distance, skipgrams in corpus.skipgrams.items():
            for pair, count in skipgrams.items():
                if pair[0] not in supported_chars or pair[1] not in supported_chars:
                    continue
                first = self.char_index_by_char[pair[0]]
                second = self.char_index_by_char[pair[1]]
                entry_index = len(self.skipgram_entries)
                self.skipgram_entries.append(
                    _SkipgramEntry(first=first, second=second, count=count, distance=distance)
                )
                for char_index in {first, second}:
                    self.skipgram_entry_indices[char_index].append(entry_index)

        for trigram, count in filtered_trigrams:
            first = self.char_index_by_char[trigram[0]]
            second = self.char_index_by_char[trigram[1]]
            third = self.char_index_by_char[trigram[2]]
            entry_index = len(self.trigram_entries)
            self.trigram_entries.append(
                _TrigramEntry(first=first, second=second, third=third, count=count)
            )
            for char_index in {first, second, third}:
                self.trigram_entry_indices[char_index].append(entry_index)

        self.affected_entries = self._build_affected_entries()

    def _build_bigram_scores(self, config: AnalyzerConfig, denominator: int) -> list[list[float]]:
        scores = [[0.0 for _ in self.positions] for _ in self.positions]
        if denominator == 0:
            return scores
        for first_index, first_key in enumerate(self.keys):
            for second_index, second_key in enumerate(self.keys):
                scores[first_index][second_index] = _bucket_score(
                    buckets_for_key_bigram(first_key, second_key),
                    config,
                    denominator,
                )
        return scores

    def _build_unigram_scores(self, config: AnalyzerConfig, denominator: int) -> list[float]:
        scores = [0.0 for _ in self.positions]
        if denominator == 0:
            return scores
        for position_index, key in enumerate(self.keys):
            scores[position_index] = _bucket_score(
                [f"position_usage_unigram:{key.id}"],
                config,
                denominator,
            )
        return scores

    def _build_skipgram_scores(
        self,
        config: AnalyzerConfig,
        denominator: int,
        skipgram_map: dict[int, dict[str, int]],
    ) -> dict[int, list[list[float]]]:
        scores: dict[int, list[list[float]]] = {}
        for distance in skipgram_map:
            matrix = [[0.0 for _ in self.positions] for _ in self.positions]
            if denominator:
                for first_index, first_key in enumerate(self.keys):
                    for second_index, second_key in enumerate(self.keys):
                        matrix[first_index][second_index] = _bucket_score(
                            buckets_for_key_skipgram(first_key, second_key, distance),
                            config,
                            denominator,
                        )
            scores[distance] = matrix
        return scores

    def _build_trigram_scores(self, config: AnalyzerConfig, denominator: int) -> list[list[list[float]]]:
        scores = [
            [[0.0 for _ in self.positions] for _ in self.positions]
            for _ in self.positions
        ]
        if denominator == 0:
            return scores
        for first_index, first_key in enumerate(self.keys):
            for second_index, second_key in enumerate(self.keys):
                for third_index, third_key in enumerate(self.keys):
                    scores[first_index][second_index][third_index] = _bucket_score(
                        buckets_for_key_trigram([first_key, second_key, third_key]),
                        config,
                        denominator,
                    )
        return scores

    def _build_affected_entries(self) -> list[list[_AffectedEntries | None]]:
        size = len(self.chars)
        affected_entries: list[list[_AffectedEntries | None]] = [
            [None for _ in range(size)]
            for _ in range(size)
        ]
        for first_char in range(size):
            for second_char in range(first_char + 1, size):
                affected_entries[first_char][second_char] = _AffectedEntries(
                    unigram_indices=tuple(
                        sorted(set(self.unigram_entry_indices[first_char]) | set(self.unigram_entry_indices[second_char]))
                    ),
                    bigram_indices=tuple(
                        sorted(set(self.bigram_entry_indices[first_char]) | set(self.bigram_entry_indices[second_char]))
                    ),
                    skipgram_indices=tuple(
                        sorted(set(self.skipgram_entry_indices[first_char]) | set(self.skipgram_entry_indices[second_char]))
                    ),
                    trigram_indices=tuple(
                        sorted(set(self.trigram_entry_indices[first_char]) | set(self.trigram_entry_indices[second_char]))
                    ),
                )
        return affected_entries

    def base_signature(self) -> tuple[int, ...]:
        return tuple(range(len(self.positions)))

    def score_signature(self, signature: tuple[int, ...]) -> float:
        pos_by_char = [0 for _ in self.chars]
        for position_index, char_index in enumerate(signature):
            pos_by_char[char_index] = position_index
        return self.score_mapping(pos_by_char, self.finger_loads_for_mapping(pos_by_char))

    def finger_loads_for_mapping(self, pos_by_char: list[int]) -> list[int]:
        finger_loads = [0 for _ in self.fingers]
        for entry in self.unigram_entries:
            finger_index = self.position_finger_indices[pos_by_char[entry.char_index]]
            finger_loads[finger_index] += entry.count
        return finger_loads

    def score_mapping(self, pos_by_char: list[int], finger_loads: list[int] | None = None) -> float:
        total = self.score_offset
        for entry in self.unigram_entries:
            total += entry.count * self.unigram_scores[pos_by_char[entry.char_index]]
        total += self._finger_overload_score(finger_loads or self.finger_loads_for_mapping(pos_by_char))
        for entry in self.bigram_entries:
            total += entry.count * self.bigram_scores[pos_by_char[entry.first]][pos_by_char[entry.second]]
        for entry in self.skipgram_entries:
            total += entry.count * self.skipgram_scores[entry.distance][pos_by_char[entry.first]][pos_by_char[entry.second]]
        for entry in self.trigram_entries:
            total += entry.count * self.trigram_scores[pos_by_char[entry.first]][pos_by_char[entry.second]][pos_by_char[entry.third]]
        return total

    def swap_delta(
        self,
        signature: list[int],
        pos_by_char: list[int],
        finger_loads: list[int],
        first_pos: int,
        second_pos: int,
    ) -> float:
        first_char = signature[first_pos]
        second_char = signature[second_pos]
        if first_char == second_char:
            return 0.0

        if first_char < second_char:
            affected = self.affected_entries[first_char][second_char]
        else:
            affected = self.affected_entries[second_char][first_char]
        if affected is None:
            return 0.0

        delta = 0.0
        first_finger = self.position_finger_indices[first_pos]
        second_finger = self.position_finger_indices[second_pos]
        if first_finger != second_finger:
            first_count = self.char_unigram_counts[first_char]
            second_count = self.char_unigram_counts[second_char]
            old_first = finger_loads[first_finger]
            old_second = finger_loads[second_finger]
            new_first = old_first - first_count + second_count
            new_second = old_second - second_count + first_count
            delta += self._single_finger_overload_score(first_finger, new_first)
            delta -= self._single_finger_overload_score(first_finger, old_first)
            delta += self._single_finger_overload_score(second_finger, new_second)
            delta -= self._single_finger_overload_score(second_finger, old_second)

        for entry_index in affected.unigram_indices:
            entry = self.unigram_entries[entry_index]
            old_score = self.unigram_scores[pos_by_char[entry.char_index]]
            new_score = self.unigram_scores[
                _swapped_position(pos_by_char, entry.char_index, first_char, second_char, first_pos, second_pos)
            ]
            delta += entry.count * (new_score - old_score)

        for entry_index in affected.bigram_indices:
            entry = self.bigram_entries[entry_index]
            old_score = self.bigram_scores[pos_by_char[entry.first]][pos_by_char[entry.second]]
            new_score = self.bigram_scores[
                _swapped_position(pos_by_char, entry.first, first_char, second_char, first_pos, second_pos)
            ][
                _swapped_position(pos_by_char, entry.second, first_char, second_char, first_pos, second_pos)
            ]
            delta += entry.count * (new_score - old_score)

        for entry_index in affected.skipgram_indices:
            entry = self.skipgram_entries[entry_index]
            matrix = self.skipgram_scores[entry.distance]
            old_score = matrix[pos_by_char[entry.first]][pos_by_char[entry.second]]
            new_score = matrix[
                _swapped_position(pos_by_char, entry.first, first_char, second_char, first_pos, second_pos)
            ][
                _swapped_position(pos_by_char, entry.second, first_char, second_char, first_pos, second_pos)
            ]
            delta += entry.count * (new_score - old_score)

        for entry_index in affected.trigram_indices:
            entry = self.trigram_entries[entry_index]
            old_score = self.trigram_scores[pos_by_char[entry.first]][pos_by_char[entry.second]][pos_by_char[entry.third]]
            new_score = self.trigram_scores[
                _swapped_position(pos_by_char, entry.first, first_char, second_char, first_pos, second_pos)
            ][
                _swapped_position(pos_by_char, entry.second, first_char, second_char, first_pos, second_pos)
            ][
                _swapped_position(pos_by_char, entry.third, first_char, second_char, first_pos, second_pos)
            ]
            delta += entry.count * (new_score - old_score)

        return delta

    def _single_finger_overload_score(self, finger_index: int, load: int | float) -> float:
        if self.total_unigrams == 0:
            return 0.0
        return (load / self.total_unigrams) * self.finger_overload_weights[finger_index]

    def _finger_overload_score(self, finger_loads: list[int]) -> float:
        return sum(
            self._single_finger_overload_score(finger_index, load)
            for finger_index, load in enumerate(finger_loads)
        )

    def to_layout(self, signature: tuple[int, ...], *, name: str) -> Layout:
        position_to_char = dict(self.fixed_position_to_char)
        for position_index, char_index in enumerate(signature):
            position_to_char[self.positions[position_index]] = self.chars[char_index]
        return build_layout(
            name=name,
            geometry_name=self.base_layout.geometry,
            position_to_char=position_to_char,
        )


def _config_cache_key(config: AnalyzerConfig) -> tuple[object, ...]:
    return (
        config.max_skip_distance,
        config.report_top_n,
        config.score_offset,
        config.skip_multiplier,
        tuple(sorted(config.category_weights.items())),
        tuple(sorted(config.exact_weights.items())),
    )


def _layout_cache_key(layout: Layout) -> tuple[object, ...]:
    return (
        layout.name,
        layout.geometry,
        tuple(sorted(layout.position_to_char.items())),
    )


def _search_objective_cache_key(
    layout: Layout,
    corpus: CorpusStats,
    config: AnalyzerConfig,
    *,
    trigram_precision: int | None,
) -> tuple[object, ...]:
    return (
        _layout_cache_key(layout),
        id(corpus),
        _config_cache_key(config),
        trigram_precision,
    )


def _get_search_objective(
    layout: Layout,
    corpus: CorpusStats,
    config: AnalyzerConfig,
    *,
    trigram_precision: int | None,
) -> tuple[tuple[object, ...], _SearchObjective]:
    cache_key = _search_objective_cache_key(
        layout,
        corpus,
        config,
        trigram_precision=trigram_precision,
    )
    cached = _SEARCH_OBJECTIVE_CACHE.get(cache_key)
    if cached is not None:
        return cache_key, cached

    objective = _SearchObjective(
        layout,
        corpus,
        config,
        trigram_precision=trigram_precision,
    )
    _SEARCH_OBJECTIVE_CACHE[cache_key] = objective
    return cache_key, objective


def parse_locked_characters(layout: Layout, value: str | None) -> set[str]:
    if not value:
        return set()
    locked_chars = {char for char in value if not char.isspace()}
    available_chars = set(layout.position_to_char.values())
    missing = sorted(char for char in locked_chars if char not in available_chars)
    if missing:
        joined = ", ".join(repr(char) for char in missing)
        raise ValueError(f"Locked keys are not present in layout '{layout.name}': {joined}")
    return locked_chars


def generate_layouts(
    base_layout: Layout,
    corpus: CorpusStats,
    config: AnalyzerConfig,
    *,
    locked: str | None = None,
    steps: int = 400,
    restarts: int = 12,
    top_n: int = 3,
    seed: int | None = None,
    trigram_precision: int | None = 1000,
) -> list[GeneratedLayout]:
    if steps <= 0:
        raise ValueError("Generation steps must be greater than zero.")
    if restarts <= 0:
        raise ValueError("Generation restarts must be greater than zero.")
    if top_n <= 0:
        raise ValueError("Generation result count must be greater than zero.")

    _, objective = _get_search_objective(
        base_layout,
        corpus,
        config,
        trigram_precision=trigram_precision,
    )
    locked_chars = parse_locked_characters(base_layout, locked)
    locked_positions = {
        objective.position_index_by_id[position]
        for position, char in base_layout.position_to_char.items()
        if char in locked_chars and position in objective.position_index_by_id
    }
    unlocked_positions = [
        position_index
        for position_index in range(len(objective.positions))
        if position_index not in locked_positions
    ]
    possible_swaps = [
        (unlocked_positions[first_index], unlocked_positions[second_index])
        for first_index in range(len(unlocked_positions))
        for second_index in range(first_index + 1, len(unlocked_positions))
    ]

    rng = random.Random(seed)
    results: dict[tuple[int, ...], float] = {}
    exact_score_cache_key_base = (
        _layout_cache_key(base_layout),
        id(corpus),
        _config_cache_key(config),
    )
    base_signature = objective.base_signature()
    results[base_signature] = objective.score_signature(base_signature)

    if not possible_swaps:
        result = analyze_layout(base_layout, corpus, config)
        _EXACT_LAYOUT_SCORE_CACHE[(exact_score_cache_key_base, base_signature)] = result.total_score
        return [
            GeneratedLayout(
                layout=objective.to_layout(base_signature, name=f"{base_layout.name}_gen_1"),
                score=result.total_score,
            )
        ]

    for restart_index in range(restarts):
        signature = list(base_signature)
        if restart_index > 0:
            shuffled_chars = [signature[position_index] for position_index in unlocked_positions]
            rng.shuffle(shuffled_chars)
            for position_index, char_index in zip(unlocked_positions, shuffled_chars, strict=True):
                signature[position_index] = char_index
        pos_by_char = [0 for _ in objective.chars]
        for position_index, char_index in enumerate(signature):
            pos_by_char[char_index] = position_index
        finger_loads = objective.finger_loads_for_mapping(pos_by_char)
        current_score = objective.score_mapping(pos_by_char, finger_loads)

        best_signature = signature[:]
        best_pos_by_char = pos_by_char[:]
        best_finger_loads = finger_loads[:]
        best_score = current_score

        for step_index in range(steps):
            first_pos, second_pos = possible_swaps[rng.randrange(len(possible_swaps))]
            delta = objective.swap_delta(signature, pos_by_char, finger_loads, first_pos, second_pos)
            if delta >= 0.0 or _accept_worse_move(
                delta=delta,
                step_index=step_index,
                total_steps=steps,
                rng=rng,
            ):
                _apply_swap(
                    signature,
                    pos_by_char,
                    finger_loads,
                    objective.char_unigram_counts,
                    objective.position_finger_indices,
                    first_pos,
                    second_pos,
                )
                current_score += delta
                if current_score > best_score + _EPSILON:
                    best_signature = signature[:]
                    best_pos_by_char = pos_by_char[:]
                    best_finger_loads = finger_loads[:]
                    best_score = current_score

        improved_signature, improved_score = _greedy_improve(
            objective,
            best_signature,
            best_pos_by_char,
            best_finger_loads,
            best_score,
            possible_swaps,
        )
        signature_key = tuple(improved_signature)
        previous_score = results.get(signature_key)
        if previous_score is None or improved_score > previous_score + _EPSILON:
            results[signature_key] = improved_score

    candidate_limit = max(top_n * 4, top_n)
    ranked_results = sorted(results.items(), key=lambda item: (-item[1], item[0]))[:candidate_limit]
    generated: list[GeneratedLayout] = []
    for signature, _ in ranked_results:
        layout = objective.to_layout(signature, name=base_layout.name)
        exact_cache_key = (exact_score_cache_key_base, signature)
        score = _EXACT_LAYOUT_SCORE_CACHE.get(exact_cache_key)
        if score is None:
            score = analyze_layout(layout, corpus, config).total_score
            _EXACT_LAYOUT_SCORE_CACHE[exact_cache_key] = score
        generated.append(
            GeneratedLayout(
                layout=layout,
                score=score,
            )
        )
    generated.sort(
        key=lambda entry: (
            -entry.score,
            tuple(entry.layout.position_to_char.get(position, "") for position in objective.positions),
        )
    )
    return [
        GeneratedLayout(
            layout=build_layout(
                name=f"{base_layout.name}_gen_{rank}",
                geometry_name=entry.layout.geometry,
                position_to_char=entry.layout.position_to_char,
            ),
            score=entry.score,
        )
        for rank, entry in enumerate(generated[:top_n], start=1)
    ]


def _bucket_score(buckets: list[str], config: AnalyzerConfig, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return sum(resolve_weight(bucket, config) for bucket in buckets) / denominator


def _swapped_position(
    pos_by_char: list[int],
    char_index: int,
    first_char: int,
    second_char: int,
    first_pos: int,
    second_pos: int,
) -> int:
    if char_index == first_char:
        return second_pos
    if char_index == second_char:
        return first_pos
    return pos_by_char[char_index]


def _apply_swap(
    signature: list[int],
    pos_by_char: list[int],
    finger_loads: list[int],
    char_unigram_counts: list[int],
    position_finger_indices: list[int],
    first_pos: int,
    second_pos: int,
) -> None:
    first_char = signature[first_pos]
    second_char = signature[second_pos]
    first_finger = position_finger_indices[first_pos]
    second_finger = position_finger_indices[second_pos]
    signature[first_pos], signature[second_pos] = second_char, first_char
    pos_by_char[first_char], pos_by_char[second_char] = second_pos, first_pos
    if first_finger != second_finger:
        first_count = char_unigram_counts[first_char]
        second_count = char_unigram_counts[second_char]
        finger_loads[first_finger] = finger_loads[first_finger] - first_count + second_count
        finger_loads[second_finger] = finger_loads[second_finger] - second_count + first_count


def _accept_worse_move(
    *,
    delta: float,
    step_index: int,
    total_steps: int,
    rng: random.Random,
) -> bool:
    if total_steps <= 1:
        temperature = 0.0005
    else:
        progress = step_index / (total_steps - 1)
        temperature = 0.025 * ((0.0005 / 0.025) ** progress)
    if temperature <= 0.0:
        return False
    return rng.random() < math.exp(delta / temperature)


def _greedy_improve(
    objective: _SearchObjective,
    signature: list[int],
    pos_by_char: list[int],
    finger_loads: list[int],
    score: float,
    possible_swaps: list[tuple[int, int]],
) -> tuple[list[int], float]:
    signature = signature[:]
    pos_by_char = pos_by_char[:]
    finger_loads = finger_loads[:]
    while True:
        best_delta = 0.0
        best_swap: tuple[int, int] | None = None
        for first_pos, second_pos in possible_swaps:
            delta = objective.swap_delta(signature, pos_by_char, finger_loads, first_pos, second_pos)
            if delta > best_delta + _EPSILON:
                best_delta = delta
                best_swap = (first_pos, second_pos)
        if best_swap is None:
            return signature, score
        _apply_swap(
            signature,
            pos_by_char,
            finger_loads,
            objective.char_unigram_counts,
            objective.position_finger_indices,
            best_swap[0],
            best_swap[1],
        )
        score += best_delta
