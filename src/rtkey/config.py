from __future__ import annotations

import json
import tomllib
from pathlib import Path

from rtkey.models import AnalyzerConfig


DEFAULT_CONFIG_TEXT = """
[analysis]
max_skip_distance = 1
report_top_n = 8
score_offset = 1.0

[weights.derived]
skip_multiplier = 0.2

[weights.categories]
same_finger_bigram = -4.2
sus_roll_bigram = -0.28
lateral_stretch_bigram = -0.22
inward_roll = 0.02
inward_roll_bigram = 0.02

[weights.exact]
"finger_overload_unigram:pinky" = -0.45
"finger_overload_unigram:ring" = -0.24
"finger_overload_unigram:middle" = -0.16
"finger_overload_unigram:index" = -0.03
"position_usage_unigram:q" = -0.08
"position_usage_unigram:a" = -0.03
"position_usage_unigram:lshift" = -0.28
"position_usage_unigram:w" = -0.06
"position_usage_unigram:z" = 0.04
"position_usage_unigram:k" = 0.08
"position_usage_unigram:m" = 0.07
"position_usage_unigram:comma" = 0.07
"position_usage_unigram:j" = 0.01
"position_usage_unigram:i" = -0.08
"position_usage_unigram:t" = -0.10
"position_usage_unigram:u" = -0.16
"same_finger_bigram:pinky" = -4.6
"same_finger_bigram:ring" = -3.9
"same_finger_bigram:middle" = -4.0
"same_finger_bigram:index" = -3.6
"inward_roll_bigram:same_row:flat:middle-index" = 0.05
"outward_roll_bigram:same_row:flat:pinky-ring" = -0.6
"outward_roll_bigram:adjacent_row:curl:pinky-ring" = -1.1
"outward_roll_bigram:adjacent_row:reach:pinky-ring" = -0.9
"outward_roll_bigram:same_row:flat:pinky-middle" = -0.1
"outward_roll_bigram:adjacent_row:curl:ring-middle" = -0.15
"scissor_bigram:pinky" = -1.1
"scissor_bigram:ring" = -0.75
"scissor_bigram:middle" = -0.35
"scissor_bigram:index" = -0.18
"scissor_bigram:middle-index:reach" = -0.18
"lateral_stretch_bigram:curl" = -0.25
"lateral_stretch_bigram:curl:ring-index" = -0.15
"lateral_stretch_bigram:reach" = -0.4
"redirect_involvement:pinky" = -0.95
"redirect_involvement:ring" = -0.45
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
    derived = weights.get("derived", {})
    return AnalyzerConfig(
        max_skip_distance=int(analysis.get("max_skip_distance", 1)),
        report_top_n=int(analysis.get("report_top_n", 8)),
        score_offset=float(analysis.get("score_offset", 0.0)),
        skip_multiplier=float(derived.get("skip_multiplier", 0.0)),
        category_weights={str(k): float(v) for k, v in weights.get("categories", {}).items()},
        exact_weights={str(k): float(v) for k, v in weights.get("exact", {}).items()},
    )
