from __future__ import annotations

from functools import lru_cache
import math

from rtkey.models import Geometry, Key


ROW_DEFINITIONS = {
    0: [
        ("q", 0, "left_pinky"),
        ("w", 1, "left_ring"),
        ("e", 2, "left_middle"),
        ("r", 3, "left_index"),
        ("t", 4, "left_index"),
        ("u", 6, "right_index"),
        ("i", 7, "right_index"),
        ("o", 8, "right_middle"),
        ("p", 9, "right_ring"),
        ("lbracket", 10, "right_pinky"),
    ],
    1: [
        ("a", 0, "left_pinky"),
        ("s", 1, "left_ring"),
        ("d", 2, "left_middle"),
        ("f", 3, "left_index"),
        ("g", 4, "left_index"),
        ("j", 6, "right_index"),
        ("k", 7, "right_index"),
        ("l", 8, "right_middle"),
        ("semicolon", 9, "right_ring"),
        ("apostrophe", 10, "right_pinky"),
    ],
    2: [
        ("lshift", 0, "left_pinky"),
        ("z", 1, "left_ring"),
        ("x", 2, "left_middle"),
        ("c", 3, "left_index"),
        ("v", 4, "left_index"),
        ("m", 6, "right_index"),
        ("comma", 7, "right_index"),
        ("period", 8, "right_middle"),
        ("slash", 9, "right_ring"),
        ("rshift", 10, "right_pinky"),
    ],
}

FINGER_HOME_COLUMNS = {
    "left_pinky": 0.0,
    "left_ring": 1.0,
    "left_middle": 2.0,
    "left_index": 3.0,
    "right_index": 7.0,
    "right_middle": 8.0,
    "right_ring": 9.0,
    "right_pinky": 10.0,
}

# Finger rest rows come from docs/physical_specs.md:
# index rests on home, middle/ring bias upward, pinky biases slightly downward.
FINGER_REST_ROWS = {
    "left_pinky": 1.18,
    "left_ring": 0.25,
    "left_middle": 0.14,
    "left_index": 1.0,
    "right_index": 1.0,
    "right_middle": 0.01,
    "right_ring": 0.19,
    "right_pinky": 1.05,
}


@lru_cache(maxsize=1)
def canonical_geometry() -> Geometry:
    keys: dict[str, Key] = {}
    rows: list[list[str]] = []
    for row_index, key_specs in ROW_DEFINITIONS.items():
        rows.append([key_id for key_id, _, _ in key_specs])
        for key_id, col_index, finger in key_specs:
            hand = "left" if finger.startswith("left") else "right"
            keys[key_id] = Key(
                id=key_id,
                row=row_index,
                col=col_index,
                hand=hand,
                finger=finger,
            )
    return Geometry(name="wadf_wide_angle_v1", rows=rows, keys=keys)


@lru_cache(maxsize=None)
def get_geometry(name: str) -> Geometry:
    if name != "wadf_wide_angle_v1":
        raise ValueError(f"Unsupported geometry '{name}'. Only 'wadf_wide_angle_v1' is available in v1.")
    return canonical_geometry()


def finger_travel_distance(key: Key) -> float:
    home_col = FINGER_HOME_COLUMNS[key.finger]
    rest_row = FINGER_REST_ROWS[key.finger]
    return math.hypot(key.col - home_col, key.row - rest_row)
