from __future__ import annotations

from dataclasses import dataclass
import math
import random
from itertools import combinations

from rtkey.analyzer import analyze_layout
from rtkey.corpus import CorpusStats
from rtkey.geometry import finger_travel_distance, get_geometry
from rtkey.layouts import MOVABLE_BLANK, build_layout
from rtkey.models import AnalyzerConfig, GeneratedLayout, GenerationResult, Layout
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
        swap_partner_limit: int | None = None,
    ) -> None:
        geometry = get_geometry(layout.geometry)
        supported_positions = set(layout.position_to_char)

        self.base_layout = layout
        self.fixed_position_to_char: dict[str, str] = {}
        self.positions = [
            position
            for row in geometry.rows
            for position in row
            if position in supported_positions
        ]
        self.position_index_by_id = {position: index for index, position in enumerate(self.positions)}
        self.keys = [geometry.keys[position] for position in self.positions]
        self.display_chars = [layout.position_to_char[position] for position in self.positions]
        self.chars = list(range(len(self.positions)))
        self.char_index_by_char = {
            char: self.position_index_by_id[position]
            for char, position in layout.char_to_position.items()
            if char != MOVABLE_BLANK and position in self.position_index_by_id
        }
        self.char_by_index = {index: char for char, index in self.char_index_by_char.items()}
        self.score_offset = config.score_offset
        supported_chars = set(self.char_index_by_char)
        total_unigrams = sum(
            count
            for char, count in corpus.unigrams.items()
            if char in supported_chars
        )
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
        self.swap_partners = self._build_swap_partners(
            corpus,
            config,
            partner_limit=swap_partner_limit,
        )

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

    def _build_swap_partners(
        self,
        corpus: CorpusStats,
        config: AnalyzerConfig,
        *,
        partner_limit: int | None,
    ) -> list[tuple[int, int]]:
        if partner_limit is None or partner_limit <= 0:
            return [
                (first_index, second_index)
                for first_index in range(len(self.chars))
                for second_index in range(first_index + 1, len(self.chars))
            ]

        supported_chars = set(self.char_index_by_char)
        pair_scores: dict[tuple[str, str], float] = {}

        def _pair_key(first: str, second: str) -> tuple[str, str]:
            return (first, second) if first < second else (second, first)

        total_bigrams = sum(
            count
            for pair, count in corpus.bigrams.items()
            if pair[0] in supported_chars and pair[1] in supported_chars and pair[0] != pair[1]
        )
        total_skipgrams = sum(
            count
            for skipgrams in corpus.skipgrams.values()
            for pair, count in skipgrams.items()
            if pair[0] in supported_chars and pair[1] in supported_chars and pair[0] != pair[1]
        )
        total_trigrams = sum(
            count
            for trigram, count in corpus.trigrams.items()
            if all(char in supported_chars for char in trigram)
        )

        if total_bigrams > 0:
            for pair, count in corpus.bigrams.items():
                if pair[0] not in supported_chars or pair[1] not in supported_chars or pair[0] == pair[1]:
                    continue
                pair_key = _pair_key(pair[0], pair[1])
                pair_scores[pair_key] = pair_scores.get(pair_key, 0.0) + count / total_bigrams

        if total_skipgrams > 0:
            for skipgrams in corpus.skipgrams.values():
                for pair, count in skipgrams.items():
                    if pair[0] not in supported_chars or pair[1] not in supported_chars or pair[0] == pair[1]:
                        continue
                    pair_key = _pair_key(pair[0], pair[1])
                    pair_scores[pair_key] = pair_scores.get(pair_key, 0.0) + (
                        config.skip_multiplier * (count / total_skipgrams)
                    )

        if total_trigrams > 0:
            for trigram, count in corpus.trigrams.items():
                if not all(char in supported_chars for char in trigram):
                    continue
                for first, second in combinations(sorted(set(trigram)), 2):
                    pair_key = _pair_key(first, second)
                    pair_scores[pair_key] = pair_scores.get(pair_key, 0.0) + (count / total_trigrams)

        ordered_partners: dict[int, list[int]] = {}
        for char, char_index in self.char_index_by_char.items():
            partners: list[tuple[float, float, str, int]] = []
            for other_char, other_index in self.char_index_by_char.items():
                if other_char == char:
                    continue
                pair_key = _pair_key(char, other_char)
                score = pair_scores.get(pair_key, 0.0)
                partners.append(
                    (
                        score,
                        self.char_unigram_counts[other_index],
                        other_char,
                        other_index,
                    )
                )
            partners.sort(key=lambda item: (-item[0], -item[1], item[2]))
            ordered_partners[char_index] = [item[3] for item in partners[:partner_limit]]

        selected_pairs: set[tuple[int, int]] = set()
        for first_index, partners in ordered_partners.items():
            for second_index in partners:
                if first_index < second_index:
                    selected_pairs.add((first_index, second_index))
                elif second_index < first_index:
                    selected_pairs.add((second_index, first_index))

        return sorted(selected_pairs)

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
                [
                    f"position:{key.id}",
                    (
                        f"finger_travel:{_mirrored_finger_name(key.finger)}",
                        finger_travel_distance(key),
                    ),
                ],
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
        return self.score_mapping(pos_by_char)

    def score_mapping(self, pos_by_char: list[int]) -> float:
        total = self.score_offset
        for entry in self.unigram_entries:
            total += entry.count * self.unigram_scores[pos_by_char[entry.char_index]]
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
        first_char: int,
        second_char: int,
    ) -> float:
        if first_char == second_char:
            return 0.0

        first_pos = pos_by_char[first_char]
        second_pos = pos_by_char[second_char]

        if first_char < second_char:
            affected = self.affected_entries[first_char][second_char]
        else:
            affected = self.affected_entries[second_char][first_char]
        if affected is None:
            return 0.0

        delta = 0.0

        for entry_index in affected.unigram_indices:
            entry = self.unigram_entries[entry_index]
            delta -= entry.count * self.unigram_scores[pos_by_char[entry.char_index]]

        for entry_index in affected.bigram_indices:
            entry = self.bigram_entries[entry_index]
            delta -= entry.count * self.bigram_scores[pos_by_char[entry.first]][pos_by_char[entry.second]]

        for entry_index in affected.skipgram_indices:
            entry = self.skipgram_entries[entry_index]
            matrix = self.skipgram_scores[entry.distance]
            delta -= entry.count * matrix[pos_by_char[entry.first]][pos_by_char[entry.second]]

        for entry_index in affected.trigram_indices:
            entry = self.trigram_entries[entry_index]
            delta -= entry.count * self.trigram_scores[pos_by_char[entry.first]][pos_by_char[entry.second]][pos_by_char[entry.third]]

        # temporarily mutate pos_by_char
        pos_by_char[first_char] = second_pos
        pos_by_char[second_char] = first_pos

        for entry_index in affected.unigram_indices:
            entry = self.unigram_entries[entry_index]
            delta += entry.count * self.unigram_scores[pos_by_char[entry.char_index]]

        for entry_index in affected.bigram_indices:
            entry = self.bigram_entries[entry_index]
            delta += entry.count * self.bigram_scores[pos_by_char[entry.first]][pos_by_char[entry.second]]

        for entry_index in affected.skipgram_indices:
            entry = self.skipgram_entries[entry_index]
            matrix = self.skipgram_scores[entry.distance]
            delta += entry.count * matrix[pos_by_char[entry.first]][pos_by_char[entry.second]]

        for entry_index in affected.trigram_indices:
            entry = self.trigram_entries[entry_index]
            delta += entry.count * self.trigram_scores[pos_by_char[entry.first]][pos_by_char[entry.second]][pos_by_char[entry.third]]

        # revert mutation
        pos_by_char[first_char] = first_pos
        pos_by_char[second_char] = second_pos

        return delta

    def to_layout(self, signature: tuple[int, ...], *, name: str) -> Layout:
        position_to_char = dict(self.fixed_position_to_char)
        for position_index, char_index in enumerate(signature):
            position_to_char[self.positions[position_index]] = self.display_chars[char_index]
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
    swap_partner_limit: int | None = None,
) -> tuple[object, ...]:
    return (
        _layout_cache_key(layout),
        id(corpus),
        _config_cache_key(config),
        trigram_precision,
        swap_partner_limit,
    )


