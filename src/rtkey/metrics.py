from __future__ import annotations

from rtkey.compact import (
    has_adjacent_same_finger_travel,
    has_same_finger_repeat,
    is_alternate,
    is_bad_gap_scissor_pair,
    is_bad_lateral_stretch_pair,
    is_bad_redirect,
    is_bad_same_finger,
    is_bad_scissor_pair,
    is_bad_skip_scissor_pair,
    is_inward,
    is_lateral_stretch_pair,
    is_redirect,
    is_skip_scissor_pair,
    pair_direction,
    trigram_roll_direction,
)
from rtkey.corpus import CorpusStats
from rtkey.models import Layout
from rtkey.patterns import FINGER_RANK, key_for_char

def compute_compact_summary(layout: Layout, corpus: CorpusStats) -> dict[str, float]:
    supported_chars = set(layout.char_to_position)
    total_bigrams = 0
    total_skipgrams = 0
    total_trigrams = 0

    alt = 0
    rol = 0
    roll_in = 0
    roll_out = 0
    srs = 0
    srs_bad = 0
    srs_in = 0
    srs_out = 0
    hsr = 0
    hsr_bad = 0
    hsr_in = 0
    hsr_out = 0
    gsr = 0
    gsr_bad = 0
    gsr_in = 0
    gsr_out = 0
    hgs = 0
    hgs_bad = 0
    hgs_in = 0
    hgs_out = 0
    lsb = 0
    lsb_bad = 0

    one = 0
    one_in = 0
    one_out = 0
    trigram_rol = 0
    trigram_rol_in = 0
    trigram_rol_out = 0
    red = 0
    red_bad = 0
    sfb = 0
    sfb_bad = 0
    sfs = 0
    sfs_bad = 0
    sfs_red = 0
    sfs_alt = 0
    sks = 0
    sks_bad = 0
    sks_red = 0
    sks_alt = 0

    for pair, count in corpus.bigrams.items():
        if any(char not in supported_chars for char in pair):
            continue
        total_bigrams += count
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])

        if first.hand != second.hand:
            alt += count
            continue

        if pair[0] != pair[1] and first.finger == second.finger:
            sfb += count
            if is_bad_same_finger(first, second):
                sfb_bad += count
        if first.finger == second.finger:
            continue

        inward = is_inward(first, second)
        finger_gap = abs(FINGER_RANK[first.finger] - FINGER_RANK[second.finger])
        row_gap = abs(first.row - second.row)

        rol += count
        if inward:
            roll_in += count
        else:
            roll_out += count

        if is_lateral_stretch_pair(first, second):
            lsb += count
            if is_bad_lateral_stretch_pair(first, second):
                lsb_bad += count

        if finger_gap == 1 and row_gap > 0:
            srs += count
            if is_bad_scissor_pair(first, second):
                srs_bad += count
            if inward:
                srs_in += count
            else:
                srs_out += count
            if row_gap == 1:
                hsr += count
                if is_bad_scissor_pair(first, second):
                    hsr_bad += count
                if inward:
                    hsr_in += count
                else:
                    hsr_out += count
        if finger_gap == 2 and row_gap > 0:
            gsr += count
            if is_bad_gap_scissor_pair(first, second):
                gsr_bad += count
            if inward:
                gsr_in += count
            else:
                gsr_out += count
            if row_gap == 1:
                hgs += count
                if is_bad_gap_scissor_pair(first, second):
                    hgs_bad += count
                if inward:
                    hgs_in += count
                else:
                    hgs_out += count

    skipgram_counts = corpus.skipgrams.get(1, {})
    for pair, count in skipgram_counts.items():
        if any(char not in supported_chars for char in pair):
            continue
        total_skipgrams += count
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if pair[0] == pair[1]:
            continue
        if first.finger != second.finger:
            if is_skip_scissor_pair(first, second):
                sks += count
                if is_bad_skip_scissor_pair(first, second):
                    sks_bad += count
            continue
        sfs += count
        if is_bad_same_finger(first, second):
            sfs_bad += count

    for trigram, count in corpus.trigrams.items():
        if any(char not in supported_chars for char in trigram):
            continue
        total_trigrams += count
        keys = [key_for_char(layout, char) for char in trigram]
        hands = [key.hand for key in keys]
        fingers = [key.finger for key in keys]
        ranks = [FINGER_RANK[finger] for finger in fingers]

        if (
            trigram[0] != trigram[2]
            and fingers[0] == fingers[2]
        ):
            if hands[0] == hands[1] == hands[2]:
                sfs_red += count
            elif hands[0] != hands[1] and hands[0] == hands[2]:
                sfs_alt += count

        if trigram[0] != trigram[2] and is_skip_scissor_pair(keys[0], keys[2]):
            if hands[0] == hands[1] == hands[2]:
                sks_red += count
            elif hands[0] != hands[1] and hands[0] == hands[2]:
                sks_alt += count

        if is_alternate(hands) and not has_same_finger_repeat(fingers):
            continue

        if hands[0] == hands[1] != hands[2]:
            direction = pair_direction(keys[0], keys[1])
            if direction is None:
                continue
            trigram_rol += count
            if direction == "in":
                trigram_rol_in += count
            elif direction == "out":
                trigram_rol_out += count
            continue

        if hands[0] != hands[1] == hands[2]:
            direction = pair_direction(keys[1], keys[2])
            if direction is None:
                continue
            trigram_rol += count
            if direction == "in":
                trigram_rol_in += count
            elif direction == "out":
                trigram_rol_out += count
            continue

        if len(set(hands)) == 1:
            if has_same_finger_repeat(fingers):
                continue
            redirect = is_redirect(ranks)
            roll_dir = trigram_roll_direction(ranks, fingers)
            if redirect:
                red += count
                if is_bad_redirect(keys):
                    red_bad += count
            elif roll_dir == "in":
                one_in += count
            elif roll_dir == "out":
                one_out += count

    one = one_in + one_out
    rol = roll_in + roll_out
    rtl = trigram_rol + one
    rtl_in = trigram_rol_in + one_in
    rtl_out = trigram_rol_out + one_out
    srs = srs_in + srs_out
    hsr = hsr_in + hsr_out
    scs = srs + gsr
    scs_bad = srs_bad + gsr_bad
    scs_in = srs_in + gsr_in
    scs_out = srs_out + gsr_out

    return {
        "alt": _to_percent(alt, total_bigrams),
        "rol": _to_percent(rol, total_bigrams),
        "rol_in": _to_percent(roll_in, total_bigrams),
        "rol_out": _to_percent(roll_out, total_bigrams),
        "one": _to_percent(one, total_trigrams),
        "one_in": _to_percent(one_in, total_trigrams),
        "one_out": _to_percent(one_out, total_trigrams),
        "rtl": _to_percent(rtl, total_trigrams),
        "rtl_in": _to_percent(rtl_in, total_trigrams),
        "rtl_out": _to_percent(rtl_out, total_trigrams),
        "red": _to_percent(red, total_trigrams),
        "red_bad": _to_percent(red_bad, total_trigrams),
        "sfb": _to_percent(sfb, total_bigrams),
        "sfb_bad": _to_percent(sfb_bad, total_bigrams),
        "sfs": _to_percent(sfs, total_skipgrams),
        "sfs_bad": _to_percent(sfs_bad, total_skipgrams),
        "sfs_red": _to_percent(sfs_red, total_skipgrams),
        "sfs_alt": _to_percent(sfs_alt, total_skipgrams),
        "sks": _to_percent(sks, total_skipgrams),
        "sks_bad": _to_percent(sks_bad, total_skipgrams),
        "sks_red": _to_percent(sks_red, total_skipgrams),
        "sks_alt": _to_percent(sks_alt, total_skipgrams),
        "scs": _to_percent(scs, total_bigrams),
        "scs_bad": _to_percent(scs_bad, total_bigrams),
        "scs_in": _to_percent(scs_in, total_bigrams),
        "scs_out": _to_percent(scs_out, total_bigrams),
        "srs": _to_percent(srs, total_bigrams),
        "srs_bad": _to_percent(srs_bad, total_bigrams),
        "srs_in": _to_percent(srs_in, total_bigrams),
        "srs_out": _to_percent(srs_out, total_bigrams),
        "hsr": _to_percent(hsr, total_bigrams),
        "hsr_bad": _to_percent(hsr_bad, total_bigrams),
        "hsr_in": _to_percent(hsr_in, total_bigrams),
        "hsr_out": _to_percent(hsr_out, total_bigrams),
        "gsr": _to_percent(gsr, total_bigrams),
        "gsr_bad": _to_percent(gsr_bad, total_bigrams),
        "gsr_in": _to_percent(gsr_in, total_bigrams),
        "gsr_out": _to_percent(gsr_out, total_bigrams),
        "hgs": _to_percent(hgs, total_bigrams),
        "hgs_bad": _to_percent(hgs_bad, total_bigrams),
        "hgs_in": _to_percent(hgs_in, total_bigrams),
        "hgs_out": _to_percent(hgs_out, total_bigrams),
        "lsb": _to_percent(lsb, total_bigrams),
        "lsb_bad": _to_percent(lsb_bad, total_bigrams),
    }


