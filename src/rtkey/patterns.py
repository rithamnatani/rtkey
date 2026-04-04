from __future__ import annotations

from rtkey.geometry import get_geometry
from rtkey.models import Layout


FINGER_RANK = {
    "left_pinky": 0,
    "left_ring": 1,
    "left_middle": 2,
    "left_index": 3,
    "right_pinky": 0,
    "right_ring": 1,
    "right_middle": 2,
    "right_index": 3,
}

FINGER_HOME_HEIGHT = {
    "left_pinky": -0.18,
    "left_ring": 0.75,
    "left_middle": 0.86,
    "left_index": 0.00,
    "right_index": 0.00,
    "right_middle": 0.99,
    "right_ring": 0.81,
    "right_pinky": -0.05,
}

FINGER_NAME_ORDER = {
    "pinky": 0,
    "ring": 1,
    "middle": 2,
    "index": 3,
}

FINGER_SHORT_NAME = {
    "left_pinky": "pinky",
    "left_ring": "ring",
    "left_middle": "middle",
    "left_index": "index",
    "right_index": "index",
    "right_middle": "middle",
    "right_ring": "ring",
    "right_pinky": "pinky",
}

FINGER_SIDE = {
    "left_pinky": "outer",
    "left_ring": "outer",
    "left_middle": "inner",
    "left_index": "inner",
    "right_index": "inner",
    "right_middle": "inner",
    "right_ring": "outer",
    "right_pinky": "outer",
}


def key_for_char(layout: Layout, char: str):
    geometry = get_geometry(layout.geometry)
    return geometry.keys[layout.char_to_position[char]]


def _finger_name(finger: str) -> str:
    return FINGER_SHORT_NAME[finger]


def _finger_side(finger: str) -> str:
    return FINGER_SIDE[finger]


def _row_relation(first_row: int, second_row: int) -> str:
    diff = abs(first_row - second_row)
    if diff == 0:
        return "same_row"
    if diff == 1:
        return "adjacent_row"
    return "two_row"


def _movement_direction(first, second) -> str:
    if second.row < first.row:
        return "reach"
    if second.row > first.row:
        return "curl"
    return "flat"


def _canonical_pair_label(first_finger: str, second_finger: str) -> str:
    names = sorted(
        [_finger_name(first_finger), _finger_name(second_finger)],
        key=lambda name: FINGER_NAME_ORDER[name],
    )
    return f"{names[0]}-{names[1]}"


def _distance_factor(first, second) -> int:
    return max(1, abs(first.row - second.row) ** 2)


