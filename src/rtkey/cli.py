from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rtkey.analyzer import analyze_layout
from rtkey.benchmarks import (
    compute_benchmark_entries,
    compute_compact_benchmark_ranges,
    compute_top_benchmark_entries,
    format_benchmark_filter,
    metric_value,
    normalize_metric_name,
    parse_benchmark_filter,
    select_benchmark_entries,
    select_home_row_entries,
)
from rtkey.config import load_config
from rtkey.corpus import load_corpus, load_corpus_for_chars
from rtkey.generator import generate_layouts
from rtkey.inspectors import (
    collect_lsb_sections,
    collect_redirect_sections,
    collect_scissor_sections,
    collect_skip_scissor_sections,
    collect_sfb_sections,
    collect_sfs_sections,
)
from rtkey.layouts import MOVABLE_BLANK, load_layout
from rtkey.perf import benchmark_analyze, render_benchmark_json, render_benchmark_text
from rtkey.reporting import (
    render_analysis_json,
    render_analysis_text,
    render_corpus,
    render_generated_layouts,
    render_layout,
    render_pattern_sections,
    render_top_layouts,
)
from rtkey.metrics import compute_compact_summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rtkey", description="Analyze keyboard layouts.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    show_layout = subparsers.add_parser("show-layout", help="Validate and display a layout.")
    show_layout.add_argument("layout", nargs="?", help="Layout name or path. Defaults to qwerty.toml.")

    show_corpus = subparsers.add_parser("show-corpus", help="Validate and summarize a corpus.")
    show_corpus.add_argument("--corpus", help="Corpus name or path. Defaults to e4000.txt.")
    show_corpus.add_argument("--config", help="Config name or path. Defaults to default.toml.")

    top = subparsers.add_parser("top", help="Rank example layouts for the current corpus and config.")
    top.add_argument("--corpus", help="Corpus name or path. Defaults to e4000.txt.")
    top.add_argument("--config", help="Config name or path. Defaults to default.toml.")
    top.add_argument("--limit", type=int, default=15, help="Number of layouts to show. Defaults to 15.")
    top.add_argument(
        "--sort",
        default="score",
        help="Metric to sort by. Defaults to score. Lower-is-better metrics sort ascending automatically.",
    )
    top.add_argument(
        "--filter",
        dest="filters",
        action="append",
        nargs="+",
        help=(
            'Filter layouts by metric, for example --filter "sfb < 3", '
            '--filter sfb "<" 3, or PowerShell-safe --filter sfb le 3. Repeatable.'
        ),
    )
    top.add_argument(
        "--hr",
        action="store_true",
        help="Show the top scoring representative for each distinct home row.",
    )

    scissors = subparsers.add_parser("scissors", help="Show the most common scissor bigrams for a layout.")
    _add_analysis_arguments(scissors)

    lsbs = subparsers.add_parser("lsbs", help="Show the most common lateral-stretch bigrams for a layout.")
    _add_analysis_arguments(lsbs)

    sfbs = subparsers.add_parser("sfbs", help="Show the most common same-finger bigrams for a layout.")
    _add_analysis_arguments(sfbs)

    sfss = subparsers.add_parser("sfss", help="Show the most common same-finger skipgrams for a layout.")
    _add_analysis_arguments(sfss)

    skipscissors = subparsers.add_parser("skipscissors", help="Show the most common skip-scissor skipgrams for a layout.")
    _add_analysis_arguments(skipscissors)

    redirects = subparsers.add_parser("redirects", help="Show the most common redirect trigrams for a layout.")
    _add_analysis_arguments(redirects)

    analyze = subparsers.add_parser("analyze", help="Analyze a layout and print a text report.")
    _add_analysis_arguments(analyze)
    analyze.add_argument("--verbose", action="store_true", help="Include detailed bucket breakdowns.")

    benchmark = subparsers.add_parser("benchmark", help="Benchmark analyze for a layout and corpus.")
    _add_analysis_arguments(benchmark)
    benchmark.add_argument("--iterations", type=int, default=20, help="Measured iterations. Defaults to 20.")
    benchmark.add_argument("--warmup", type=int, default=3, help="Warmup iterations. Defaults to 3.")
    benchmark.add_argument("--format", choices=("text", "json"), default="text")

    gen = subparsers.add_parser("gen", help="Generate improved layouts with simulated annealing.")
    _add_analysis_arguments(gen)
    gen.add_argument("locked", nargs="?", help='Characters to keep fixed, for example "asdf jkl;".')
    gen.add_argument("--pins", help='Characters to keep fixed, for example "asdf jkl;".')
    gen.add_argument("--steps", type=int, default=400, help="Annealing steps per restart. Defaults to 400.")
    gen.add_argument("--restarts", type=int, default=12, help="Restart count. Defaults to 12.")
    gen.add_argument(
        "--trigram-precision",
        type=int,
        default=1000,
        help="Top supported trigrams to use during search. Defaults to 1000.",
    )
    gen.add_argument(
        "--pair-limit",
        type=int,
        default=12,
        help="Max swap partners to keep per character. Set to 0 to consider all swaps. Defaults to 12.",
    )
    gen.add_argument("--seed", type=int, help="Optional random seed for reproducible generation.")

    report = subparsers.add_parser("report", help="Analyze a layout and render text or JSON.")
    _add_analysis_arguments(report)
    report.add_argument("--format", choices=("text", "json"), default="text")
    report.add_argument("--verbose", action="store_true", help="Include detailed bucket breakdowns in text mode.")

    return parser


