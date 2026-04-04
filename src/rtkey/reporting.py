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
    is_bad_outward_roll_pair,
    pair_direction,
    trigram_roll_direction,
)
from rtkey.corpus import CorpusStats
from rtkey.geometry import get_geometry
from rtkey.models import AnalysisResult, AnalyzerConfig, GeneratedLayout, GenerationResult, Layout
from rtkey.patterns import FINGER_RANK, key_for_char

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
    summary = _compute_compact_summary(layout, corpus)
    spacebar = _compute_spacebar_recommendation(layout, corpus)
    debug = _compute_compact_debug(layout, corpus)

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
            bad=summary["rol_bad"],
            bad_key="rol_bad",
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
            "SKS",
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
            "Scs",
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
                f"  bad rolls: {_format_percent(summary['rol_bad'])}%",
                f"  bad redirects: {_format_percent(summary['red_bad'])}%",
                f"  bad SFBs: {_format_percent(summary['sfb_bad'])}%",
                f"  bad SFSs: {_format_percent(summary['sfs_bad'])}%",
                f"  bad SKSs: {_format_percent(summary['sks_bad'])}%",
                f"  gap scissors: {_format_percent(summary['gsr'])}% (half: {_format_percent(summary['hgs'])}%)",
                f"  bad LSBs: {_format_percent(summary['lsb_bad'])}%",
                "  top bad outward roll pairs:",
                *_format_top_counter(debug["top_bad_outward_roll_pairs"]),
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
                        "inward_roll_bigram",
                        "outward_roll_bigram",
                        "bad_outward_roll_bigram",
                        "gap_scissor_bigram",
                        "row_change_bigram",
                    },
                ),
                "  positive:",
                *_format_bucket_list(
                    result,
                    reverse=True,
                    limit=config.report_top_n,
                    include_categories={
                        "inward_roll_bigram",
                        "outward_roll_bigram",
                        "bad_outward_roll_bigram",
                        "gap_scissor_bigram",
                        "row_change_bigram",
                    },
                ),
                "",
                "Compact family summary:",
                f"  rolls: good {_format_percent(summary['rol'] - summary['rol_bad'])}% | bad {_format_percent(summary['rol_bad'])}%",
                f"  redirects: good {_format_percent(summary['red'] - summary['red_bad'])}% | bad {_format_percent(summary['red_bad'])}%",
                f"  SFBs: good {_format_percent(summary['sfb'] - summary['sfb_bad'])}% | bad {_format_percent(summary['sfb_bad'])}%",
                f"  SFSs: good {_format_percent(summary['sfs'] - summary['sfs_bad'])}% | bad {_format_percent(summary['sfs_bad'])}%",
                f"  SKSs: good {_format_percent(summary['sks'] - summary['sks_bad'])}% | bad {_format_percent(summary['sks_bad'])}%",
                f"  scissors: adjacent {_format_percent(summary['srs'])}% | gap {_format_percent(summary['gsr'])}%",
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


