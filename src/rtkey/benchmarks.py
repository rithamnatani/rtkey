from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from rtkey.analyzer import analyze_layout
from rtkey.corpus import CorpusStats
from rtkey.geometry import get_geometry
from rtkey.layouts import load_layout
from rtkey.models import AnalyzerConfig
from rtkey.metrics import compute_compact_summary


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

SUMMARY_METRICS = frozenset(
    {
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
        "red",
        "red_bad",
        "sfb",
        "sfb_bad",
        "sfs",
        "sfs_bad",
        "sfs_red",
        "sfs_alt",
        "sks",
        "sks_bad",
        "sks_red",
        "sks_alt",
        "scs",
        "scs_bad",
        "scs_in",
        "scs_out",
        "srs",
        "srs_bad",
        "srs_in",
        "srs_out",
        "hsr",
        "hsr_bad",
        "hsr_in",
        "hsr_out",
        "gsr",
        "gsr_bad",
        "gsr_in",
        "gsr_out",
        "hgs",
        "hgs_bad",
        "hgs_in",
        "hgs_out",
        "lsb",
        "lsb_bad",
    }
)

_METRIC_ALIASES = {
    "score": "score",
    **{metric: metric for metric in SUMMARY_METRICS},
    "alts": "alt",
    "roll": "rol",
    "rolls": "rol",
    "ones": "one",
    "reds": "red",
    "redirect": "red",
    "redirects": "red",
    "sfbs": "sfb",
    "sfss": "sfs",
    "skipscissor": "sks",
    "skipscissors": "sks",
    "skip_scissor": "sks",
    "skip_scissors": "sks",
    "ssc": "sks",
    "sscs": "sks",
    "scissors": "scs",
    "scr": "scs",
    "scrs": "scs",
    "lsbs": "lsb",
}

_FILTER_OPERATORS = {
    "<": lambda left, right: left < right,
    "<=": lambda left, right: left <= right,
    ">": lambda left, right: left > right,
    ">=": lambda left, right: left >= right,
    "=": lambda left, right: left == right,
    "==": lambda left, right: left == right,
    "!=": lambda left, right: left != right,
}

_FILTER_OPERATOR_ALIASES = {
    "lt": "<",
    "le": "<=",
    "gt": ">",
    "ge": ">=",
    "eq": "=",
    "ne": "!=",
}

_FILTER_PATTERN = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_-]*)\s*(<=|>=|==|=|!=|<|>)\s*(-?(?:\d+(?:\.\d*)?|\.\d+))\s*$"
)


@dataclass(frozen=True)
class BenchmarkEntry:
    layout_name: str
    score: float
    summary: dict[str, float]
    home_row: tuple[str, ...]


@dataclass(frozen=True)
class BenchmarkFilter:
    metric: str
    operator: str
    value: float


_BENCHMARK_ENTRY_CACHE: dict[tuple[object, ...], list[BenchmarkEntry]] = {}
_TOP_BENCHMARK_CACHE: dict[tuple[object, ...], list[BenchmarkEntry]] = {}
_BENCHMARK_RANGE_CACHE: dict[tuple[object, ...], dict[str, tuple[float, float]]] = {}


def benchmark_layout_dir() -> Path:
    return Path("examples/layouts")


def _config_cache_key(config: AnalyzerConfig) -> tuple[object, ...]:
    return (
        config.max_skip_distance,
        config.report_top_n,
        config.score_offset,
        config.skip_multiplier,
        tuple(sorted(config.category_weights.items())),
        tuple(sorted(config.exact_weights.items())),
    )


def _layout_dir_snapshot(layout_dir: Path) -> tuple[tuple[str, int], ...]:
    return tuple(
        (path.name, path.stat().st_mtime_ns)
        for path in sorted(layout_dir.glob("*.toml"))
    )


def _layout_signature(path: Path) -> tuple[tuple[str, str], ...]:
    layout = load_layout(path)
    return tuple(sorted(layout.position_to_char.items()))