def _get_search_objective(
    layout: Layout,
    corpus: CorpusStats,
    config: AnalyzerConfig,
    *,
    trigram_precision: int | None,
    swap_partner_limit: int | None = None,
) -> tuple[tuple[object, ...], _SearchObjective]:
    cache_key = _search_objective_cache_key(
        layout,
        corpus,
        config,
        trigram_precision=trigram_precision,
        swap_partner_limit=swap_partner_limit,
    )
    cached = _SEARCH_OBJECTIVE_CACHE.get(cache_key)
    if cached is not None:
        return cache_key, cached

    objective = _SearchObjective(
        layout,
        corpus,
        config,
        trigram_precision=trigram_precision,
        swap_partner_limit=swap_partner_limit,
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
    swap_partner_limit: int | None = None,
) -> GenerationResult:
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
        swap_partner_limit=swap_partner_limit,
    )
    locked_chars = parse_locked_characters(base_layout, locked)
    locked_char_indices = {
        objective.char_index_by_char[char]
        for char in locked_chars
        if char in objective.char_index_by_char
    }
    use_char_pairs = swap_partner_limit is not None and swap_partner_limit > 0
    if use_char_pairs:
        possible_swaps = [
            (first_char, second_char)
            for first_char, second_char in objective.swap_partners
            if first_char not in locked_char_indices and second_char not in locked_char_indices
        ]
    else:
        base_signature = objective.base_signature()
        locked_positions = {
            position_index
            for position_index, char_index in enumerate(base_signature)
            if char_index in locked_char_indices
        }
        unlocked_positions = [
            position_index
            for position_index in range(len(base_signature))
            if position_index not in locked_positions
        ]
        possible_swaps = [
            (unlocked_positions[first_index], unlocked_positions[second_index])
            for first_index in range(len(unlocked_positions))
            for second_index in range(first_index + 1, len(unlocked_positions))
        ]

    rng = random.Random(seed)
    results: dict[tuple[int, ...], float] = {}
    tested_signatures: set[tuple[int, ...]] = set()
    exact_score_cache_key_base = (
        _layout_cache_key(base_layout),
        id(corpus),
        _config_cache_key(config),
    )
    base_signature = objective.base_signature()
    results[base_signature] = objective.score_signature(base_signature)
    tested_signatures.add(base_signature)

    if not possible_swaps:
        result = analyze_layout(base_layout, corpus, config)
        _EXACT_LAYOUT_SCORE_CACHE[(exact_score_cache_key_base, base_signature)] = result.total_score
        return GenerationResult(
            entries=[
                GeneratedLayout(
                    layout=objective.to_layout(base_signature, name=f"{base_layout.name}_gen_1"),
                    score=result.total_score,
                )
            ],
            distinct_layouts_tested=len(tested_signatures),
        )

    for restart_index in range(restarts):
        signature = list(base_signature)
        if restart_index > 0:
            unlocked_positions = [
                position_index
                for position_index, char_index in enumerate(signature)
                if char_index not in locked_char_indices
            ]
            shuffled_chars = [signature[position_index] for position_index in unlocked_positions]
            rng.shuffle(shuffled_chars)
            for position_index, char_index in zip(unlocked_positions, shuffled_chars, strict=True):
                signature[position_index] = char_index
        tested_signatures.add(tuple(signature))
        pos_by_char = [0 for _ in objective.chars]
        for position_index, char_index in enumerate(signature):
            pos_by_char[char_index] = position_index
        current_score = objective.score_mapping(pos_by_char)

        best_signature = signature[:]
        best_pos_by_char = pos_by_char[:]
        best_score = current_score

        for step_index in range(steps):
            first_swap, second_swap = possible_swaps[rng.randrange(len(possible_swaps))]
            if use_char_pairs:
                first_char, second_char = first_swap, second_swap
                tested_signatures.add(_swapped_signature_by_chars(signature, pos_by_char, first_char, second_char))
            else:
                first_pos, second_pos = first_swap, second_swap
                first_char = signature[first_pos]
                second_char = signature[second_pos]
                tested_signatures.add(_swapped_signature_by_positions(signature, first_pos, second_pos))
            delta = objective.swap_delta(signature, pos_by_char, first_char, second_char)
            if delta >= 0.0 or _accept_worse_move(
                delta=delta,
                step_index=step_index,
                total_steps=steps,
                rng=rng,
            ):
                _apply_swap(
                    signature,
                    pos_by_char,
                    first_char,
                    second_char,
                )
                current_score += delta
                if current_score > best_score + _EPSILON:
                    best_signature = signature[:]
                    best_pos_by_char = pos_by_char[:]
                    best_score = current_score

        improved_signature, improved_score = _greedy_improve(
            objective,
            best_signature,
            best_pos_by_char,
            best_score,
            possible_swaps,
            tested_signatures,
            use_char_pairs=use_char_pairs,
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
    unique_generated: list[GeneratedLayout] = []
    seen_layouts: set[tuple[tuple[str, str], ...]] = set()
    for entry in generated:
        layout_key = tuple(sorted(entry.layout.position_to_char.items()))
        if layout_key in seen_layouts:
            continue
        seen_layouts.add(layout_key)
        unique_generated.append(entry)
    return GenerationResult(
        entries=[
            GeneratedLayout(
                layout=build_layout(
                    name=f"{base_layout.name}_gen_{rank}",
                    geometry_name=entry.layout.geometry,
                    position_to_char=entry.layout.position_to_char,
                ),
                score=entry.score,
            )
            for rank, entry in enumerate(unique_generated[:top_n], start=1)
        ],
        distinct_layouts_tested=len(tested_signatures),
    )


def _bucket_score(
    buckets: list[str | tuple[str, float]],
    config: AnalyzerConfig,
    denominator: int,
) -> float:
    if denominator == 0:
        return 0.0
    total = 0.0
    for bucket in buckets:
        if isinstance(bucket, tuple):
            bucket_name, factor = bucket
            total += resolve_weight(bucket_name, config) * factor
        else:
            total += resolve_weight(bucket, config)
    return total / denominator





def _apply_swap(
    signature: list[int],
    pos_by_char: list[int],
    first_char: int,
    second_char: int,
) -> None:
    first_pos = pos_by_char[first_char]
    second_pos = pos_by_char[second_char]
    signature[first_pos], signature[second_pos] = second_char, first_char
    pos_by_char[first_char], pos_by_char[second_char] = second_pos, first_pos


def _swapped_signature_by_chars(
    signature: list[int],
    pos_by_char: list[int],
    first_char: int,
    second_char: int,
) -> tuple[int, ...]:
    swapped = list(signature)
    first_pos = pos_by_char[first_char]
    second_pos = pos_by_char[second_char]
    swapped[first_pos], swapped[second_pos] = swapped[second_pos], swapped[first_pos]
    return tuple(swapped)


def _swapped_signature_by_positions(
    signature: list[int],
    first_pos: int,
    second_pos: int,
) -> tuple[int, ...]:
    swapped = list(signature)
    swapped[first_pos], swapped[second_pos] = swapped[second_pos], swapped[first_pos]
    return tuple(swapped)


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
    score: float,
    possible_swaps: list[tuple[int, int]],
    tested_signatures: set[tuple[int, ...]],
    *,
    use_char_pairs: bool,
) -> tuple[list[int], float]:
    signature = signature[:]
    pos_by_char = pos_by_char[:]
    while True:
        best_delta = 0.0
        best_swap: tuple[int, int] | None = None
        for first_swap, second_swap in possible_swaps:
            if use_char_pairs:
                first_char = first_swap
                second_char = second_swap
                tested_signatures.add(_swapped_signature_by_chars(signature, pos_by_char, first_char, second_char))
            else:
                first_char = signature[first_swap]
                second_char = signature[second_swap]
                tested_signatures.add(_swapped_signature_by_positions(signature, first_swap, second_swap))
            delta = objective.swap_delta(signature, pos_by_char, first_char, second_char)
            if delta > best_delta + _EPSILON:
                best_delta = delta
                best_swap = (first_swap, second_swap)
        if best_swap is None:
            return signature, score
        if use_char_pairs:
            _apply_swap(signature, pos_by_char, best_swap[0], best_swap[1])
        else:
            first_char = signature[best_swap[0]]
            second_char = signature[best_swap[1]]
            _apply_swap(signature, pos_by_char, first_char, second_char)
        score += best_delta