def compute_spacebar_recommendation(layout: Layout, corpus: CorpusStats) -> dict[str, float]:
    supported_chars = set(layout.char_to_position)
    hand_loads = {"left": 0.0, "right": 0.0}
    vowel_loads = {"left": 0, "right": 0}
    vowels = {"a", "e", "i", "o", "u"}

    for char, count in corpus.unigrams.items():
        if char not in supported_chars:
            continue
        hand = key_for_char(layout, char).hand
        # Baseline workload: a hand that already types more letters should be less likely to own space.
        hand_loads[hand] += count * 0.35
        if char in vowels:
            vowel_loads[hand] += count

    for pair, count in corpus.bigrams.items():
        if any(char not in supported_chars for char in pair):
            continue
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if first.hand != second.hand:
            continue
        hand = first.hand

        if pair[0] != pair[1] and first.finger == second.finger:
            hand_loads[hand] += count * 1.1
            if is_bad_same_finger(first, second):
                hand_loads[hand] += count * 0.35
            continue

        if first.finger == second.finger:
            continue

        finger_gap = abs(FINGER_RANK[first.finger] - FINGER_RANK[second.finger])
        row_gap = abs(first.row - second.row)

        if is_lateral_stretch_pair(first, second):
            hand_loads[hand] += count * 0.35
            if is_bad_lateral_stretch_pair(first, second):
                hand_loads[hand] += count * 0.15

        if finger_gap == 1 and row_gap > 0:
            hand_loads[hand] += count * 0.45
            if is_bad_scissor_pair(first, second):
                hand_loads[hand] += count * 0.2
        elif finger_gap == 2 and row_gap > 0:
            hand_loads[hand] += count * 0.3
            if is_bad_gap_scissor_pair(first, second):
                hand_loads[hand] += count * 0.15

    for trigram, count in corpus.trigrams.items():
        if any(char not in supported_chars for char in trigram):
            continue
        keys = [key_for_char(layout, char) for char in trigram]
        hands = [key.hand for key in keys]
        fingers = [key.finger for key in keys]
        ranks = [FINGER_RANK[finger] for finger in fingers]

        if has_same_finger_repeat(fingers):
            continue

        if hands[0] == hands[1] != hands[2]:
            hand = hands[0]
            hand_loads[hand] += count * 0.25
            continue

        if hands[0] != hands[1] == hands[2]:
            hand = hands[1]
            hand_loads[hand] += count * 0.25
            continue

        if len(set(hands)) != 1:
            continue

        hand = hands[0]
        if is_redirect(ranks):
            hand_loads[hand] += count * 0.6
            if is_bad_redirect(keys):
                hand_loads[hand] += count * 0.2
            continue

        if trigram_roll_direction(ranks, fingers) in {"in", "out"}:
            hand_loads[hand] += count * 0.18

    total_chars = max(corpus.total_chars, 1)
    left_load = hand_loads["left"] / total_chars
    right_load = hand_loads["right"] / total_chars
    base_delta = (right_load - left_load) * 1.8

    total_vowels = vowel_loads["left"] + vowel_loads["right"]
    vowel_bias = 0.0
    if total_vowels:
        left_vowel_share = vowel_loads["left"] / total_vowels
        right_vowel_share = vowel_loads["right"] / total_vowels
        # Softly prefer the vowel hand for space, unless overall load clearly points the other way.
        vowel_bias = (left_vowel_share - right_vowel_share) * 0.35

    overload_guard = abs(left_load - right_load)
    if overload_guard >= 0.09:
        vowel_bias *= 0.35

    delta = max(-0.45, min(0.45, base_delta + vowel_bias))
    return {
        "left": 1.0 + delta,
        "right": 1.0 - delta,
    }


