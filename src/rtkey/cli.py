from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rtkey.analyzer import analyze_layout
from rtkey.benchmarks import compute_compact_benchmark_ranges, compute_top_benchmark_entries
from rtkey.config import load_config
from rtkey.corpus import load_corpus
from rtkey.inspectors import (
    collect_lsb_sections,
    collect_redirect_sections,
    collect_scissor_sections,
    collect_skip_scissor_sections,
    collect_sfb_sections,
    collect_sfs_sections,
)
from rtkey.layouts import load_layout
from rtkey.reporting import (
    render_analysis_json,
    render_analysis_text,
    render_corpus,
    render_layout,
    render_pattern_sections,
    render_top_layouts,
)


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
            entries = compute_top_benchmark_entries(corpus, config, limit=args.limit)
            print(
                render_top_layouts(
                    [(entry.layout_name, entry.score) for entry in entries],
                    corpus_label=corpus_path.stem,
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
DEFAULT_CORPUS = "e4000.txt"
DEFAULT_CONFIG = "default.toml"


def _resolve_layout_path(value: str | None) -> Path:
    return _resolve_named_path(value or DEFAULT_LAYOUT, Path("examples/layouts"))


def _resolve_corpus_path(value: str | None) -> Path:
    return _resolve_named_path(value or DEFAULT_CORPUS, Path("examples/corpora"))


def _resolve_config_path(value: str | None) -> Path:
    return _resolve_named_path(value or DEFAULT_CONFIG, Path("examples/config"))


def _resolve_named_path(value: str, default_dir: Path) -> Path:
    candidate = Path(value)
    if candidate.exists():
        return candidate
    if candidate.anchor or len(candidate.parts) > 1:
        return candidate
    return default_dir / candidate


if __name__ == "__main__":
    raise SystemExit(main())
