from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from rtkey.analyzer import analyze_layout
from rtkey.corpus import CorpusStats
from rtkey.layouts import load_layout
from rtkey.models import AnalyzerConfig
from rtkey.reporting import _compute_compact_summary


POPULAR_LAYOUT_FILES = [
    "rain.toml",
    "sturdy.toml",
    "canary.toml",
    "gallium.toml",
    "semimak.toml",
    "mtgap.toml",
    "apt.toml",
    "recurva.toml",
    "nerps.toml",
    "whorf.toml",
    "colemak.toml",
    "dvorak.toml",
]

BENCHMARK_TOP_N = 15

HIGHER_IS_BETTER = {
    "alt",
    "rol",
    "rol_in",
    "rol_out",
    "one",
    "one_in",
    "one_out",
    "rtl",
    "rtl_in",
    "rtl_out",
}


@dataclass(frozen=True)
class BenchmarkEntry:
    layout_name: str
    score: float
    summary: dict[str, float]


def benchmark_layout_dir() -> Path:
    return Path("examples/layouts")


def compute_top_benchmark_entries(
    corpus: CorpusStats,
    config: AnalyzerConfig,
    layout_dir: Path | None = None,
    limit: int = BENCHMARK_TOP_N,
) -> list[BenchmarkEntry]:
    layout_dir = layout_dir or benchmark_layout_dir()
    entries: list[BenchmarkEntry] = []

    for path in sorted(layout_dir.glob("*.toml")):
        layout = load_layout(path)
        result = analyze_layout(layout, corpus, config)
        entries.append(
            BenchmarkEntry(
                layout_name=path.name,
                score=result.total_score,
                summary=_compute_compact_summary(layout, corpus),
            )
        )

    entries.sort(key=lambda entry: (entry.score, entry.layout_name), reverse=True)
    return entries[:limit]


def compute_compact_benchmark_ranges(
    corpus: CorpusStats,
    config: AnalyzerConfig,
    layout_dir: Path | None = None,
    limit: int = BENCHMARK_TOP_N,
) -> dict[str, tuple[float, float]]:
    entries = compute_top_benchmark_entries(corpus, config, layout_dir=layout_dir, limit=limit)
    if not entries:
        return {}

    metric_names = entries[0].summary.keys()
    ranges = {
        metric: (
            min(entry.summary[metric] for entry in entries),
            max(entry.summary[metric] for entry in entries),
        )
        for metric in metric_names
    }
    ranges["score"] = (
        min(entry.score for entry in entries),
        max(entry.score for entry in entries),
    )
    return ranges
