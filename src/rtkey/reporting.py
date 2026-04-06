from __future__ import annotations

import json
from typing import Protocol, Sequence

from rtkey.compact import (
    has_adjacent_same_finger_travel,
    has_same_finger_repeat,
    is_alternate,
    is_bad_gap_scissor_pair,
    is_bad_lateral_stretch_pair,
    is_bad_redirect,
    is_bad_same_finger,
    is_bad_scissor_pair,
    is_bad_skip_scissor_pair,
    is_inward,
    is_lateral_stretch_pair,
    is_redirect,
    is_skip_scissor_pair,
    pair_direction,
    trigram_roll_direction,
)
from rtkey.corpus import CorpusStats
from rtkey.geometry import get_geometry
from rtkey.models import AnalysisResult, AnalyzerConfig, GeneratedLayout, GenerationResult, Layout
from rtkey.patterns import FINGER_RANK, key_for_char
from rtkey.metrics import compute_compact_debug, compute_compact_summary, compute_spacebar_recommendation

_HIGHER_IS_BETTER = {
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


class _PatternItemLike(Protocol):
    pattern: str
    count: int
    percent: float


class _PatternSectionLike(Protocol):
    title: str
    items: Sequence[_PatternItemLike]


def render_layout(layout: Layout) -> str:
    geometry = get_geometry(layout.geometry)
    lines = [f"Layout: {layout.name}", f"Geometry: {layout.geometry}"]
    char_rows = _format_layout_rows(layout)
    for row_index, row in enumerate(geometry.rows):
        split_index = _split_index(row)
        chars = char_rows[row_index]
        finger_left = " | ".join(f"{key}:{geometry.keys[key].finger}" for key in row[:split_index])
        finger_right = " | ".join(f"{key}:{geometry.keys[key].finger}" for key in row[split_index:])
        fingers = f"{finger_left}{_row_gap(row_index)}{finger_right}".rstrip()
        lines.append(chars)
        lines.append(fingers)
    return "\n".join(lines)


def render_corpus(corpus: CorpusStats) -> str:
    lines = [
        "Corpus Summary",
        f"Normalized characters: {corpus.total_chars}",
        f"Unique unigrams: {len(corpus.unigrams)}",
        f"Unique bigrams: {len(corpus.bigrams)}",
        f"Unique trigrams: {len(corpus.trigrams)}",
    ]
    for distance, skipgrams in sorted(corpus.skipgrams.items()):
        lines.append(f"Unique skipgrams (distance={distance}): {len(skipgrams)}")
    lines.append(f"Top unigrams: {_top_items(corpus.unigrams)}")
    lines.append(f"Top bigrams: {_top_items(corpus.bigrams)}")
    lines.append(f"Top trigrams: {_top_items(corpus.trigrams)}")
    return "\n".join(lines)


def render_analysis_text(
    layout: Layout,
    corpus: CorpusStats,
    result: AnalysisResult,
    config: AnalyzerConfig,
    corpus_label: str | None = None,
    verbose: bool = False,
    benchmark_ranges: dict[str, tuple[float, float]] | None = None,
) -> str:
    corpus_label = corpus_label or "corpus"
    summary = compute_compact_summary(layout, corpus)
    spacebar = compute_spacebar_recommendation(layout, corpus)
    debug = compute_compact_debug(layout, corpus)

    lines = [
        _format_score_line(layout.name, result.total_score, benchmark_ranges),
        f"{corpus_label} | {result.corpus_coverage * 100:.2f}",
        "",
        *_format_layout_heatmap(layout, corpus, with_legend=False),
        "",
        _format_metric_line("Alt", summary["alt"], value_key="alt", benchmark_ranges=benchmark_ranges),
        _format_metric_line(
            "Rol",
            summary["rol"],
            value_key="rol",
            inward=summary["rol_in"],
            inward_key="rol_in",
            outward=summary["rol_out"],
            outward_key="rol_out",
            benchmark_ranges=benchmark_ranges,
        ),
        _format_metric_line(
            "One",
            summary["one"],
            value_key="one",
            inward=summary["one_in"],
            inward_key="one_in",
            outward=summary["one_out"],
            outward_key="one_out",
            benchmark_ranges=benchmark_ranges,
        ),
        _format_metric_line(
            "Rtl",
            summary["rtl"],
            value_key="rtl",
            inward=summary["rtl_in"],
            inward_key="rtl_in",
            outward=summary["rtl_out"],
            outward_key="rtl_out",
            benchmark_ranges=benchmark_ranges,
        ),
        _format_metric_line("Red", summary["red"], value_key="red", bad=summary["red_bad"], bad_key="red_bad", benchmark_ranges=benchmark_ranges),
        _format_metric_line("SFB", summary["sfb"], value_key="sfb", bad=summary["sfb_bad"], bad_key="sfb_bad", benchmark_ranges=benchmark_ranges),
        _format_metric_line(
            "SFS",
            summary["sfs"],
            value_key="sfs",
            bad=summary["sfs_bad"],
            bad_key="sfs_bad",
            red=summary["sfs_red"],
            red_key="sfs_red",
            alt=summary["sfs_alt"],
            alt_key="sfs_alt",
            benchmark_ranges=benchmark_ranges,
        ),
        _format_metric_line(
            "SSc",
            summary["sks"],
            value_key="sks",
            bad=summary["sks_bad"],
            bad_key="sks_bad",
            red=summary["sks_red"],
            red_key="sks_red",
            alt=summary["sks_alt"],
            alt_key="sks_alt",
            benchmark_ranges=benchmark_ranges,
        ),
        _format_metric_line(
            "Scr",
            summary["scs"],
            value_key="scs",
            bad=summary["scs_bad"],
            bad_key="scs_bad",
            inward=summary["scs_in"],
            inward_key="scs_in",
            outward=summary["scs_out"],
            outward_key="scs_out",
            benchmark_ranges=benchmark_ranges,
        ) if not verbose else _format_metric_line(
            "Srs",
            summary["srs"],
            value_key="srs",
            bad=summary["srs_bad"],
            bad_key="srs_bad",
            inward=summary["srs_in"],
            inward_key="srs_in",
            outward=summary["srs_out"],
            outward_key="srs_out",
            benchmark_ranges=benchmark_ranges,
        ),
        *([] if not verbose else [
            _format_metric_line(
                "HSr",
                summary["hsr"],
                value_key="hsr",
                bad=summary["hsr_bad"],
                bad_key="hsr_bad",
                inward=summary["hsr_in"],
                inward_key="hsr_in",
                outward=summary["hsr_out"],
                outward_key="hsr_out",
                benchmark_ranges=benchmark_ranges,
            ),
            _format_metric_line(
                "Gsr",
                summary["gsr"],
                value_key="gsr",
                bad=summary["gsr_bad"],
                bad_key="gsr_bad",
                inward=summary["gsr_in"],
                inward_key="gsr_in",
                outward=summary["gsr_out"],
                outward_key="gsr_out",
                benchmark_ranges=benchmark_ranges,
            ),
            _format_metric_line(
                "Hgs",
                summary["hgs"],
                value_key="hgs",
                bad=summary["hgs_bad"],
                bad_key="hgs_bad",
                inward=summary["hgs_in"],
                inward_key="hgs_in",
                outward=summary["hgs_out"],
                outward_key="hgs_out",
                benchmark_ranges=benchmark_ranges,
            ),
        ]),
        _format_metric_line("LSB", summary["lsb"], value_key="lsb", bad=summary["lsb_bad"], bad_key="lsb_bad", benchmark_ranges=benchmark_ranges),
        _format_spacebar_line(spacebar["left"], spacebar["right"]),
        "",
        "Finger usage (%):",
        _format_finger_usage_header(result.finger_usage),
        _format_finger_usage_row(result.finger_usage),
        "",
        "Hand usage:",
        _format_hand_usage_header(result.hand_usage),
        _format_hand_usage_row(result.hand_usage),
    ]

    if verbose:
        lines.extend(
            [
                "",
                "Compact debug:",
                f"  repeat bigrams: {_format_percent(debug['repeat_bigram_percent'])}%",
                f"  repeat skipgrams: {_format_percent(debug['repeat_skipgram_percent'])}%",
                f"  repeat trigrams: {_format_percent(debug['repeat_trigram_percent'])}%",
                f"  bad redirects: {_format_percent(summary['red_bad'])}%",
                f"  bad SFBs: {_format_percent(summary['sfb_bad'])}%",
                f"  bad SFSs: {_format_percent(summary['sfs_bad'])}%",
                f"  bad SScs: {_format_percent(summary['sks_bad'])}%",
                f"  gap scissors: {_format_percent(summary['gsr'])}% (half: {_format_percent(summary['hgs'])}%)",
                f"  bad LSBs: {_format_percent(summary['lsb_bad'])}%",
                "  top bad SFB pairs:",
                *_format_top_counter(debug["top_bad_sfb_pairs"]),
                "  top bad SFS skipgrams:",
                *_format_top_counter(debug["top_bad_sfs_skipgrams"]),
                "  top SFB pairs:",
                *_format_top_counter(debug["top_sfb_pairs"]),
                "  top SFS skipgrams:",
                *_format_top_counter(debug["top_sfs_skipgrams"]),
                "  top SFB trigrams:",
                *_format_top_counter(debug["top_sfb_trigrams"]),
                "  top SFS trigrams:",
                *_format_top_counter(debug["top_sfs_trigrams"]),
                "",
                "Category breakdown:",
            ]
        )
        for category, score in sorted(result.category_scores.items(), key=lambda item: item[1], reverse=True):
            lines.append(f"  {category}: {score:.6f}")
        lines.extend(
            [
                "",
                "Top negative buckets:",
                *_format_bucket_list(result, reverse=False, limit=config.report_top_n),
                "",
                "Top positive buckets:",
                *_format_bucket_list(result, reverse=True, limit=config.report_top_n),
                "",
                "Roll and gap highlights:",
                "  negative:",
                *_format_bucket_list(
                    result,
                    reverse=False,
                    limit=config.report_top_n,
                    include_categories={
                        "inroll",
                        "outroll",
                        "scissor",
                        "scissor_skipgram",
                    },
                ),
                "  positive:",
                *_format_bucket_list(
                    result,
                    reverse=True,
                    limit=config.report_top_n,
                    include_categories={
                        "inroll",
                        "outroll",
                        "scissor",
                        "scissor_skipgram",
                    },
                ),
                "",
                "Compact family summary:",
                f"  redirects: good {_format_percent(summary['red'] - summary['red_bad'])}% | bad {_format_percent(summary['red_bad'])}%",
                f"  SFBs: good {_format_percent(summary['sfb'] - summary['sfb_bad'])}% | bad {_format_percent(summary['sfb_bad'])}%",
                f"  SFSs: good {_format_percent(summary['sfs'] - summary['sfs_bad'])}% | bad {_format_percent(summary['sfs_bad'])}%",
                f"  SScs: good {_format_percent(summary['sks'] - summary['sks_bad'])}% | bad {_format_percent(summary['sks_bad'])}%",
                f"  Scrs: adjacent {_format_percent(summary['srs'])}% | gap {_format_percent(summary['gsr'])}%",
                f"  half-only: HSr {_format_percent(summary['hsr'])}% | Hgs {_format_percent(summary['hgs'])}%",
                f"  LSBs: good {_format_percent(summary['lsb'] - summary['lsb_bad'])}% | bad {_format_percent(summary['lsb_bad'])}%",
                "",
                "Exact bucket stats:",
            ]
        )
        for bucket, stat in sorted(result.buckets.items()):
            lines.append(
                f"  {bucket} | count={stat.count} patterns={stat.distinct_patterns} "
                f"freq={stat.frequency:.6f} weight={stat.weight:.3f} score={stat.score:.6f}"
            )
    return "\n".join(lines)


def render_analysis_json(layout: Layout, result: AnalysisResult) -> str:
    payload = {
        "layout": {
            "name": layout.name,
            "geometry": layout.geometry,
            "position_to_char": layout.position_to_char,
        },
        "analysis": result.to_dict(),
    }
    return json.dumps(payload, indent=2, sort_keys=True)


def render_top_layouts(
    entries: list[tuple[str, float, float | None]],
    *,
    corpus_label: str | None = None,
    sort_metric: str = "score",
    filters: Sequence[str] | None = None,
    home_rows: bool = False,
) -> str:
    lines = [f"Top Layouts | {corpus_label or 'corpus'}"]
    details: list[str] = []
    if home_rows:
        details.append("home_rows")
    if sort_metric != "score":
        details.append(f"sort={sort_metric}")
    if filters:
        details.append(f"filter={', '.join(filters)}")
    if details:
        lines.append(" | ".join(details))
    lines.append("")
    if not entries:
        lines.append("(none)")
        return "\n".join(lines)
    for index, (name, score, metric) in enumerate(entries, start=1):
        line = f"{index:>2}. {name:<24} {score:.6f}"
        if sort_metric != "score" and metric is not None:
            line += f" | {sort_metric.upper()}: {metric:.2f}"
        lines.append(line)
    return "\n".join(lines)


def render_generated_layouts(
    generation: GenerationResult,
    *,
    base_layout_name: str,
    corpus_label: str | None = None,
    locked: str | None = None,
) -> str:
    lines = [f"Generated Layouts | {base_layout_name} | {corpus_label or 'corpus'}"]
    lines.append(f"Locked: {locked or '(none)'}")
    lines.append(f"Distinct layouts tested: {generation.distinct_layouts_tested}")
    if not generation.entries:
        lines.extend(["", "(none)"])
        return "\n".join(lines)

    for index, entry in enumerate(generation.entries, start=1):
        lines.extend(
            [
                "",
                f"{index:>2}. {entry.layout.name:<24} {entry.score:.6f}",
                *_format_layout_rows(entry.layout),
            ]
        )
    return "\n".join(lines)


def render_pattern_sections(
    heading: str,
    sections: Sequence[_PatternSectionLike],
    *,
    layout_name: str,
    corpus_label: str | None = None,
) -> str:
    lines = [f"{heading} | {layout_name} | {corpus_label or 'corpus'}"]
    for section in sections:
        title = section.title
        items = section.items
        lines.extend(["", f"{title}:"])
        if not items:
            lines.append("  (none)")
            continue
        for index, item in enumerate(items, start=1):
            lines.append(f"{index:>2}. {item.pattern:<8} {item.count:>6}  {item.percent:>6.2f}%")
    return "\n".join(lines)


def _top_items(items: dict[str, int], limit: int = 5) -> str:
    if not items:
        return "(none)"
    top = sorted(items.items(), key=lambda item: (-item[1], item[0]))[:limit]
    return ", ".join(f"{name}:{count}" for name, count in top)


def _format_bucket_list(
    result: AnalysisResult,
    reverse: bool,
    limit: int,
    include_categories: set[str] | None = None,
) -> list[str]:
    stats = sorted(result.buckets.values(), key=lambda stat: stat.score, reverse=reverse)
    if include_categories is not None:
        stats = [stat for stat in stats if stat.category in include_categories]
    stats = [stat for stat in stats if stat.score != 0.0][:limit]
    if not stats:
        return ["  (none)"]
    return [f"  {stat.bucket}: {stat.score:.6f}" for stat in stats]


def _format_top_counter(items: list[tuple[str, int]]) -> list[str]:
    if not items:
        return ["  (none)"]
    return [f"  {name}: {count}" for name, count in items]


def _format_layout_heatmap(layout: Layout, corpus: CorpusStats, with_legend: bool = True) -> list[str]:
    geometry = get_geometry(layout.geometry)
    assigned_chars = sorted(layout.char_to_position)
    if not assigned_chars:
        return ["  (empty)"]

    counts = [corpus.unigrams.get(char, 0) for char in assigned_chars]
    min_count = min(counts)
    max_count = max(counts)
    lines: list[str] = []
    for row_index, row in enumerate(geometry.rows):
        split_index = _split_index(row)
        left = [_render_colored_token(layout.position_to_char.get(key, "."), corpus, min_count, max_count) for key in row[:split_index]]
        right = [_render_colored_token(layout.position_to_char.get(key, "."), corpus, min_count, max_count) for key in row[split_index:]]
        lines.append(f"{' '.join(left)}{_row_gap(row_index)}{' '.join(right)}".rstrip())
    if with_legend:
        lines.append("color scale: white = rare, red = frequent")
    return lines


def _format_layout_rows(layout: Layout) -> list[str]:
    geometry = get_geometry(layout.geometry)
    lines: list[str] = []
    for row_index, row in enumerate(geometry.rows):
        split_index = _split_index(row)
        left = " ".join(layout.position_to_char.get(key, ".") for key in row[:split_index])
        right = " ".join(layout.position_to_char.get(key, ".") for key in row[split_index:])
        lines.append(f"{left}{_row_gap(row_index)}{right}".rstrip())
    return lines


def _render_colored_token(token: str, corpus: CorpusStats, min_count: int, max_count: int) -> str:
    if len(token) != 1:
        return token
    count = corpus.unigrams.get(token, 0)
    if max_count == min_count:
        intensity = 0.0
    else:
        intensity = (count - min_count) / (max_count - min_count)
    green_blue = max(0, min(255, int(round(255 * (1.0 - intensity)))))
    return f"\x1b[38;2;255;{green_blue};{green_blue}m{token}\x1b[0m"


def _row_gap(row_index: int) -> str:
    return "   "


def _split_index(row: list[str]) -> int:
    return len(row) // 2


def _format_metric_line(
    label: str,
    value: float,
    *,
    value_key: str | None = None,
    bad: float | None = None,
    bad_key: str | None = None,
    inward: float | None = None,
    inward_key: str | None = None,
    outward: float | None = None,
    outward_key: str | None = None,
    red: float | None = None,
    red_key: str | None = None,
    alt: float | None = None,
    alt_key: str | None = None,
    benchmark_ranges: dict[str, tuple[float, float]] | None = None,
) -> str:
    parts = [f"{label}: {_format_metric_percent(value, value_key, benchmark_ranges)}"]
    if bad is not None:
        parts.append(f"(Bad: {_format_metric_percent(bad, bad_key, benchmark_ranges)})")
    if inward is not None and outward is not None:
        parts.append(
            "(In/Out: "
            f"{_format_metric_percent(inward, inward_key, benchmark_ranges)} | "
            f"{_format_metric_percent(outward, outward_key, benchmark_ranges)})"
        )
    if red is not None and alt is not None:
        parts.append(
            "(Red/Alt: "
            f"{_format_metric_percent(red, red_key, benchmark_ranges)} | "
            f"{_format_metric_percent(alt, alt_key, benchmark_ranges)})"
        )
    return " ".join(parts)


def _format_spacebar_line(left: float, right: float) -> str:
    preferred = "Left" if left >= right else "Right"
    return f"Spc: Left {left:.2f} | Right {right:.2f} (Best: {preferred})"


def _format_metric_percent(
    value: float,
    metric_key: str | None,
    benchmark_ranges: dict[str, tuple[float, float]] | None,
) -> str:
    text = _format_percent(value)
    if not metric_key or not benchmark_ranges or metric_key not in benchmark_ranges:
        return text
    minimum, maximum = benchmark_ranges[metric_key]
    if maximum == minimum:
        intensity = 0.5
    else:
        normalized = (value - minimum) / (maximum - minimum)
        intensity = normalized if metric_key in _HIGHER_IS_BETTER else (1.0 - normalized)
    return _colorize_red_yellow_green(text, intensity)


def _format_score_line(
    layout_name: str,
    score: float,
    benchmark_ranges: dict[str, tuple[float, float]] | None,
) -> str:
    text = f"{score:.6f}"
    if not benchmark_ranges or "score" not in benchmark_ranges:
        return f"{layout_name} | {text}"
    minimum, maximum = benchmark_ranges["score"]
    if maximum == minimum:
        intensity = 0.5
    else:
        intensity = (score - minimum) / (maximum - minimum)
    return f"{layout_name} | {_colorize_red_yellow_green(text, intensity)}"


def _format_finger_usage_row(distribution: dict[str, float]) -> str:
    _, values = _finger_usage_values(distribution)
    min_value = min(values) if values else 0.0
    max_value = max(values) if values else 0.0
    widths = _column_widths(["lp", "lr", "lm", "li", "ri", "rm", "rr", "rp"], [_format_usage(value) for value in values])
    left = [
        _color_percent(_format_usage(value).ljust(widths[index]), value, min_value, max_value)
        for index, value in enumerate(values[:4])
    ]
    right = [
        _color_percent(_format_usage(value).ljust(widths[index + 4]), value, min_value, max_value)
        for index, value in enumerate(values[4:])
    ]
    return f"{' '.join(left)} | {' '.join(right)}"


def _format_finger_usage_header(distribution: dict[str, float]) -> str:
    labels, values = _finger_usage_values(distribution)
    widths = _column_widths(labels, [_format_usage(value) for value in values])
    left = [label.ljust(widths[index]) for index, label in enumerate(labels[:4])]
    right = [label.ljust(widths[index + 4]) for index, label in enumerate(labels[4:])]
    return f"{' '.join(left)} | {' '.join(right)}".rstrip()


def _format_hand_usage_row(distribution: dict[str, float]) -> str:
    left = distribution.get("left", 0.0) * 100
    right = distribution.get("right", 0.0) * 100
    widths = _column_widths(["LH", "RH"], [_format_usage(left), _format_usage(right)])
    left_text = _color_percent_absolute(_format_usage(left).ljust(widths[0]), left)
    right_text = _color_percent_absolute(_format_usage(right).ljust(widths[1]), right)
    return f"{left_text} | {right_text}"


def _format_hand_usage_header(distribution: dict[str, float]) -> str:
    left = distribution.get("left", 0.0) * 100
    right = distribution.get("right", 0.0) * 100
    widths = _column_widths(["LH", "RH"], [_format_usage(left), _format_usage(right)])
    return f"{'LH'.ljust(widths[0])} | {'RH'.ljust(widths[1])}".rstrip()


def _color_percent(text: str, value: float, min_value: float, max_value: float) -> str:
    if max_value == min_value:
        intensity = 0.0
    else:
        intensity = (value - min_value) / (max_value - min_value)
    return _colorize_text(text, intensity)


def _color_percent_absolute(text: str, value: float) -> str:
    intensity = max(0.0, min(1.0, (value - 40.0) / 20.0))
    return _colorize_text(text, intensity)


def _colorize_text(text: str, intensity: float) -> str:
    green_blue = max(0, min(255, int(round(255 * (1.0 - intensity)))))
    return f"\x1b[38;2;255;{green_blue};{green_blue}m{text}\x1b[0m"


def _colorize_red_yellow_green(text: str, intensity: float) -> str:
    intensity = max(0.0, min(1.0, intensity))
    if intensity <= 0.5:
        ratio = intensity / 0.5
        red = 255
        green = int(round(255 * ratio))
    else:
        ratio = (intensity - 0.5) / 0.5
        red = int(round(255 * (1.0 - ratio)))
        green = 255
    return f"\x1b[38;2;{red};{green};0m{text}\x1b[0m"



def _format_percent(value: float) -> str:
    return f"{value:.2f}"


def _format_usage(value: float) -> str:
    return f"{value:.1f}"


def _finger_usage_values(distribution: dict[str, float]) -> tuple[list[str], list[float]]:
    order = [
        "left_pinky",
        "left_ring",
        "left_middle",
        "left_index",
        "right_index",
        "right_middle",
        "right_ring",
        "right_pinky",
    ]
    labels = ["lp", "lr", "lm", "li", "ri", "rm", "rr", "rp"]
    values = [distribution.get(name, 0.0) * 100 for name in order]
    return labels, values


def _column_widths(labels: list[str], values: list[str]) -> list[int]:
    return [max(len(label), len(value)) for label, value in zip(labels, values, strict=True)]
