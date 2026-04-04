from __future__ import annotations

import json
import tomllib
from pathlib import Path

from rtkey.models import AnalyzerConfig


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
    return AnalyzerConfig(
        max_skip_distance=int(analysis.get("max_skip_distance", 1)),
        report_top_n=int(analysis.get("report_top_n", 8)),
        score_offset=float(analysis.get("score_offset", 0.0)),
        skip_multiplier=float(derived.get("skip_multiplier", 0.0)),
        category_weights={str(k): float(v) for k, v in weights.get("categories", {}).items()},
        exact_weights={str(k): float(v) for k, v in weights.get("exact", {}).items()},
    )
