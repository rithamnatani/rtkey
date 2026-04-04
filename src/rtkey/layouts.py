from __future__ import annotations

import json
import tomllib
from pathlib import Path

from rtkey.geometry import get_geometry
from rtkey.models import Layout

MOVABLE_BLANK = "·"


def _load_structured_file(path: Path) -> dict:
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    if path.suffix in {".toml", ".tml"}:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    raise ValueError(f"Unsupported layout format '{path.suffix}'. Use .toml or .json.")


def load_layout(path: str | Path) -> Layout:
    path = Path(path)
    data = _load_structured_file(path)
    name = data.get("name", path.stem)
    geometry_name = data.get("geometry", "wadf_wide_angle_v1")
    geometry = get_geometry(geometry_name)

    if "positions" in data and isinstance(data["positions"], dict) and "keys" in data["positions"]:
        position_to_char = _position_map_from_text_block(data["positions"]["keys"], geometry.rows)
    elif "rows" in data:
        position_to_char = _position_map_from_rows(data["rows"], geometry.rows)
    elif "position_to_char" in data:
        position_to_char = {str(k): str(v) for k, v in data["position_to_char"].items()}
    else:
        raise ValueError("Layout must define `positions.keys`, `rows`, or `position_to_char`.")

    return build_layout(
        name=name,
        geometry_name=geometry_name,
        position_to_char=position_to_char,
    )


def build_layout(
    *,
    name: str,
    geometry_name: str,
    position_to_char: dict[str, str],
) -> Layout:
    geometry = get_geometry(geometry_name)

    extra_positions = sorted(set(position_to_char) - set(geometry.keys))
    if extra_positions:
        raise ValueError(f"Layout references unknown positions: {', '.join(extra_positions)}")

    seen_chars: dict[str, str] = {}
    char_to_position: dict[str, str] = {}
    letter_count = 0
    for position, char in position_to_char.items():
        if len(char) != 1:
            raise ValueError(f"Position '{position}' must map to a single character token, got '{char}'.")
        normalized = char.lower()
        if normalized.isalpha():
            if not normalized.islower():
                raise ValueError(f"Position '{position}' must use lowercase letters, got '{char}'.")
            if normalized in seen_chars:
                raise ValueError(
                    f"Duplicate character '{normalized}' assigned to both '{seen_chars[normalized]}' and '{position}'."
                )
            seen_chars[normalized] = position
            char_to_position[normalized] = position
            letter_count += 1
        elif char.isspace() or not char.isprintable():
            raise ValueError(
                f"Position '{position}' must use a lowercase letter or printable symbol token, got '{char}'."
            )
        else:
            if char in seen_chars:
                continue
            seen_chars[char] = position
            char_to_position[char] = position

    if letter_count not in {0, 26}:
        raise ValueError(
            f"Layout must assign either exactly 26 letters or no letters, got {letter_count}."
        )

    return Layout(
        name=name,
        geometry=geometry_name,
        position_to_char=position_to_char,
        char_to_position=char_to_position,
    )


def _position_map_from_rows(rows: list[str], geometry_rows: list[list[str]]) -> dict[str, str]:
    if len(rows) != len(geometry_rows):
        raise ValueError(f"Expected {len(geometry_rows)} rows, got {len(rows)}.")
    position_to_char: dict[str, str] = {}
    for row_index, (row_text, geometry_row) in enumerate(zip(rows, geometry_rows, strict=True)):
        if len(row_text) != len(geometry_row):
            raise ValueError(
                f"Row {row_index} should have {len(geometry_row)} characters, got {len(row_text)}."
            )
        for key_id, char in zip(geometry_row, row_text, strict=True):
            if char in {"_", "-"}:
                continue
            position_to_char[key_id] = char
    return position_to_char


def _position_map_from_text_block(text: str, geometry_rows: list[list[str]]) -> dict[str, str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) != len(geometry_rows):
        raise ValueError(f"Expected {len(geometry_rows)} layout rows, got {len(lines)}.")

    position_to_char: dict[str, str] = {}
    for row_index, (line, geometry_row) in enumerate(zip(lines, geometry_rows, strict=True)):
        tokens = line.split()
        if len(tokens) != len(geometry_row):
            raise ValueError(
                f"Row {row_index} should have {len(geometry_row)} tokens, got {len(tokens)}."
            )
        for key_id, token in zip(geometry_row, tokens, strict=True):
            if token in {"_", "-"}:
                continue
            position_to_char[key_id] = token
    return position_to_char