def _dedupe_layout_paths(layout_dir: Path, snapshot: tuple[tuple[str, int], ...]) -> list[Path]:
    grouped: dict[tuple[tuple[str, str], ...], list[Path]] = {}
    for file_name, _ in snapshot:
        path = layout_dir / file_name
        grouped.setdefault(_layout_signature(path), []).append(path)
    return [min(paths, key=_layout_name_preference_key) for paths in grouped.values()]


def _layout_name_preference_key(path: Path) -> tuple[object, ...]:
    stem = path.stem.lower()
    digit_count = sum(char.isdigit() for char in stem)
    separator_count = stem.count("_") + stem.count("-")
    vowel_count = sum(char in "aeiou" for char in stem)
    alpha_count = sum(char.isalpha() for char in stem)
    return (
        digit_count,
        separator_count,
        -vowel_count,
        -alpha_count,
        stem,
    )


def _home_row_signature_for_layout(layout) -> tuple[str, ...]:
    geometry = get_geometry(layout.geometry)
    return tuple(layout.position_to_char.get(key_id, ".") for key_id in geometry.rows[1])


def normalize_metric_name(metric: str) -> str:
    normalized = metric.strip().lower().replace("-", "_")
    canonical = _METRIC_ALIASES.get(normalized)
    if canonical is not None:
        return canonical
    available = ", ".join(["score", *sorted(SUMMARY_METRICS)])
    raise ValueError(f"Unknown metric '{metric}'. Available metrics: {available}")


def parse_benchmark_filter(raw_filter: list[str]) -> BenchmarkFilter:
    if len(raw_filter) == 1:
        match = _FILTER_PATTERN.match(raw_filter[0])
        if match is None:
            raise ValueError(
                "Filter must look like 'metric < value', for example --filter \"sfb < 3\"."
            )
        metric_name, operator, raw_value = match.groups()
    elif len(raw_filter) == 3:
        metric_name, operator, raw_value = raw_filter
    else:
        raise ValueError(
            "Filter must be either a single expression like \"sfb < 3\" or three arguments like sfb '<' 3."
        )

    operator = _FILTER_OPERATOR_ALIASES.get(operator.lower(), operator)

    if operator not in _FILTER_OPERATORS:
        allowed = ", ".join([*_FILTER_OPERATORS, *sorted(_FILTER_OPERATOR_ALIASES)])
        raise ValueError(f"Unsupported filter operator '{operator}'. Use one of: {allowed}")

    try:
        value = float(raw_value)
    except ValueError as exc:
        raise ValueError(f"Filter value '{raw_value}' is not a number.") from exc

    return BenchmarkFilter(
        metric=normalize_metric_name(metric_name),
        operator=operator,
        value=value,
    )


def format_benchmark_filter(filter_spec: BenchmarkFilter) -> str:
    return f"{filter_spec.metric} {filter_spec.operator} {filter_spec.value:g}"


def metric_value(entry: BenchmarkEntry, metric: str) -> float:
    if metric == "score":
        return entry.score
    return entry.summary[metric]


def metric_higher_is_better(metric: str) -> bool:
    return metric == "score" or metric in HIGHER_IS_BETTER


def sort_benchmark_entries(entries: list[BenchmarkEntry], metric: str) -> list[BenchmarkEntry]:
    metric = normalize_metric_name(metric)
    if metric == "score":
        return sorted(entries, key=lambda entry: (-entry.score, entry.layout_name))
    if metric_higher_is_better(metric):
        return sorted(
            entries,
            key=lambda entry: (-metric_value(entry, metric), -entry.score, entry.layout_name),
        )
    return sorted(
        entries,
        key=lambda entry: (metric_value(entry, metric), -entry.score, entry.layout_name),
    )


def filter_benchmark_entries(
    entries: list[BenchmarkEntry],
    filters: list[BenchmarkFilter],
) -> list[BenchmarkEntry]:
    filtered = list(entries)
    for filter_spec in filters:
        comparator = _FILTER_OPERATORS[filter_spec.operator]
        filtered = [
            entry
            for entry in filtered
            if comparator(metric_value(entry, filter_spec.metric), filter_spec.value)
        ]
    return filtered


