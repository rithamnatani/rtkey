from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from statistics import median, pstdev
from time import perf_counter

from rtkey.analyzer import analyze_layout
from rtkey.models import AnalysisResult, AnalyzerConfig, CorpusStats, Layout


@dataclass(frozen=True)
class AnalyzeBenchmarkMetrics:
    layout_name: str
    corpus_chars: int
    unique_unigrams: int
    unique_bigrams: int
    unique_skipgrams: int
    unique_trigrams: int
    analyzed_unigrams: int
    analyzed_bigrams: int
    analyzed_skipgrams: int
    analyzed_trigrams: int
    warmup_iterations: int
    iterations: int
    total_seconds: float
    average_ms: float
    median_ms: float
    min_ms: float
    max_ms: float
    stdev_ms: float
    analyzed_ngrams_per_second: float
    total_score: float
    bucket_count: int
    corpus_coverage: float

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def benchmark_analyze(
    layout: Layout,
    corpus: CorpusStats,
    config: AnalyzerConfig,
    *,
    iterations: int = 20,
    warmup_iterations: int = 3,
) -> AnalyzeBenchmarkMetrics:
    if iterations <= 0:
        raise ValueError("Benchmark iterations must be positive.")
    if warmup_iterations < 0:
        raise ValueError("Benchmark warmup iterations cannot be negative.")

    for _ in range(warmup_iterations):
        analyze_layout(layout, corpus, config)

    durations: list[float] = []
    result: AnalysisResult | None = None
    for _ in range(iterations):
        start = perf_counter()
        result = analyze_layout(layout, corpus, config)
        durations.append(perf_counter() - start)

    assert result is not None

    total_seconds = sum(durations)
    average_seconds = total_seconds / iterations
    analyzed_ngram_count = (
        result.analyzed_counts["unigrams"]
        + result.analyzed_counts["bigrams"]
        + result.analyzed_counts["skipgrams"]
        + result.analyzed_counts["trigrams"]
    )

    return AnalyzeBenchmarkMetrics(
        layout_name=layout.name,
        corpus_chars=corpus.total_chars,
        unique_unigrams=len(corpus.unigrams),
        unique_bigrams=len(corpus.bigrams),
        unique_skipgrams=sum(len(skipgrams) for skipgrams in corpus.skipgrams.values()),
        unique_trigrams=len(corpus.trigrams),
        analyzed_unigrams=result.analyzed_counts["unigrams"],
        analyzed_bigrams=result.analyzed_counts["bigrams"],
        analyzed_skipgrams=result.analyzed_counts["skipgrams"],
        analyzed_trigrams=result.analyzed_counts["trigrams"],
        warmup_iterations=warmup_iterations,
        iterations=iterations,
        total_seconds=total_seconds,
        average_ms=average_seconds * 1000,
        median_ms=median(durations) * 1000,
        min_ms=min(durations) * 1000,
        max_ms=max(durations) * 1000,
        stdev_ms=pstdev(durations) * 1000 if iterations > 1 else 0.0,
        analyzed_ngrams_per_second=analyzed_ngram_count / average_seconds if average_seconds else 0.0,
        total_score=result.total_score,
        bucket_count=len(result.buckets),
        corpus_coverage=result.corpus_coverage,
    )


def render_benchmark_text(metrics: AnalyzeBenchmarkMetrics, *, corpus_label: str) -> str:
    return "\n".join(
        [
            f"{metrics.layout_name} | {corpus_label}",
            f"warmup: {metrics.warmup_iterations} | iterations: {metrics.iterations}",
            (
                "timing: "
                f"avg {metrics.average_ms:.3f} ms | "
                f"median {metrics.median_ms:.3f} ms | "
                f"min {metrics.min_ms:.3f} ms | "
                f"max {metrics.max_ms:.3f} ms | "
                f"stdev {metrics.stdev_ms:.3f} ms"
            ),
            (
                "throughput: "
                f"{metrics.analyzed_ngrams_per_second:,.0f} analyzed n-grams/s | "
                f"{metrics.total_seconds:.3f} s total"
            ),
            (
                "corpus: "
                f"{metrics.corpus_chars:,} chars | "
                f"{metrics.unique_unigrams} uni | "
                f"{metrics.unique_bigrams} bi | "
                f"{metrics.unique_skipgrams} skip | "
                f"{metrics.unique_trigrams} tri"
            ),
            (
                "analyzed counts: "
                f"{metrics.analyzed_unigrams:,} uni | "
                f"{metrics.analyzed_bigrams:,} bi | "
                f"{metrics.analyzed_skipgrams:,} skip | "
                f"{metrics.analyzed_trigrams:,} tri"
            ),
            (
                "result check: "
                f"score {metrics.total_score:.6f} | "
                f"buckets {metrics.bucket_count} | "
                f"coverage {metrics.corpus_coverage * 100:.3f}%"
            ),
        ]
    )


def render_benchmark_json(metrics: AnalyzeBenchmarkMetrics) -> str:
    return json.dumps(metrics.to_dict(), indent=2, sort_keys=True)
