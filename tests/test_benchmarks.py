from pathlib import Path
import unittest

from rtkey.benchmarks import compute_compact_benchmark_ranges, compute_top_benchmark_entries
from rtkey.config import load_config
from rtkey.corpus import load_corpus


REPO_ROOT = Path(__file__).resolve().parents[1]


class BenchmarkTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
