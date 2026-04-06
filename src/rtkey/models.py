from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Key:
    id: str
    row: int
    col: int
    hand: str
    finger: str


@dataclass(frozen=True)
class Geometry:
    name: str
    rows: list[list[str]]
    keys: dict[str, Key]


@dataclass(frozen=True)
class Layout:
    name: str
    geometry: str
    position_to_char: dict[str, str]
    char_to_position: dict[str, str]


@dataclass(frozen=True)
class GeneratedLayout:
    layout: Layout
    score: float


@dataclass(frozen=True)
class GenerationResult:
    entries: list[GeneratedLayout]
    distinct_layouts_tested: int


@dataclass(frozen=True)
class CorpusStats:
    normalized_text: str
    total_chars: int
    unigrams: dict[str, int]
    bigrams: dict[str, int]
    skipgrams: dict[int, dict[str, int]]
    trigrams: dict[str, int]


@dataclass(frozen=True)
class GenerationConfig:
    baseline_layout: str = "colemak"
    compare_metrics: tuple[str, ...] = ("sfb", "sfs")
    max_attempts: int = 4
    step_multiplier: int = 2
    restart_multiplier: int = 2
    caps: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class AnalyzerConfig:
    max_skip_distance: int = 1
    report_top_n: int = 8
    score_offset: float = 0.0
    skip_multiplier: float = 0.0
    category_weights: dict[str, float] = field(default_factory=dict)
    exact_weights: dict[str, float] = field(default_factory=dict)
    generation: GenerationConfig = field(default_factory=GenerationConfig)


@dataclass
class BucketStat:
    category: str
    bucket: str
    count: float = 0.0
    frequency: float = 0.0
    weight: float = 0.0
    score: float = 0.0
    distinct_patterns: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AnalysisResult:
    total_score: float
    category_scores: dict[str, float]
    buckets: dict[str, BucketStat]
    raw_counts: dict[str, float]
    raw_frequencies: dict[str, float]
    finger_usage: dict[str, float]
    hand_usage: dict[str, float]
    corpus_coverage: float
    analyzed_counts: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_score": self.total_score,
            "category_scores": self.category_scores,
            "buckets": {name: stat.to_dict() for name, stat in self.buckets.items()},
            "raw_counts": self.raw_counts,
            "raw_frequencies": self.raw_frequencies,
            "finger_usage": self.finger_usage,
            "hand_usage": self.hand_usage,
            "corpus_coverage": self.corpus_coverage,
            "analyzed_counts": self.analyzed_counts,
        }
