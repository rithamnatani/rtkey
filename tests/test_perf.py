from __future__ import annotations

from pathlib import Path
import json
import unittest

from rtkey.config import load_config
from rtkey.analyzer import analyze_layout
from rtkey.corpus import build_corpus_stats
from rtkey.layouts import load_layout
from rtkey.perf import benchmark_analyze, render_benchmark_json, render_benchmark_text


FIXTURES = Path(__file__).parent / "fixtures"
DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "examples" / "config" / "default.toml"


class PerfTests(unittest.TestCase):
    def test_benchmark_collects_stable_metrics(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("qwerty qwerty asdf", max_skip_distance=config.max_skip_distance)

        metrics = benchmark_analyze(layout, corpus, config, iterations=2, warmup_iterations=1)
        result = analyze_layout(layout, corpus, config)

        self.assertEqual(metrics.layout_name, layout.name)
        self.assertEqual(metrics.iterations, 2)
        self.assertEqual(metrics.warmup_iterations, 1)
        self.assertGreater(metrics.total_seconds, 0.0)
        self.assertGreater(metrics.average_ms, 0.0)
        self.assertGreaterEqual(metrics.max_ms, metrics.min_ms)
        self.assertGreater(metrics.analyzed_ngrams_per_second, 0.0)
        self.assertEqual(metrics.bucket_count, len(result.buckets))
        self.assertEqual(metrics.total_score, result.total_score)

    def test_benchmark_renderers_include_key_fields(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("qwerty qwerty asdf", max_skip_distance=config.max_skip_distance)

        metrics = benchmark_analyze(layout, corpus, config, iterations=1, warmup_iterations=0)
        text = render_benchmark_text(metrics, corpus_label="fixture")
        payload = json.loads(render_benchmark_json(metrics))

        self.assertIn("FixtureLayout | fixture", text)
        self.assertIn("timing:", text)
        self.assertIn("throughput:", text)
        self.assertEqual(payload["layout_name"], layout.name)
        self.assertEqual(payload["iterations"], 1)


if __name__ == "__main__":
    unittest.main()