def _compute_compact_summary(layout: Layout, corpus: CorpusStats) -> dict[str, float]:
    supported_chars = set(layout.char_to_position)
    total_bigrams = 0
    total_skipgrams = 0
    total_trigrams = 0

    alt = 0
    roll_in = 0
    roll_out = 0
    rol_bad = 0
    srs = 0
    srs_bad = 0
    srs_in = 0
    srs_out = 0
    hsr = 0
    hsr_bad = 0
    hsr_in = 0
    hsr_out = 0
    gsr = 0
    gsr_bad = 0
    gsr_in = 0
    gsr_out = 0
    hgs = 0
    hgs_bad = 0
    hgs_in = 0
    hgs_out = 0
    lsb = 0
    lsb_bad = 0

    one = 0
    one_in = 0
    one_out = 0
    rtl = 0
    rtl_in = 0
    rtl_out = 0
    red = 0
    red_bad = 0
    sfb = 0
    sfb_bad = 0
    sfs = 0
    sfs_bad = 0
    sfs_red = 0
    sfs_alt = 0
    sks = 0
    sks_bad = 0
    sks_red = 0
    sks_alt = 0

    for pair, count in corpus.bigrams.items():
        if any(char not in supported_chars for char in pair):
            continue
        total_bigrams += count
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if pair[0] != pair[1] and first.finger == second.finger:
            sfb += count
            if is_bad_same_finger(first, second):
                sfb_bad += count
        if first.hand == second.hand and first.finger != second.finger:
            inward = is_inward(first, second)
            finger_gap = abs(FINGER_RANK[first.finger] - FINGER_RANK[second.finger])
            row_gap = abs(first.row - second.row)

            if is_lateral_stretch_pair(first, second):
                lsb += count
                if is_bad_lateral_stretch_pair(first, second):
                    lsb_bad += count

            if finger_gap == 1 and row_gap > 0:
                srs += count
                if is_bad_scissor_pair(first, second):
                    srs_bad += count
                if inward:
                    srs_in += count
                else:
                    srs_out += count
                if row_gap == 1:
                    hsr += count
                    if is_bad_scissor_pair(first, second):
                        hsr_bad += count
                    if inward:
                        hsr_in += count
                    else:
                        hsr_out += count
            if finger_gap == 2 and row_gap > 0:
                gsr += count
                if is_bad_gap_scissor_pair(first, second):
                    gsr_bad += count
                if inward:
                    gsr_in += count
                else:
                    gsr_out += count
                if row_gap == 1:
                    hgs += count
                    if is_bad_gap_scissor_pair(first, second):
                        hgs_bad += count
                    if inward:
                        hgs_in += count
                    else:
                        hgs_out += count

    skipgram_counts = corpus.skipgrams.get(1, {})
    for pair, count in skipgram_counts.items():
        if any(char not in supported_chars for char in pair):
            continue
        total_skipgrams += count
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if pair[0] == pair[1]:
            continue
        if first.finger != second.finger:
            if is_skip_scissor_pair(first, second):
                sks += count
                if is_bad_skip_scissor_pair(first, second):
                    sks_bad += count
            continue
        sfs += count
        if is_bad_same_finger(first, second):
            sfs_bad += count

    for trigram, count in corpus.trigrams.items():
        if any(char not in supported_chars for char in trigram):
            continue
        total_trigrams += count
        keys = [key_for_char(layout, char) for char in trigram]
        hands = [key.hand for key in keys]
        fingers = [key.finger for key in keys]
        ranks = [FINGER_RANK[finger] for finger in fingers]

        if (
            trigram[0] != trigram[2]
            and fingers[0] == fingers[2]
        ):
            if hands[0] == hands[1] == hands[2]:
                sfs_red += count
            elif hands[0] != hands[1] and hands[0] == hands[2]:
                sfs_alt += count

        if trigram[0] != trigram[2] and is_skip_scissor_pair(keys[0], keys[2]):
            if hands[0] == hands[1] == hands[2]:
                sks_red += count
            elif hands[0] != hands[1] and hands[0] == hands[2]:
                sks_alt += count

        if is_alternate(hands) and not has_same_finger_repeat(fingers):
            alt += count
            continue

        if hands[0] == hands[1] != hands[2]:
            if is_bad_outward_roll_pair(keys[0], keys[1]):
                rol_bad += count
            direction = pair_direction(keys[0], keys[1])
            if direction == "in":
                roll_in += count
            elif direction == "out":
                roll_out += count
            continue

        if hands[0] != hands[1] == hands[2]:
            if is_bad_outward_roll_pair(keys[1], keys[2]):
                rol_bad += count
            direction = pair_direction(keys[1], keys[2])
            if direction == "in":
                roll_in += count
            elif direction == "out":
                roll_out += count
            continue

        if len(set(hands)) == 1:
            if has_same_finger_repeat(fingers):
                continue
            redirect = is_redirect(ranks)
            roll_dir = trigram_roll_direction(ranks, fingers)
            if redirect:
                red += count
                if is_bad_redirect(keys):
                    red_bad += count
            elif roll_dir == "in":
                one_in += count
            elif roll_dir == "out":
                one_out += count

    one = one_in + one_out
    rol = roll_in + roll_out
    rtl = rol + one
    rtl_in = roll_in + one_in
    rtl_out = roll_out + one_out
    srs = srs_in + srs_out
    hsr = hsr_in + hsr_out
    scs = srs + gsr
    scs_bad = srs_bad + gsr_bad
    scs_in = srs_in + gsr_in
    scs_out = srs_out + gsr_out

    return {
        "alt": _to_percent(alt, total_trigrams),
        "rol": _to_percent(rol, total_trigrams),
        "rol_bad": _to_percent(rol_bad, total_trigrams),
        "rol_in": _to_percent(roll_in, total_trigrams),
        "rol_out": _to_percent(roll_out, total_trigrams),
        "one": _to_percent(one, total_trigrams),
        "one_in": _to_percent(one_in, total_trigrams),
        "one_out": _to_percent(one_out, total_trigrams),
        "rtl": _to_percent(rtl, total_trigrams),
        "rtl_in": _to_percent(rtl_in, total_trigrams),
        "rtl_out": _to_percent(rtl_out, total_trigrams),
        "red": _to_percent(red, total_trigrams),
        "red_bad": _to_percent(red_bad, total_trigrams),
        "sfb": _to_percent(sfb, total_bigrams),
        "sfb_bad": _to_percent(sfb_bad, total_bigrams),
        "sfs": _to_percent(sfs, total_skipgrams),
        "sfs_bad": _to_percent(sfs_bad, total_skipgrams),
        "sfs_red": _to_percent(sfs_red, total_skipgrams),
        "sfs_alt": _to_percent(sfs_alt, total_skipgrams),
        "sks": _to_percent(sks, total_skipgrams),
        "sks_bad": _to_percent(sks_bad, total_skipgrams),
        "sks_red": _to_percent(sks_red, total_skipgrams),
        "sks_alt": _to_percent(sks_alt, total_skipgrams),
        "scs": _to_percent(scs, total_bigrams),
        "scs_bad": _to_percent(scs_bad, total_bigrams),
        "scs_in": _to_percent(scs_in, total_bigrams),
        "scs_out": _to_percent(scs_out, total_bigrams),
        "srs": _to_percent(srs, total_bigrams),
        "srs_bad": _to_percent(srs_bad, total_bigrams),
        "srs_in": _to_percent(srs_in, total_bigrams),
        "srs_out": _to_percent(srs_out, total_bigrams),
        "hsr": _to_percent(hsr, total_bigrams),
        "hsr_bad": _to_percent(hsr_bad, total_bigrams),
        "hsr_in": _to_percent(hsr_in, total_bigrams),
        "hsr_out": _to_percent(hsr_out, total_bigrams),
        "gsr": _to_percent(gsr, total_bigrams),
        "gsr_bad": _to_percent(gsr_bad, total_bigrams),
        "gsr_in": _to_percent(gsr_in, total_bigrams),
        "gsr_out": _to_percent(gsr_out, total_bigrams),
        "hgs": _to_percent(hgs, total_bigrams),
        "hgs_bad": _to_percent(hgs_bad, total_bigrams),
        "hgs_in": _to_percent(hgs_in, total_bigrams),
        "hgs_out": _to_percent(hgs_out, total_bigrams),
        "lsb": _to_percent(lsb, total_bigrams),
        "lsb_bad": _to_percent(lsb_bad, total_bigrams),
    }


