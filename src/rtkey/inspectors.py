from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from rtkey.corpus import CorpusStats
from rtkey.models import Layout
from rtkey.patterns import FINGER_RANK, key_for_char
from rtkey.reporting import (
    _has_same_finger_repeat,
    _is_bad_lateral_stretch_pair,
    _is_bad_gap_scissor_pair,
    _is_bad_redirect,
    _is_bad_same_finger,
    _is_bad_scissor_pair,
    _is_bad_skip_scissor_pair,
    _is_lateral_stretch_pair,
    _is_redirect,
    _is_skip_scissor_pair,
)


@dataclass(frozen=True)
class PatternItem:
    pattern: str
    count: int
    percent: float


@dataclass(frozen=True)
class PatternSection:
    title: str
    items: list[PatternItem]


DISPLAY_LIMIT = 5


def collect_sfb_sections(layout: Layout, corpus: CorpusStats) -> list[PatternSection]:
    pairs: Counter[str] = Counter()
    bad_pairs: Counter[str] = Counter()
    total = 0

    for pair, count in corpus.bigrams.items():
        if any(char not in layout.char_to_position for char in pair):
            continue
        total += count
        if pair[0] == pair[1]:
            continue
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if first.finger != second.finger:
            continue
        pairs[pair] += count
        if _is_bad_same_finger(first, second):
            bad_pairs[pair] += count

    return [
        PatternSection("Top SFBs", _sorted_items(pairs, DISPLAY_LIMIT, total)),
        PatternSection("Top Bad SFBs", _sorted_items(bad_pairs, DISPLAY_LIMIT, total)),
    ]


def collect_sfs_sections(layout: Layout, corpus: CorpusStats) -> list[PatternSection]:
    pairs: Counter[str] = Counter()
    bad_pairs: Counter[str] = Counter()
    total = 0

    for pair, count in corpus.skipgrams.get(1, {}).items():
        if any(char not in layout.char_to_position for char in pair):
            continue
        total += count
        if pair[0] == pair[1]:
            continue
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if first.finger != second.finger:
            continue
        pairs[pair] += count
        if _is_bad_same_finger(first, second):
            bad_pairs[pair] += count

    return [
        PatternSection("Top SFSs", _sorted_items(pairs, DISPLAY_LIMIT, total)),
        PatternSection("Top Bad SFSs", _sorted_items(bad_pairs, DISPLAY_LIMIT, total)),
    ]


def collect_redirect_sections(layout: Layout, corpus: CorpusStats) -> list[PatternSection]:
    trigrams: Counter[str] = Counter()
    bad_trigrams: Counter[str] = Counter()
    total = 0

    for trigram, count in corpus.trigrams.items():
        if any(char not in layout.char_to_position for char in trigram):
            continue
        total += count
        keys = [key_for_char(layout, char) for char in trigram]
        if len({key.hand for key in keys}) != 1:
            continue
        fingers = [key.finger for key in keys]
        if _has_same_finger_repeat(fingers):
            continue
        ranks = [FINGER_RANK[finger] for finger in fingers]
        if not _is_redirect(ranks):
            continue
        trigrams[trigram] += count
        if _is_bad_redirect(keys):
            bad_trigrams[trigram] += count

    return [
        PatternSection("Top Redirects", _sorted_items(trigrams, DISPLAY_LIMIT, total)),
        PatternSection("Top Bad Redirects", _sorted_items(bad_trigrams, DISPLAY_LIMIT, total)),
    ]


def collect_lsb_sections(layout: Layout, corpus: CorpusStats) -> list[PatternSection]:
    pairs: Counter[str] = Counter()
    bad_pairs: Counter[str] = Counter()
    total = 0

    for pair, count in corpus.bigrams.items():
        if any(char not in layout.char_to_position for char in pair):
            continue
        total += count
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if not _is_lateral_stretch_pair(first, second):
            continue
        pairs[pair] += count
        if _is_bad_lateral_stretch_pair(first, second):
            bad_pairs[pair] += count

    return [
        PatternSection("Top LSBs", _sorted_items(pairs, DISPLAY_LIMIT, total)),
        PatternSection("Top Bad LSBs", _sorted_items(bad_pairs, DISPLAY_LIMIT, total)),
    ]


