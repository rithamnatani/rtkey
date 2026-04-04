from __future__ import annotations

import json
import tomllib
from pathlib import Path

from rtkey.models import AnalyzerConfig


DEFAULT_CONFIG_TEXT = """
[analysis]
max_skip_distance = 1
report_top_n = 8

[weights.categories]
same_finger_bigram = -5.0
same_finger_skipgram = -1.9
skip_scissor_skipgram = -1.2
hand_alternation_bigram = 1.5
inward_roll_bigram = 1.15
outward_roll_bigram = 0.25
sus_roll_bigram = -0.25
scissor_bigram = -2.2
gap_scissor_bigram = -0.45
lateral_stretch_bigram = -0.75
same_row_adjacent_finger = 0.05
row_change_bigram = -0.3
inward_roll = 2.3
outward_roll = 0.7
redirect = -1.1
redirect_pingpong = 0.45
redirect_role_pre = 0.0
redirect_role_pivot = 0.0
redirect_role_post = 0.0
redirect_involvement = 0.0
stretch = -0.7

[weights.exact]
"same_finger_bigram:outer:plain" = -6.2
"same_finger_bigram:inner:plain" = -4.8
"same_finger_bigram:inner:2u" = -6.0
"same_finger_bigram:outer:2u" = -8.6
"same_finger_bigram:outer:plain:reach" = -7.2
"same_finger_bigram:outer:plain:curl" = -5.4
"same_finger_bigram:inner:plain:reach" = -4.8
"same_finger_bigram:inner:plain:curl" = -4.7
"same_finger_bigram:outer:plain:curl:adjacent_row:left_pinky" = -5.9
"same_finger_bigram:outer:plain:reach:adjacent_row:left_pinky" = -7.8
"same_finger_skipgram:outer:plain" = -2.3
"same_finger_skipgram:inner:plain" = -1.7
"same_finger_skipgram:inner:2u" = -2.5
"same_finger_skipgram:outer:2u" = -3.4
"same_finger_skipgram:outer:plain:flat:same_row:distance=1:left_pinky" = -2.8
"inward_roll_bigram:adjacent_row:reach" = 1.25
"inward_roll_bigram:adjacent_row:curl" = 0.95
"inward_roll_bigram:two_row:reach" = 0.75
"inward_roll_bigram:same_row:flat:left_ring-left_index" = 1.45
"inward_roll_bigram:same_row:flat:left_middle-left_index" = 1.35
"inward_roll_bigram:same_row:flat:right_index-right_ring" = 1.45
"inward_roll_bigram:same_row:flat:right_index-right_middle" = 1.35
"inward_roll_bigram:adjacent_row:reach:left_ring-left_index" = 1.35
"inward_roll_bigram:adjacent_row:curl:left_ring-left_index" = 1.05
"inward_roll_bigram:adjacent_row:reach:right_index-right_ring" = 1.35
"inward_roll_bigram:adjacent_row:curl:right_index-right_ring" = 1.05
"outward_roll_bigram:adjacent_row:curl" = 0.0
"outward_roll_bigram:adjacent_row:reach" = 0.15
"outward_roll_bigram:same_row:flat:left_ring-left_pinky" = -0.45
"outward_roll_bigram:same_row:flat:right_pinky-right_ring" = -0.45
"outward_roll_bigram:adjacent_row:curl:left_ring-left_pinky" = -0.9
"outward_roll_bigram:adjacent_row:curl:right_pinky-right_ring" = -0.9
"outward_roll_bigram:adjacent_row:reach:left_ring-left_pinky" = -0.7
"outward_roll_bigram:adjacent_row:reach:right_pinky-right_ring" = -0.7
"outward_roll_bigram:same_row:flat:left_middle-left_pinky" = -0.1
"outward_roll_bigram:same_row:flat:right_pinky-right_middle" = -0.1
"outward_roll_bigram:adjacent_row:curl:left_middle-left_ring" = -0.15
"outward_roll_bigram:adjacent_row:curl:right_ring-right_middle" = -0.15
"scissor_bigram:half" = -2.3
"scissor_bigram:full" = -3.7
"scissor_bigram:half:reach" = -1.9
"scissor_bigram:half:curl" = -2.8
"scissor_bigram:full:reach" = -3.2
"scissor_bigram:full:curl" = -4.4
"scissor_bigram:half:reach:concordant" = -1.5
"scissor_bigram:half:reach:discordant" = -2.5
"scissor_bigram:half:curl:concordant" = -3.3
"scissor_bigram:half:curl:discordant" = -2.0
"scissor_bigram:full:reach:concordant" = -3.0
"scissor_bigram:full:reach:discordant" = -3.5
"scissor_bigram:full:curl:concordant" = -4.8
"scissor_bigram:full:curl:discordant" = -4.1
"scissor_bigram:half:curl:concordant:left_ring-left_pinky" = -4.2
"scissor_bigram:half:reach:discordant:left_ring-left_pinky" = -3.7
"scissor_bigram:full:curl:discordant:left_pinky-left_ring" = -6.0
"scissor_bigram:full:curl:concordant:right_ring-right_pinky" = -5.4
"gap_scissor_bigram:reach" = -0.35
"gap_scissor_bigram:curl" = -0.6
"gap_scissor_bigram:reach:discordant" = -0.55
"gap_scissor_bigram:curl:concordant" = -0.75
"gap_scissor_bigram:reach:concordant:left_ring-left_index" = -0.65
"gap_scissor_bigram:reach:discordant:left_index-left_ring" = -0.8
"gap_scissor_bigram:curl:concordant:left_middle-left_pinky" = -1.15
"gap_scissor_bigram:reach:discordant:left_middle-left_pinky" = -0.95
"lateral_stretch_bigram:curl" = -1.0
"same_row_adjacent_finger:left_ring-left_pinky" = -0.3
"same_row_adjacent_finger:right_ring-right_pinky" = -0.15
"same_row_adjacent_finger:left_middle-left_index" = 0.2
"same_row_adjacent_finger:right_middle-right_index" = 0.15
"row_change_bigram:concordant:reach" = 0.0
"row_change_bigram:discordant:reach" = -0.45
"row_change_bigram:concordant:curl" = -0.8
"row_change_bigram:discordant:curl" = -0.2
"redirect:left:outer_to_outer" = -1.8
"redirect:left:outer_to_inner" = -1.35
"redirect:left:inner_to_outer" = -1.0
"redirect:left:inner_to_inner" = -0.8
"redirect:right:outer_to_outer" = -1.8
"redirect:right:outer_to_inner" = -1.35
"redirect:right:inner_to_outer" = -1.0
"redirect:right:inner_to_inner" = -0.8
"redirect_role_pivot:left_pinky" = -0.15
"redirect_role_pivot:right_pinky" = -0.15
"redirect_role_pivot:left_ring" = 0.0
"redirect_role_pivot:right_ring" = 0.0
"redirect_role_pivot:left_middle" = 0.0
"redirect_role_pivot:right_middle" = 0.0
"redirect_role_pivot:left_index" = 0.0
"redirect_role_pivot:right_index" = 0.0
"redirect_role_pre:left_pinky" = -0.05
"redirect_role_pre:right_pinky" = -0.05
"redirect_role_pre:left_ring" = -0.15
"redirect_role_pre:right_ring" = -0.15
"redirect_role_pre:left_middle" = 0.05
"redirect_role_pre:right_middle" = 0.05
"redirect_role_pre:left_index" = 0.05
"redirect_role_pre:right_index" = 0.05
"redirect_role_post:left_pinky" = -0.25
"redirect_role_post:right_pinky" = -0.25
"redirect_role_post:left_ring" = -0.05
"redirect_role_post:right_ring" = -0.05
"redirect_role_post:left_middle" = 0.05
"redirect_role_post:right_middle" = 0.05
"redirect_role_post:left_index" = -0.05
"redirect_role_post:right_index" = -0.05
"redirect_involvement:left_pinky" = -0.75
"redirect_involvement:right_pinky" = -0.75
"redirect_involvement:left_ring" = -0.35
"redirect_involvement:right_ring" = -0.35
"redirect_involvement:left_middle" = 0.1
"redirect_involvement:right_middle" = 0.1
"redirect_involvement:left_index" = 0.0
"redirect_involvement:right_index" = 0.0
"""


def load_config(path: str | Path | None = None) -> AnalyzerConfig:
    if path is None:
        data = tomllib.loads(DEFAULT_CONFIG_TEXT)
    else:
        config_path = Path(path)
        if config_path.suffix == ".json":
            data = json.loads(config_path.read_text(encoding="utf-8"))
        elif config_path.suffix in {".toml", ".tml"}:
            data = tomllib.loads(config_path.read_text(encoding="utf-8"))
        else:
            raise ValueError(f"Unsupported config format '{config_path.suffix}'. Use .toml or .json.")

    analysis = data.get("analysis", {})
    weights = data.get("weights", {})
    return AnalyzerConfig(
        max_skip_distance=int(analysis.get("max_skip_distance", 1)),
        report_top_n=int(analysis.get("report_top_n", 8)),
        category_weights={str(k): float(v) for k, v in weights.get("categories", {}).items()},
        exact_weights={str(k): float(v) for k, v in weights.get("exact", {}).items()},
    )