def _compute_spacebar_recommendation(layout: Layout, corpus: CorpusStats) -> dict[str, float]:
    supported_chars = set(layout.char_to_position)
    hand_loads = {"left": 0.0, "right": 0.0}
    vowel_loads = {"left": 0, "right": 0}
    vowels = {"a", "e", "i", "o", "u"}

    for char, count in corpus.unigrams.items():
        if char not in supported_chars:
            continue
        hand = key_for_char(layout, char).hand
        # Baseline workload: a hand that already types more letters should be less likely to own space.
        hand_loads[hand] += count * 0.35
        if char in vowels:
            vowel_loads[hand] += count

    for pair, count in corpus.bigrams.items():
        if any(char not in supported_chars for char in pair):
            continue
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if first.hand != second.hand:
            continue
        hand = first.hand

        if pair[0] != pair[1] and first.finger == second.finger:
            hand_loads[hand] += count * 1.1
            if is_bad_same_finger(first, second):
                hand_loads[hand] += count * 0.35
            continue

        if first.finger == second.finger:
            continue

        finger_gap = abs(FINGER_RANK[first.finger] - FINGER_RANK[second.finger])
        row_gap = abs(first.row - second.row)

        if is_lateral_stretch_pair(first, second):
            hand_loads[hand] += count * 0.35
            if is_bad_lateral_stretch_pair(first, second):
                hand_loads[hand] += count * 0.15

        if finger_gap == 1 and row_gap > 0:
            hand_loads[hand] += count * 0.45
            if is_bad_scissor_pair(first, second):
                hand_loads[hand] += count * 0.2
        elif finger_gap == 2 and row_gap > 0:
            hand_loads[hand] += count * 0.3
            if is_bad_gap_scissor_pair(first, second):
                hand_loads[hand] += count * 0.15

    for trigram, count in corpus.trigrams.items():
        if any(char not in supported_chars for char in trigram):
            continue
        keys = [key_for_char(layout, char) for char in trigram]
        hands = [key.hand for key in keys]
        fingers = [key.finger for key in keys]
        ranks = [FINGER_RANK[finger] for finger in fingers]

        if has_same_finger_repeat(fingers):
            continue

        if hands[0] == hands[1] != hands[2]:
            hand = hands[0]
            hand_loads[hand] += count * 0.25
            if is_bad_outward_roll_pair(keys[0], keys[1]):
                hand_loads[hand] += count * 0.15
            continue

        if hands[0] != hands[1] == hands[2]:
            hand = hands[1]
            hand_loads[hand] += count * 0.25
            if is_bad_outward_roll_pair(keys[1], keys[2]):
                hand_loads[hand] += count * 0.15
            continue

        if len(set(hands)) != 1:
            continue

        hand = hands[0]
        if is_redirect(ranks):
            hand_loads[hand] += count * 0.6
            if is_bad_redirect(keys):
                hand_loads[hand] += count * 0.2
            continue

        if trigram_roll_direction(ranks, fingers) in {"in", "out"}:
            hand_loads[hand] += count * 0.18

    total_chars = max(corpus.total_chars, 1)
    left_load = hand_loads["left"] / total_chars
    right_load = hand_loads["right"] / total_chars
    base_delta = (right_load - left_load) * 1.8

    total_vowels = vowel_loads["left"] + vowel_loads["right"]
    vowel_bias = 0.0
    if total_vowels:
        left_vowel_share = vowel_loads["left"] / total_vowels
        right_vowel_share = vowel_loads["right"] / total_vowels
        # Softly prefer the vowel hand for space, unless overall load clearly points the other way.
        vowel_bias = (left_vowel_share - right_vowel_share) * 0.35

    overload_guard = abs(left_load - right_load)
    if overload_guard >= 0.09:
        vowel_bias *= 0.35

    delta = max(-0.45, min(0.45, base_delta + vowel_bias))
    return {
        "left": 1.0 + delta,
        "right": 1.0 - delta,
    }