def _add_analysis_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("layout", nargs="?", help="Layout name or path. Defaults to qwerty.toml.")
    parser.add_argument("--corpus", help="Corpus name or path. Defaults to e4000.txt.")
    parser.add_argument("--config", help="Config name or path. Defaults to default.toml.")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        layout_path = _resolve_layout_path(getattr(args, "layout", None))
        corpus_path = _resolve_corpus_path(getattr(args, "corpus", None))
        config_path = _resolve_config_path(getattr(args, "config", None))

        if args.command == "show-layout":
            layout = load_layout(layout_path)
            print(render_layout(layout))
            return 0

        if args.command == "show-corpus":
            config = load_config(config_path)
            corpus = load_corpus(corpus_path, max_skip_distance=config.max_skip_distance)
            print(render_corpus(corpus))
            return 0

        if args.command == "top":
            config = load_config(config_path)
            corpus = load_corpus(corpus_path, max_skip_distance=config.max_skip_distance)
            all_entries = compute_benchmark_entries(corpus, config)
            sort_metric = normalize_metric_name(args.sort)
            filters = [parse_benchmark_filter(raw_filter) for raw_filter in (args.filters or [])]
            if args.hr:
                entries = select_home_row_entries(
                    all_entries,
                    sort_metric=sort_metric,
                    filters=filters,
                    limit=args.limit,
                )
            else:
                entries = select_benchmark_entries(
                    all_entries,
                    sort_metric=sort_metric,
                    filters=filters,
                    limit=args.limit,
                )
            print(
                render_top_layouts(
                    [
                        (
                            entry.layout_name,
                            entry.score,
                            None if sort_metric == "score" else metric_value(entry, sort_metric),
                        )
                        for entry in entries
                    ],
                    corpus_label=corpus_path.stem,
                    sort_metric=sort_metric,
                    filters=[format_benchmark_filter(filter_spec) for filter_spec in filters],
                    home_rows=args.hr,
                )
            )
            return 0

        if args.command in {"scissors", "lsbs", "sfbs", "sfss", "skipscissors", "redirects"}:
            layout = load_layout(layout_path)
            config = load_config(config_path)
            corpus = load_corpus(corpus_path, max_skip_distance=config.max_skip_distance)
            if args.command == "scissors":
                sections = collect_scissor_sections(layout, corpus)
                heading = "Scissors"
            elif args.command == "lsbs":
                sections = collect_lsb_sections(layout, corpus)
                heading = "LSBs"
            elif args.command == "sfbs":
                sections = collect_sfb_sections(layout, corpus)
                heading = "SFBs"
            elif args.command == "sfss":
                sections = collect_sfs_sections(layout, corpus)
                heading = "SFSs"
            elif args.command == "skipscissors":
                sections = collect_skip_scissor_sections(layout, corpus)
                heading = "Skip Scissors"
            else:
                sections = collect_redirect_sections(layout, corpus)
                heading = "Redirects"
            print(
                render_pattern_sections(
                    heading,
                    sections,
                    layout_name=layout.name,
                    corpus_label=corpus_path.stem,
                )
            )
            return 0

        if args.command == "gen":
            if args.locked and args.pins:
                raise ValueError("Pass locked keys either positionally or with --pins, not both.")
            locked = args.pins if args.pins is not None else args.locked
            layout = load_layout(layout_path)
            config = load_config(config_path)
            letter_count = sum(1 for char in layout.char_to_position if char.isalpha())
            if letter_count == 0:
                allowed_chars = set(layout.position_to_char.values()) - {MOVABLE_BLANK}
                corpus = load_corpus_for_chars(
                    corpus_path,
                    allowed_chars,
                    max_skip_distance=config.max_skip_distance,
                )
            else:
                corpus = load_corpus(corpus_path, max_skip_distance=config.max_skip_distance)
            generated = _generate_layouts_until_config_satisfied(
                layout=layout,
                corpus=corpus,
                config=config,
                locked=locked,
                steps=args.steps,
                restarts=args.restarts,
                seed=args.seed,
                trigram_precision=args.trigram_precision,
                swap_partner_limit=args.pair_limit,
            )
            print(
                render_generated_layouts(
                    generated,
                    base_layout_name=layout.name,
                    corpus_label=corpus_path.stem,
                    locked=locked,
                )
            )
            return 0

        if args.command == "benchmark":
            layout = load_layout(layout_path)
            config = load_config(config_path)
            corpus = load_corpus(corpus_path, max_skip_distance=config.max_skip_distance)
            metrics = benchmark_analyze(
                layout,
                corpus,
                config,
                iterations=args.iterations,
                warmup_iterations=args.warmup,
            )
            if args.format == "json":
                print(render_benchmark_json(metrics))
            else:
                print(render_benchmark_text(metrics, corpus_label=corpus_path.stem))
            return 0

        layout = load_layout(layout_path)
        config = load_config(config_path)
        corpus = load_corpus(corpus_path, max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)
        benchmark_ranges = compute_compact_benchmark_ranges(corpus, config)

        if args.command == "analyze" or args.format == "text":
            print(
                render_analysis_text(
                    layout,
                    corpus,
                    result,
                    config,
                    corpus_label=corpus_path.stem,
                    verbose=args.verbose,
                    benchmark_ranges=benchmark_ranges,
                )
            )
        else:
            print(render_analysis_json(layout, result))
        return 0
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

