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


def key_for_char(layout: Layout, char: str):
    geometry = get_geometry(layout.geometry)
    return geometry.keys[layout.char_to_position[char]]


def _finger_side(finger: str) -> str:
    if finger.endswith("pinky") or finger.endswith("ring"):
        return "outer"
    return "inner"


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


def _is_concordant(first, second) -> bool | None:
    if first.hand != second.hand or first.finger == second.finger or first.row == second.row:
        return None

    first_height = FINGER_HOME_HEIGHT[first.finger]
    second_height = FINGER_HOME_HEIGHT[second.finger]
    if first.row < second.row:
        return first_height > second_height
    return second_height > first_height


def _is_sus_roll(first, second) -> bool:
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

    fingers = {first.finger, second.finger}
    if any(finger.endswith("pinky") for finger in fingers):
        return True
    return all(finger.endswith("ring") or finger.endswith("pinky") for finger in fingers)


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


def _is_skip_scissor_pair(first, second) -> bool:
    if first.hand != second.hand or first.finger == second.finger:
        return False
    if _is_lateral_stretch_bigram(first, second):
        return False

    finger_gap = abs(FINGER_RANK[first.finger] - FINGER_RANK[second.finger])
    row_gap = abs(first.row - second.row)
    return finger_gap in {1, 2} and row_gap > 0


def buckets_for_bigram(layout: Layout, pair: str) -> list[str]:
    first = key_for_char(layout, pair[0])
    second = key_for_char(layout, pair[1])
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
        side = _finger_side(first.finger)
        travel = "2u" if row_gap >= 2 or col_gap >= 2 else "plain"
        buckets.append(
            f"same_finger_bigram:{side}:{travel}:{direction}:{row_relation}:{first.finger}"
        )
        return buckets

    if first.hand == "left":
        inward = FINGER_RANK[first.finger] < FINGER_RANK[second.finger]
    else:
        inward = FINGER_RANK[first.finger] > FINGER_RANK[second.finger]
    roll_name = "inward_roll_bigram" if inward else "outward_roll_bigram"
    buckets.append(f"{roll_name}:{row_relation}:{direction}:{first.finger}-{second.finger}")
    if _is_sus_roll(first, second):
        buckets.append(f"sus_roll_bigram:{row_relation}:{direction}:{first.finger}-{second.finger}")

    if finger_gap == 1 and row_gap == 0:
        buckets.append(f"same_row_adjacent_finger:{first.finger}-{second.finger}")

    if finger_gap == 1 and row_gap > 0:
        scissor_type = "full" if row_gap >= 2 else "half"
        concordant = _is_concordant(first, second)
        concordance = "concordant" if concordant else "discordant"
        buckets.append(
            f"scissor_bigram:{scissor_type}:{direction}:{concordance}:{first.finger}-{second.finger}"
        )

    if finger_gap == 2 and row_gap > 0:
        concordant = _is_concordant(first, second)
        concordance = "concordant" if concordant else "discordant"
        buckets.append(
            f"gap_scissor_bigram:{direction}:{concordance}:{first.finger}-{second.finger}"
        )

    if _is_lateral_stretch_bigram(first, second):
        buckets.append(f"lateral_stretch_bigram:{direction}:{first.finger}-{second.finger}")

    if row_gap > 0:
        concordant = _is_concordant(first, second)
        if concordant is not None:
            concordance = "concordant" if concordant else "discordant"
            buckets.append(f"row_change_bigram:{concordance}:{direction}:{first.finger}-{second.finger}")

    return buckets


def buckets_for_skipgram(layout: Layout, pair: str, distance: int) -> list[str]:
    first = key_for_char(layout, pair[0])
    second = key_for_char(layout, pair[1])
    buckets: list[str] = []

    if first.finger != second.finger:
        if _is_skip_scissor_pair(first, second):
            direction = _movement_direction(first, second)
            concordant = _is_concordant(first, second)
            concordance = "concordant" if concordant else "discordant"
            buckets.append(
                f"skip_scissor_skipgram:{direction}:{concordance}:distance={distance}:{first.finger}-{second.finger}"
            )
        return buckets

    side = _finger_side(first.finger)
    travel = "2u" if abs(first.row - second.row) >= 2 or abs(first.col - second.col) >= 2 else "plain"
    direction = _movement_direction(first, second)
    row_relation = _row_relation(first.row, second.row)
    buckets.append(
        f"same_finger_skipgram:{side}:{travel}:{direction}:{row_relation}:"
        f"distance={distance}:{first.finger}"
    )
    return buckets


def buckets_for_trigram(layout: Layout, trigram: str) -> list[str]:
    keys = [key_for_char(layout, char) for char in trigram]
    hands = {key.hand for key in keys}
    if len(hands) != 1:
        return []

    hand = keys[0].hand
    ranks = [FINGER_RANK[key.finger] for key in keys]
    buckets: list[str] = []

    if len(set(key.finger for key in keys)) == 3:
        if ranks[0] < ranks[1] < ranks[2]:
            buckets.append(f"inward_roll:{hand}:{'-'.join(key.finger for key in keys)}")
        elif ranks[0] > ranks[1] > ranks[2]:
            buckets.append(f"outward_roll:{hand}:{'-'.join(key.finger for key in keys)}")

    delta_one = ranks[1] - ranks[0]
    delta_two = ranks[2] - ranks[1]
    if delta_one != 0 and delta_two != 0 and (delta_one > 0) != (delta_two > 0):
        start_side = _finger_side(keys[0].finger)
        pivot_side = _finger_side(keys[1].finger)
        buckets.append(f"redirect:{hand}:{start_side}_to_{pivot_side}:{'-'.join(key.finger for key in keys)}")
        buckets.append(f"redirect_role_pre:{keys[0].finger}")
        buckets.append(f"redirect_role_pivot:{keys[1].finger}")
        buckets.append(f"redirect_role_post:{keys[2].finger}")
        for finger in sorted({key.finger for key in keys}):
            buckets.append(f"redirect_involvement:{finger}")
        if keys[0].finger == keys[2].finger:
            buckets.append(f"redirect_pingpong:{hand}:{keys[1].finger}:{'-'.join(key.finger for key in keys)}")

    max_jump = max(abs(ranks[1] - ranks[0]), abs(ranks[2] - ranks[1]))
    row_span = max(key.row for key in keys) - min(key.row for key in keys)
    if max_jump > 1 or row_span > 1:
        buckets.append(f"stretch:{hand}:{'-'.join(key.finger for key in keys)}")

    return buckets