def select_benchmark_entries(
    entries: list[BenchmarkEntry],
    *,
    sort_metric: str = "score",
    filters: list[BenchmarkFilter] | None = None,
    limit: int | None = BENCHMARK_TOP_N,
) -> list[BenchmarkEntry]:
    selected = filter_benchmark_entries(entries, filters or [])
    ranked = sort_benchmark_entries(selected, sort_metric)
    if limit is None:
        return ranked
    return ranked[:limit]


def select_home_row_entries(
    entries: list[BenchmarkEntry],
    *,
    sort_metric: str = "score",
    filters: list[BenchmarkFilter] | None = None,
    limit: int | None = BENCHMARK_TOP_N,
) -> list[BenchmarkEntry]:
    ranked = select_benchmark_entries(
        entries,
        sort_metric=sort_metric,
        filters=filters,
        limit=None,
    )
    selected: list[BenchmarkEntry] = []
    seen_home_rows: set[tuple[str, ...]] = set()
    for entry in ranked:
        if entry.home_row in seen_home_rows:
            continue
        seen_home_rows.add(entry.home_row)
        selected.append(entry)
        if limit is not None and len(selected) >= limit:
            break
    return selected


def compute_benchmark_entries(
    corpus: CorpusStats,
    config: AnalyzerConfig,
    layout_dir: Path | None = None,
) -> list[BenchmarkEntry]:
    layout_dir = (layout_dir or benchmark_layout_dir()).resolve()
    snapshot = _layout_dir_snapshot(layout_dir)
    cache_key = (
        id(corpus),
        _config_cache_key(config),
        str(layout_dir),
        snapshot,
    )
    cached = _BENCHMARK_ENTRY_CACHE.get(cache_key)
    if cached is not None:
        return cached

    entries: list[BenchmarkEntry] = []
    for path in _dedupe_layout_paths(layout_dir, snapshot):
        layout = load_layout(path)
        result = analyze_layout(layout, corpus, config)
        entries.append(
            BenchmarkEntry(
                layout_name=path.name,
                score=result.total_score,
                summary=compute_compact_summary(layout, corpus),
                home_row=_home_row_signature_for_layout(layout),
            )
        )

    entries.sort(key=lambda entry: (-entry.score, entry.layout_name))
    _BENCHMARK_ENTRY_CACHE[cache_key] = entries
    return entries


def compute_top_benchmark_entries(
    corpus: CorpusStats,
    config: AnalyzerConfig,
    layout_dir: Path | None = None,
    limit: int = BENCHMARK_TOP_N,
) -> list[BenchmarkEntry]:
    layout_dir = (layout_dir or benchmark_layout_dir()).resolve()
    snapshot = _layout_dir_snapshot(layout_dir)
    cache_key = (
        id(corpus),
        _config_cache_key(config),
        str(layout_dir),
        snapshot,
        limit,
    )
    cached = _TOP_BENCHMARK_CACHE.get(cache_key)
    if cached is not None:
        return cached

    top_entries = compute_benchmark_entries(corpus, config, layout_dir=layout_dir)[:limit]
    _TOP_BENCHMARK_CACHE[cache_key] = top_entries
    return top_entries


def compute_compact_benchmark_ranges(
    corpus: CorpusStats,
    config: AnalyzerConfig,
    layout_dir: Path | None = None,
    limit: int = BENCHMARK_TOP_N,
) -> dict[str, tuple[float, float]]:
    layout_dir = (layout_dir or benchmark_layout_dir()).resolve()
    snapshot = _layout_dir_snapshot(layout_dir)
    cache_key = (
        id(corpus),
        _config_cache_key(config),
        str(layout_dir),
        snapshot,
        limit,
    )
    cached = _BENCHMARK_RANGE_CACHE.get(cache_key)
    if cached is not None:
        return cached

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
    _BENCHMARK_RANGE_CACHE[cache_key] = ranges
    return ranges