def _compute_compact_debug(layout: Layout, corpus: CorpusStats) -> dict[str, float | list[tuple[str, int]]]:
    supported_chars = set(layout.char_to_position)
    repeat_bigrams = 0
    total_bigrams = 0
    total_skipgrams = 0
    repeat_trigrams = 0
    total_trigrams = 0
    sfb_pairs: dict[str, int] = {}
    bad_sfb_pairs: dict[str, int] = {}
    sfs_trigrams: dict[str, int] = {}
    sfs_skipgrams: dict[str, int] = {}
    bad_sfs_skipgrams: dict[str, int] = {}
    bad_outward_roll_pairs: dict[str, int] = {}

    for pair, count in corpus.bigrams.items():
        if any(char not in supported_chars for char in pair):
            continue
        total_bigrams += count
        if pair[0] == pair[1]:
            repeat_bigrams += count
            continue
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if first.finger == second.finger:
            sfb_pairs[pair] = sfb_pairs.get(pair, 0) + count
            if is_bad_same_finger(first, second):
                bad_sfb_pairs[pair] = bad_sfb_pairs.get(pair, 0) + count
        elif is_bad_outward_roll_pair(first, second):
            bad_outward_roll_pairs[pair] = bad_outward_roll_pairs.get(pair, 0) + count

    skipgram_counts = corpus.skipgrams.get(1, {})
    for pair, count in skipgram_counts.items():
        if any(char not in supported_chars for char in pair):
            continue
        total_skipgrams += count
        first = key_for_char(layout, pair[0])
        second = key_for_char(layout, pair[1])
        if pair[0] == pair[1] or first.finger != second.finger:
            continue
        sfs_skipgrams[pair] = sfs_skipgrams.get(pair, 0) + count
        if is_bad_same_finger(first, second):
            bad_sfs_skipgrams[pair] = bad_sfs_skipgrams.get(pair, 0) + count
        matching_trigrams = [
            trigram
            for trigram in corpus.trigrams
            if trigram[0] == pair[0]
            and trigram[2] == pair[1]
            and all(char in supported_chars for char in trigram)
        ]
        for trigram in matching_trigrams:
            sfs_trigrams[trigram] = sfs_trigrams.get(trigram, 0) + corpus.trigrams[trigram]

    for trigram, count in corpus.trigrams.items():
        if any(char not in supported_chars for char in trigram):
            continue
        total_trigrams += count
        if trigram[0] == trigram[1] or trigram[1] == trigram[2] or trigram[0] == trigram[2]:
            repeat_trigrams += count

    sfb_trigram_family: dict[str, int] = {}
    for trigram, count in corpus.trigrams.items():
        if any(char not in supported_chars for char in trigram):
            continue
        fingers = [key_for_char(layout, char).finger for char in trigram]
        if has_adjacent_same_finger_travel(trigram, fingers):
            sfb_trigram_family[trigram] = sfb_trigram_family.get(trigram, 0) + count

    return {
        "repeat_bigram_percent": _to_percent(repeat_bigrams, total_bigrams),
        "repeat_skipgram_percent": _to_percent(
            sum(count for pair, count in skipgram_counts.items() if len(pair) == 2 and pair[0] == pair[1]),
            total_skipgrams,
        ),
        "repeat_trigram_percent": _to_percent(repeat_trigrams, total_trigrams),
        "top_bad_outward_roll_pairs": sorted(bad_outward_roll_pairs.items(), key=lambda item: (-item[1], item[0]))[:8],
        "top_bad_sfb_pairs": sorted(bad_sfb_pairs.items(), key=lambda item: (-item[1], item[0]))[:8],
        "top_bad_sfs_skipgrams": sorted(bad_sfs_skipgrams.items(), key=lambda item: (-item[1], item[0]))[:8],
        "top_sfb_pairs": sorted(sfb_pairs.items(), key=lambda item: (-item[1], item[0]))[:8],
        "top_sfs_skipgrams": sorted(sfs_skipgrams.items(), key=lambda item: (-item[1], item[0]))[:8],
        "top_sfb_trigrams": sorted(sfb_trigram_family.items(), key=lambda item: (-item[1], item[0]))[:8],
        "top_sfs_trigrams": sorted(sfs_trigrams.items(), key=lambda item: (-item[1], item[0]))[:8],
    }


def _to_percent(value: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return (value / denominator) * 100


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