def collect_skip_scissor_sections(layout: Layout, corpus: CorpusStats) -> list[PatternSection]:
    pairs: Counter[str] = Counter()
    bad_pairs: Counter[str] = Counter()
    red_pairs: Counter[str] = Counter()
    alt_pairs: Counter[str] = Counter()
    total = 0

    for pair, count in corpus.skipgrams.get(1, {}).items():
        if any(char not in layout.char_to_position for char in pair):
            continue
        total += count
        if pair[0] == pair[1]:
            continue
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if not _is_skip_scissor_pair(first, second):
            continue
        pairs[pair] += count
        if _is_bad_skip_scissor_pair(first, second):
            bad_pairs[pair] += count

    for trigram, count in corpus.trigrams.items():
        if any(char not in layout.char_to_position for char in trigram):
            continue
        if trigram[0] == trigram[2]:
            continue
        first = key_for_char(layout, trigram[0])
        third = key_for_char(layout, trigram[2])
        if not _is_skip_scissor_pair(first, third):
            continue
        hands = [key_for_char(layout, char).hand for char in trigram]
        if hands[0] == hands[1] == hands[2]:
            red_pairs[trigram[0] + trigram[2]] += count
        elif hands[0] != hands[1] and hands[0] == hands[2]:
            alt_pairs[trigram[0] + trigram[2]] += count

    return [
        PatternSection("Top Skip Scissors", _sorted_items(pairs, DISPLAY_LIMIT, total)),
        PatternSection("Top Bad Skip Scissors", _sorted_items(bad_pairs, DISPLAY_LIMIT, total)),
        PatternSection("Top Red Skip Scissors", _sorted_items(red_pairs, DISPLAY_LIMIT, total)),
        PatternSection("Top Alt Skip Scissors", _sorted_items(alt_pairs, DISPLAY_LIMIT, total)),
    ]


def collect_scissor_sections(layout: Layout, corpus: CorpusStats) -> list[PatternSection]:
    bad_scissors: Counter[str] = Counter()
    full_scissors: Counter[str] = Counter()
    bad_full_scissors: Counter[str] = Counter()
    half_scissors: Counter[str] = Counter()
    bad_half_scissors: Counter[str] = Counter()
    full_gap_scissors: Counter[str] = Counter()
    bad_full_gap_scissors: Counter[str] = Counter()
    half_gap_scissors: Counter[str] = Counter()
    bad_half_gap_scissors: Counter[str] = Counter()
    total = 0

    for pair, count in corpus.bigrams.items():
        if any(char not in layout.char_to_position for char in pair):
            continue
        total += count
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if first.hand != second.hand or first.finger == second.finger:
            continue
        if _is_lateral_stretch_pair(first, second):
            continue

        finger_gap = abs(FINGER_RANK[first.finger] - FINGER_RANK[second.finger])
        row_gap = abs(first.row - second.row)

        if finger_gap == 1 and row_gap > 0:
            if row_gap == 1:
                half_scissors[pair] += count
                if _is_bad_scissor_pair(first, second):
                    bad_scissors[pair] += count
                    bad_half_scissors[pair] += count
            else:
                full_scissors[pair] += count
                if _is_bad_scissor_pair(first, second):
                    bad_scissors[pair] += count
                    bad_full_scissors[pair] += count

        if finger_gap == 2 and row_gap > 0:
            if row_gap == 1:
                half_gap_scissors[pair] += count
                if _is_bad_gap_scissor_pair(first, second):
                    bad_scissors[pair] += count
                    bad_half_gap_scissors[pair] += count
            else:
                full_gap_scissors[pair] += count
                if _is_bad_gap_scissor_pair(first, second):
                    bad_scissors[pair] += count
                    bad_full_gap_scissors[pair] += count

    return [
        PatternSection("Top Bad Scissors", _sorted_items(bad_scissors, DISPLAY_LIMIT, total)),
        PatternSection("Top Full Scissors", _sorted_items(full_scissors, DISPLAY_LIMIT, total)),
        PatternSection("Top Bad Full Scissors", _sorted_items(bad_full_scissors, DISPLAY_LIMIT, total)),
        PatternSection("Top Half Scissors", _sorted_items(half_scissors, DISPLAY_LIMIT, total)),
        PatternSection("Top Bad Half Scissors", _sorted_items(bad_half_scissors, DISPLAY_LIMIT, total)),
        PatternSection("Top Full Gap Scissors", _sorted_items(full_gap_scissors, DISPLAY_LIMIT, total)),
        PatternSection("Top Bad Full Gap Scissors", _sorted_items(bad_full_gap_scissors, DISPLAY_LIMIT, total)),
        PatternSection("Top Half Gap Scissors", _sorted_items(half_gap_scissors, DISPLAY_LIMIT, total)),
        PatternSection("Top Bad Half Gap Scissors", _sorted_items(bad_half_gap_scissors, DISPLAY_LIMIT, total)),
    ]


def _sorted_items(counter: Counter[str], limit: int, denominator: int) -> list[PatternItem]:
    return [
        PatternItem(pattern=pattern, count=count, percent=(count / denominator * 100) if denominator else 0.0)
        for pattern, count in sorted(counter.items(), key=lambda item: (-item[1], item[0]))[:limit]
    ]