def _scissor_distance_factor(first, second) -> int:
    row_gap = abs(first.row - second.row)
    col_gap = max(1, abs(first.col - second.col))
    return max(1, (row_gap ** 2 + col_gap - 1) // col_gap)


def _travel_factor(first, second) -> int:
    row_gap = abs(first.row - second.row)
    col_gap = abs(first.col - second.col)
    return max(1, max(row_gap, col_gap) ** 2)


def _extend_weighted(buckets: list[str], additions: list[str], factor: int) -> None:
    for _ in range(factor):
        buckets.extend(additions)


def _scissor_finger_buckets(first, second, *, prefix: str) -> list[str]:
    names = sorted(
        {_finger_name(first.finger), _finger_name(second.finger)},
        key=lambda name: FINGER_NAME_ORDER[name],
    )
    return [f"{prefix}:{name}" for name in names]


def _is_concordant(first, second) -> bool | None:
    if first.hand != second.hand or first.finger == second.finger or first.row == second.row:
        return None

    first_height = FINGER_HOME_HEIGHT[first.finger]
    second_height = FINGER_HOME_HEIGHT[second.finger]
    if first.row < second.row:
        return first_height > second_height
    return second_height > first_height


def _is_bad_outward_roll(first, second) -> bool:
    if first.hand != second.hand or first.finger == second.finger:
        return False
    first_rank = FINGER_RANK[first.finger]
    second_rank = FINGER_RANK[second.finger]
    if first.hand == "left":
        outward = first_rank > second_rank
    else:
        outward = first_rank < second_rank
    if not outward:
        return False

    fingers = {_finger_name(first.finger), _finger_name(second.finger)}
    if "pinky" in fingers:
        return True
    return fingers <= {"ring", "pinky"}


def _is_lateral_stretch_bigram(first, second) -> bool:
    if first.hand != second.hand or first.finger == second.finger:
        return False

    stretch_col = 4 if first.hand == "left" else 6
    if first.col == second.col == stretch_col:
        return False
    if first.col == stretch_col:
        outer_key = second
    elif second.col == stretch_col:
        outer_key = first
    else:
        return False

    if outer_key.finger.endswith("index"):
        return False
    if first.hand == "left":
        return outer_key.col < stretch_col
    return outer_key.col > stretch_col


def _is_gap_scissor_shape(first, second) -> bool:
    if first.hand != second.hand or _is_lateral_stretch_bigram(first, second):
        return False
    names = {_finger_name(first.finger), _finger_name(second.finger)}
    if names != {"ring", "index"}:
        return False
    ring_key = first if _finger_name(first.finger) == "ring" else second
    index_key = first if _finger_name(first.finger) == "index" else second
    return index_key.row == 0 and ring_key.row in {1, 2}


def _is_skip_scissor_pair(first, second) -> bool:
    if first.hand != second.hand or first.finger == second.finger:
        return False
    if _is_lateral_stretch_bigram(first, second):
        return False

    finger_gap = abs(FINGER_RANK[first.finger] - FINGER_RANK[second.finger])
    row_gap = abs(first.row - second.row)
    if finger_gap == 1:
        return row_gap > 0
    return finger_gap == 2 and _is_gap_scissor_shape(first, second)


def buckets_for_bigram(layout: Layout, pair: str) -> list[str]:
    first = key_for_char(layout, pair[0])
    second = key_for_char(layout, pair[1])
    return buckets_for_key_bigram(first, second)


def buckets_for_key_bigram(first, second) -> list[str]:
    buckets: list[str] = []

    if first.hand != second.hand:
        buckets.append(f"hand_alternation_bigram:{first.hand}-{second.hand}")
        return buckets

    finger_gap = abs(FINGER_RANK[first.finger] - FINGER_RANK[second.finger])
    col_gap = abs(first.col - second.col)
    row_gap = abs(first.row - second.row)
    direction = _movement_direction(first, second)
    row_relation = _row_relation(first.row, second.row)

    if first.finger == second.finger:
        _extend_weighted(
            buckets,
            [f"same_finger_bigram:{_finger_name(first.finger)}"],
            _travel_factor(first, second),
        )
        return buckets

    if first.hand == "left":
        inward = FINGER_RANK[first.finger] < FINGER_RANK[second.finger]
    else:
        inward = FINGER_RANK[first.finger] > FINGER_RANK[second.finger]
    pair_label = _canonical_pair_label(first.finger, second.finger)
    roll_name = "inward_roll_bigram" if inward else "outward_roll_bigram"
    buckets.append(f"{roll_name}:{row_relation}:{direction}:{pair_label}")
    if _is_bad_outward_roll(first, second):
        buckets.append(f"bad_outward_roll_bigram:{row_relation}:{direction}:{pair_label}")

    if finger_gap == 1 and row_gap > 0:
        _extend_weighted(
            buckets,
            _scissor_finger_buckets(first, second, prefix="scissor_bigram"),
            _scissor_distance_factor(first, second),
        )
        if pair_label == "middle-index" and direction == "reach":
            buckets.append("scissor_bigram:middle-index:reach")
    elif finger_gap == 2 and _is_gap_scissor_shape(first, second):
        _extend_weighted(
            buckets,
            _scissor_finger_buckets(first, second, prefix="scissor_bigram"),
            _scissor_distance_factor(first, second),
        )

    if _is_lateral_stretch_bigram(first, second):
        buckets.append(f"lateral_stretch_bigram:{direction}:{pair_label}")

    return buckets


def buckets_for_skipgram(layout: Layout, pair: str, distance: int) -> list[str]:
    first = key_for_char(layout, pair[0])
    second = key_for_char(layout, pair[1])
    return buckets_for_key_skipgram(first, second, distance)


def buckets_for_key_skipgram(first, second, distance: int) -> list[str]:
    del distance
    buckets: list[str] = []

    if first.finger != second.finger:
        if _is_skip_scissor_pair(first, second):
            _extend_weighted(
                buckets,
                _scissor_finger_buckets(first, second, prefix="skip_scissor_skipgram"),
                _scissor_distance_factor(first, second),
            )
        return buckets

    _extend_weighted(
        buckets,
        [f"same_finger_skipgram:{_finger_name(first.finger)}"],
        _travel_factor(first, second),
    )
    return buckets


def buckets_for_trigram(layout: Layout, trigram: str) -> list[str]:
    keys = [key_for_char(layout, char) for char in trigram]
    return buckets_for_key_trigram(keys)


def buckets_for_key_trigram(keys: list[object]) -> list[str]:
    first, second, third = keys
    if first.hand != second.hand or first.hand != third.hand:
        return []

    first_finger = first.finger
    second_finger = second.finger
    third_finger = third.finger
    rank_one = FINGER_RANK[first_finger]
    rank_two = FINGER_RANK[second_finger]
    rank_three = FINGER_RANK[third_finger]
    buckets: list[str] = []

    if first_finger != second_finger and first_finger != third_finger and second_finger != third_finger:
        finger_names = (
            f"{_finger_name(first_finger)}-"
            f"{_finger_name(second_finger)}-"
            f"{_finger_name(third_finger)}"
        )
        if rank_one < rank_two < rank_three:
            buckets.append(f"inward_roll:{finger_names}")
        elif rank_one > rank_two > rank_three:
            buckets.append(f"outward_roll:{finger_names}")

    delta_one = rank_two - rank_one
    delta_two = rank_three - rank_two
    if delta_one != 0 and delta_two != 0 and (delta_one > 0) != (delta_two > 0):
        start_side = _finger_side(first_finger)
        pivot_side = _finger_side(second_finger)
        buckets.append(f"redirect:{start_side}_to_{pivot_side}")
        for finger in sorted({first_finger, second_finger, third_finger}):
            buckets.append(f"redirect_involvement:{_finger_name(finger)}")

    return buckets