DEFAULT_LAYOUT = "qwerty.toml"
DEFAULT_CORPUS = "mixed.txt"
DEFAULT_CONFIG = "default.toml"


def _generate_layouts_until_config_satisfied(
    *,
    layout,
    corpus,
    config,
    locked: str | None,
    steps: int,
    restarts: int,
    seed: int | None,
    trigram_precision: int | None,
    swap_partner_limit: int | None,
):
    generation = config.generation
    baseline_summary = None
    if generation.baseline_layout:
        baseline_layout = load_layout(_resolve_layout_path(generation.baseline_layout))
        baseline_summary = compute_compact_summary(baseline_layout, corpus)
    current_layout = layout
    current_steps = steps
    current_restarts = restarts
    current_seed = seed
    current_pair_limit = swap_partner_limit
    last_generated = None

    for _ in range(max(1, generation.max_attempts)):
        generated = generate_layouts(
            current_layout,
            corpus,
            config,
            locked=locked,
            steps=current_steps,
            restarts=current_restarts,
            top_n=3,
            seed=current_seed,
            trigram_precision=trigram_precision,
            swap_partner_limit=current_pair_limit,
        )
        last_generated = generated
        if generated.entries:
            current_layout = generated.entries[0].layout

        current_steps *= max(1, generation.step_multiplier)
        current_restarts *= max(1, generation.restart_multiplier)
        if current_seed is not None:
            current_seed += 1

    if current_pair_limit not in (None, 0):
        rescue_layout = layout
        rescue_steps = steps
        rescue_restarts = restarts
        rescue_seed = seed
        for _ in range(max(1, generation.max_attempts)):
            generated = generate_layouts(
                rescue_layout,
                corpus,
                config,
                locked=locked,
                steps=rescue_steps,
                restarts=rescue_restarts,
                top_n=3,
                seed=rescue_seed,
                trigram_precision=trigram_precision,
                swap_partner_limit=0,
            )
            last_generated = generated
            if generated.entries:
                rescue_layout = generated.entries[0].layout
            rescue_steps *= max(1, generation.step_multiplier)
            rescue_restarts *= max(1, generation.restart_multiplier)
            if rescue_seed is not None:
                rescue_seed += 1

    if last_generated is not None:
        return last_generated
    raise ValueError(_format_generation_cap_failure(config, corpus, baseline_summary))


