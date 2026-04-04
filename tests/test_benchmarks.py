from pathlib import Path
import unittest

from rtkey.benchmarks import (
    BenchmarkFilter,
    compute_benchmark_entries,
    compute_compact_benchmark_ranges,
    compute_top_benchmark_entries,
    normalize_metric_name,
    parse_benchmark_filter,
    select_benchmark_entries,
    select_home_row_entries,
)
from rtkey.config import load_config
from rtkey.corpus import load_corpus


REPO_ROOT = Path(__file__).resolve().parents[1]


class BenchmarkTests(unittest.TestCase):
    def test_inqwerted_config_ranks_inqwerted_first(self) -> None:
        config = load_config(REPO_ROOT / "examples" / "config" / "inqwerted.toml")
        corpus = load_corpus(
            REPO_ROOT / "examples" / "corpora" / "mixed.txt",
            max_skip_distance=config.max_skip_distance,
        )

        entries = compute_benchmark_entries(corpus, config)

        self.assertGreater(len(entries), 0)
        self.assertEqual(entries[0].layout_name, "inqwerted.toml")

    def test_top_benchmark_entries_are_sorted_and_drive_ranges(self) -> None:
        config = load_config(REPO_ROOT / "examples" / "config" / "default.toml")
        corpus = load_corpus(
            REPO_ROOT / "examples" / "corpora" / "e4000.txt",
            max_skip_distance=config.max_skip_distance,
        )

        entries = compute_top_benchmark_entries(corpus, config, limit=15)
        self.assertEqual(len(entries), 15)
        self.assertGreaterEqual(entries[0].score, entries[-1].score)

        ranges = compute_compact_benchmark_ranges(corpus, config, limit=15)
        self.assertEqual(
            ranges["score"],
            (min(entry.score for entry in entries), max(entry.score for entry in entries)),
        )
        self.assertEqual(
            ranges["sfb"],
            (min(entry.summary["sfb"] for entry in entries), max(entry.summary["sfb"] for entry in entries)),
        )
        self.assertEqual(
            ranges["lsb"],
            (min(entry.summary["lsb"] for entry in entries), max(entry.summary["lsb"] for entry in entries)),
        )
        self.assertEqual(
            ranges["sks"],
            (min(entry.summary["sks"] for entry in entries), max(entry.summary["sks"] for entry in entries)),
        )
        self.assertEqual(
            ranges["scs"],
            (min(entry.summary["scs"] for entry in entries), max(entry.summary["scs"] for entry in entries)),
        )

    def test_benchmark_results_are_cached_for_same_corpus_and_config(self) -> None:
        config = load_config(REPO_ROOT / "examples" / "config" / "default.toml")
        corpus = load_corpus(
            REPO_ROOT / "examples" / "corpora" / "e4000.txt",
            max_skip_distance=config.max_skip_distance,
        )

        entries = compute_top_benchmark_entries(corpus, config, limit=10)
        entries_again = compute_top_benchmark_entries(corpus, config, limit=10)
        ranges = compute_compact_benchmark_ranges(corpus, config, limit=10)
        ranges_again = compute_compact_benchmark_ranges(corpus, config, limit=10)

        self.assertIs(entries, entries_again)
        self.assertIs(ranges, ranges_again)

    def test_sorting_by_lower_is_better_metric_uses_ascending_order(self) -> None:
        config = load_config(REPO_ROOT / "examples" / "config" / "default.toml")
        corpus = load_corpus(
            REPO_ROOT / "examples" / "corpora" / "e4000.txt",
            max_skip_distance=config.max_skip_distance,
        )

        entries = compute_benchmark_entries(corpus, config)
        ranked = select_benchmark_entries(entries, sort_metric="sfbs", limit=8)

        self.assertEqual(normalize_metric_name("sfbs"), "sfb")
        self.assertEqual(
            [entry.summary["sfb"] for entry in ranked],
            sorted(entry.summary["sfb"] for entry in ranked),
        )

    def test_metric_filters_apply_before_limit(self) -> None:
        config = load_config(REPO_ROOT / "examples" / "config" / "default.toml")
        corpus = load_corpus(
            REPO_ROOT / "examples" / "corpora" / "e4000.txt",
            max_skip_distance=config.max_skip_distance,
        )

        entries = compute_benchmark_entries(corpus, config)
        filter_spec = BenchmarkFilter(metric="sfb", operator="<", value=3.0)
        ranked = select_benchmark_entries(entries, sort_metric="sfb", filters=[filter_spec], limit=12)

        self.assertGreater(len(ranked), 0)
        self.assertTrue(all(entry.summary["sfb"] < 3.0 for entry in ranked))
        self.assertEqual(
            [entry.summary["sfb"] for entry in ranked],
            sorted(entry.summary["sfb"] for entry in ranked),
        )

    def test_filter_parser_accepts_expression_and_triplet_forms(self) -> None:
        self.assertEqual(
            parse_benchmark_filter(["sfbs < 3"]),
            BenchmarkFilter(metric="sfb", operator="<", value=3.0),
        )
        self.assertEqual(
            parse_benchmark_filter(["sfb", "<=", "2.5"]),
            BenchmarkFilter(metric="sfb", operator="<=", value=2.5),
        )
        self.assertEqual(
            parse_benchmark_filter(["scs_bad", "le", "2"]),
            BenchmarkFilter(metric="scs_bad", operator="<=", value=2.0),
        )

    def test_duplicate_layout_files_are_deduped_by_mapping(self) -> None:
        config = load_config(REPO_ROOT / "examples" / "config" / "default.toml")
        corpus = load_corpus(
            REPO_ROOT / "examples" / "corpora" / "e4000.txt",
            max_skip_distance=config.max_skip_distance,
        )
        layout_dir = REPO_ROOT / "tests" / "fixtures" / "_tmp_benchmark_dupes"
        layout_dir.mkdir(exist_ok=True)
        try:
            source = (REPO_ROOT / "examples" / "layouts" / "gallium.toml").read_text(encoding="utf-8")
            (layout_dir / "alpha.toml").write_text(source, encoding="utf-8")
            (layout_dir / "beta_v2.toml").write_text(source, encoding="utf-8")

            entries = compute_benchmark_entries(corpus, config, layout_dir=layout_dir)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].layout_name, "alpha.toml")
        finally:
            for path in layout_dir.glob("*.toml"):
                path.unlink()
            layout_dir.rmdir()

    def test_home_row_selection_keeps_top_layout_per_home_row(self) -> None:
        config = load_config(REPO_ROOT / "examples" / "config" / "default.toml")
        corpus = load_corpus(
            REPO_ROOT / "examples" / "corpora" / "e4000.txt",
            max_skip_distance=config.max_skip_distance,
        )

        entries = compute_benchmark_entries(corpus, config)
        ranked = select_home_row_entries(entries, sort_metric="score", limit=20)

        self.assertEqual(
            len(ranked),
            len({entry.home_row for entry in ranked}),
        )


if __name__ == "__main__":
    unittest.main()
