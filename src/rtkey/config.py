from __future__ import annotations

import json
import tomllib
from pathlib import Path

from rtkey.models import AnalyzerConfig, GenerationConfig


_CAP_METRIC_ALIASES = {
    "sfb": "sfb",
    "sfbs": "sfb",
    "sbs": "sfb",
    "sfs": "sfs",
    "ssc": "sks",
    "sscs": "sks",
    "skipscissor": "sks",
    "skipscissors": "sks",
    "skip_scissor": "sks",
    "skip_scissors": "sks",
    "scissor": "scs",
    "scissors": "scs",
    "scr": "scs",
    "scrs": "scs",
    "scs": "scs",
}


def _normalize_generation_cap_name(name: str) -> str:
    normalized = name.strip().lower()
    return _CAP_METRIC_ALIASES.get(normalized, normalized)


def load_config(path: str | Path) -> AnalyzerConfig:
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
    generation = data.get("generation", {})
    generation_caps = generation.get("caps", {})
    return AnalyzerConfig(
        max_skip_distance=int(analysis.get("max_skip_distance", 1)),
        report_top_n=int(analysis.get("report_top_n", 8)),
        score_offset=float(analysis.get("score_offset", 0.0)),
        skip_multiplier=float(derived.get("skip_multiplier", 0.0)),
        category_weights={str(k): float(v) for k, v in weights.get("categories", {}).items()},
        exact_weights={str(k): float(v) for k, v in weights.get("exact", {}).items()},
        generation=GenerationConfig(
            baseline_layout=str(generation.get("baseline_layout", "colemak")).strip().lower(),
            compare_metrics=tuple(
                _normalize_generation_cap_name(str(metric))
                for metric in generation.get("compare_metrics", ("sfb", "sfs"))
            ),
            max_attempts=int(generation.get("max_attempts", 4)),
            step_multiplier=int(generation.get("step_multiplier", 2)),
            restart_multiplier=int(generation.get("restart_multiplier", 2)),
            caps={_normalize_generation_cap_name(str(k)): float(v) for k, v in generation_caps.items()},
        ),
    )
