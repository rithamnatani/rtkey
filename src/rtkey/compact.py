from __future__ import annotations

from collections.abc import Sequence

from rtkey.patterns import FINGER_RANK


def is_inward(first, second) -> bool:
    if first.hand != second.hand:
        raise ValueError("Inward/outward classification requires matching hands.")
    return FINGER_RANK[first.finger] < FINGER_RANK[second.finger]


def pair_direction(first, second) -> str | None:
    if first.hand != second.hand or first.finger == second.finger:
        return None
    return "in" if is_inward(first, second) else "out"


def is_redirect(ranks: list[int]) -> bool:
    delta_one = ranks[1] - ranks[0]
    delta_two = ranks[2] - ranks[1]
    return delta_one != 0 and delta_two != 0 and (delta_one > 0) != (delta_two > 0)


def trigram_roll_direction(ranks: list[int], fingers: list[str]) -> str | None:
    if len(set(fingers)) != 3:
        return None
    if ranks[0] < ranks[1] < ranks[2]:
        return "in"
    if ranks[0] > ranks[1] > ranks[2]:
        return "out"
    return None


def uses_outer_finger(keys: Sequence[object]) -> bool:
    return any(key.finger.endswith("pinky") or key.finger.endswith("ring") for key in keys)


def is_bad_redirect(keys: Sequence[object]) -> bool:
    outer_load = sum(1 for key in keys if key.finger.endswith("pinky") or key.finger.endswith("ring"))
    return any(key.finger.endswith("pinky") for key in keys) or outer_load >= 2


def is_bad_same_finger(first, second) -> bool:
    if first.finger != second.finger:
        return False
    row_gap = abs(first.row - second.row)
    col_gap = abs(first.col - second.col)
    travel_2u = row_gap >= 2 or col_gap >= 2
    return uses_outer_finger((first, second)) or travel_2u


def is_bad_scissor_pair(first, second) -> bool:
    return first.finger.endswith("pinky") or second.finger.endswith("pinky")


def is_lateral_stretch_pair(first, second) -> bool:
    if first.hand != second.hand or first.finger == second.finger:
        return False

    stretch_col = 4 if first.hand == "left" else 6
    if first.col == second.col == stretch_col:
        return False
    if first.col == stretch_col:
        stretch_key = first
        outer_key = second
    elif second.col == stretch_col:
        stretch_key = second
        outer_key = first
    else:
        return False

    if outer_key.finger.endswith("index"):
        return False
    if first.hand == "left":
        return outer_key.col < stretch_col
    return outer_key.col > stretch_col


def is_bad_lateral_stretch_pair(first, second) -> bool:
    if not is_lateral_stretch_pair(first, second):
        return False

    stretch_key = first if first.col in {4, 6} else second
    outer_key = second if stretch_key is first else first
    return (
        stretch_key.row == 0
        and outer_key.row == 1
        and (outer_key.finger.endswith("ring") or outer_key.finger.endswith("pinky"))
    )


def is_skip_scissor_pair(first, second) -> bool:
    if first.hand != second.hand or first.finger == second.finger:
        return False
    if is_lateral_stretch_pair(first, second):
        return False

    finger_gap = abs(FINGER_RANK[first.finger] - FINGER_RANK[second.finger])
    row_gap = abs(first.row - second.row)
    return finger_gap in {1, 2} and row_gap > 0


def is_bad_skip_scissor_pair(first, second) -> bool:
    if not is_skip_scissor_pair(first, second):
        return False
    finger_gap = abs(FINGER_RANK[first.finger] - FINGER_RANK[second.finger])
    if finger_gap == 1:
        return is_bad_scissor_pair(first, second)
    return is_bad_gap_scissor_pair(first, second)


def is_bad_gap_scissor_pair(first, second) -> bool:
    if abs(first.row - second.row) != 1:
        return False

    if first.finger.endswith("ring") and second.finger.endswith("index"):
        return second.row < first.row
    if first.finger.endswith("pinky") and second.finger.endswith("middle"):
        return second.row > first.row
    return False


def is_bad_outward_roll_pair(first, second) -> bool:
    if first.hand != second.hand or first.finger == second.finger:
        return False
    if first.hand == "left":
        outward = FINGER_RANK[first.finger] > FINGER_RANK[second.finger]
    else:
        outward = FINGER_RANK[first.finger] < FINGER_RANK[second.finger]
    if not outward:
        return False
    fingers = {first.finger, second.finger}
    if any(finger.endswith("pinky") for finger in fingers):
        return True
    return all(finger.endswith("ring") or finger.endswith("pinky") for finger in fingers)


def is_alternate(hands: list[str]) -> bool:
    return hands[0] != hands[1] and hands[1] != hands[2] and hands[0] == hands[2]


def has_same_finger_repeat(fingers: list[str]) -> bool:
    return len(set(fingers)) < len(fingers)


def has_adjacent_same_finger_travel(trigram: str, fingers: list[str]) -> bool:
    return (
        fingers[0] == fingers[1]
        and trigram[0] != trigram[1]
    ) or (
        fingers[1] == fingers[2]
        and trigram[1] != trigram[2]
    )