def _meets_generation_caps(
    layout,
    corpus,
    config,
    *,
    baseline_summary: dict[str, float] | None,
    enforce_baseline: bool = True,
) -> bool:
    summary = compute_compact_summary(layout, corpus)
    if enforce_baseline and baseline_summary is not None:
        for metric in config.generation.compare_metrics:
            if summary[metric] >= baseline_summary[metric]:
                return False

    if not config.generation.caps:
        return True

    result = analyze_layout(layout, corpus, config)
    usage_percentages = {
        **{name: value * 100.0 for name, value in result.finger_usage.items()},
        **{name: value * 100.0 for name, value in result.hand_usage.items()},
    }
    for metric, cap in config.generation.caps.items():
        value = summary.get(metric)
        if value is None:
            value = usage_percentages.get(metric)
        if value is None:
            raise ValueError(f"Unknown generation cap metric '{metric}'.")
        if value > cap:
            return False
    return True


def _format_generation_cap_failure(
    config,
    corpus,
    baseline_summary: dict[str, float] | None,
) -> str:
    parts: list[str] = ["Generation failed to satisfy configured caps."]
    if baseline_summary is not None and config.generation.compare_metrics:
        joined = ", ".join(
            f"{metric}<{baseline_summary[metric]:.2f}" for metric in config.generation.compare_metrics
        )
        parts.append(f"Must beat baseline on: {joined}.")
    if config.generation.caps:
        cap_text = ", ".join(
            f"{metric}<={cap:g}" for metric, cap in sorted(config.generation.caps.items())
        )
        parts.append(f"Caps: {cap_text}.")
    return " ".join(parts)


def _resolve_layout_path(value: str | None) -> Path:
    return _resolve_named_path(value or DEFAULT_LAYOUT, Path("examples/layouts"), [".toml"])


def _resolve_corpus_path(value: str | None) -> Path:
    return _resolve_named_path(value or DEFAULT_CORPUS, Path("examples/corpora"), [".txt"])


def _resolve_config_path(value: str | None) -> Path:
    return _resolve_named_path(value or DEFAULT_CONFIG, Path("examples/config"), [".toml", ".tml", ".json"])


def _resolve_named_path(value: str, default_dir: Path, default_suffixes: list[str]) -> Path:
    candidate = Path(value)
    if candidate.exists():
        return candidate

    if candidate.suffix:
        expanded = default_dir / candidate
        if expanded.exists():
            return expanded

    if candidate.anchor or len(candidate.parts) > 1:
        return candidate

    direct = default_dir / candidate
    if direct.exists():
        return direct

    for suffix in default_suffixes:
        suffixed = default_dir / f"{candidate.name}{suffix}"
        if suffixed.exists():
            return suffixed

    return default_dir / f"{candidate.name}{default_suffixes[0]}"


if __name__ == "__main__":
    raise SystemExit(main())