def compute_compact_debug(layout: Layout, corpus: CorpusStats) -> dict[str, float | list[tuple[str, int]]]:
    supported_chars = set(layout.char_to_position)
    repeat_bigrams = 0
    total_bigrams = 0
    total_skipgrams = 0
    repeat_trigrams = 0
    total_trigrams = 0
    sfb_pairs: dict[str, int] = {}
    bad_sfb_pairs: dict[str, int] = {}
    sfs_trigrams: dict[str, int] = {}
    sfs_skipgrams: dict[str, int] = {}
    bad_sfs_skipgrams: dict[str, int] = {}

    for pair, count in corpus.bigrams.items():
        if any(char not in supported_chars for char in pair):
            continue
        total_bigrams += count
        if pair[0] == pair[1]:
            repeat_bigrams += count
            continue
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if first.finger == second.finger:
            sfb_pairs[pair] = sfb_pairs.get(pair, 0) + count
            if is_bad_same_finger(first, second):
                bad_sfb_pairs[pair] = bad_sfb_pairs.get(pair, 0) + count

    skipgram_counts = corpus.skipgrams.get(1, {})
    for pair, count in skipgram_counts.items():
        if any(char not in supported_chars for char in pair):
            continue
        total_skipgrams += count
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if pair[0] == pair[1] or first.finger != second.finger:
            continue
        sfs_skipgrams[pair] = sfs_skipgrams.get(pair, 0) + count
        if is_bad_same_finger(first, second):
            bad_sfs_skipgrams[pair] = bad_sfs_skipgrams.get(pair, 0) + count
        matching_trigrams = [
            trigram
            for trigram in corpus.trigrams
            if trigram[0] == pair[0]
            and trigram[2] == pair[1]
            and all(char in supported_chars for char in trigram)
        ]
        for trigram in matching_trigrams:
            sfs_trigrams[trigram] = sfs_trigrams.get(trigram, 0) + corpus.trigrams[trigram]

    for trigram, count in corpus.trigrams.items():
        if any(char not in supported_chars for char in trigram):
            continue
        total_trigrams += count
        if trigram[0] == trigram[1] or trigram[1] == trigram[2] or trigram[0] == trigram[2]:
            repeat_trigrams += count

    sfb_trigram_family: dict[str, int] = {}
    for trigram, count in corpus.trigrams.items():
        if any(char not in supported_chars for char in trigram):
            continue
        fingers = [key_for_char(layout, char).finger for char in trigram]
        if has_adjacent_same_finger_travel(trigram, fingers):
            sfb_trigram_family[trigram] = sfb_trigram_family.get(trigram, 0) + count

    return {
        "repeat_bigram_percent": _to_percent(repeat_bigrams, total_bigrams),
        "repeat_skipgram_percent": _to_percent(
            sum(count for pair, count in skipgram_counts.items() if len(pair) == 2 and pair[0] == pair[1]),
            total_skipgrams,
        ),
        "repeat_trigram_percent": _to_percent(repeat_trigrams, total_trigrams),
        "top_bad_sfb_pairs": sorted(bad_sfb_pairs.items(), key=lambda item: (-item[1], item[0]))[:8],
        "top_bad_sfs_skipgrams": sorted(bad_sfs_skipgrams.items(), key=lambda item: (-item[1], item[0]))[:8],
        "top_sfb_pairs": sorted(sfb_pairs.items(), key=lambda item: (-item[1], item[0]))[:8],
        "top_sfs_skipgrams": sorted(sfs_skipgrams.items(), key=lambda item: (-item[1], item[0]))[:8],
        "top_sfb_trigrams": sorted(sfb_trigram_family.items(), key=lambda item: (-item[1], item[0]))[:8],
        "top_sfs_trigrams": sorted(sfs_trigrams.items(), key=lambda item: (-item[1], item[0]))[:8],
    }


def _to_percent(value: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return (value / denominator) * 100

