from __future__ import annotations

import json
import statistics
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "combo_results.json"
TEXT_REPORT_PATH = ROOT / "movement_benchmark_report.md"
JSON_REPORT_PATH = ROOT / "movement_benchmark_report.json"

LAYOUT_RELEVANT_KEYS = {
    "KeyQ",
    "KeyW",
    "KeyE",
    "KeyR",
    "KeyT",
    "KeyA",
    "KeyS",
    "KeyD",
    "KeyF",
    "KeyG",
    "KeyZ",
    "KeyX",
    "KeyC",
    "KeyV",
    "KeyU",
    "KeyI",
    "KeyO",
    "KeyP",
    "KeyJ",
    "KeyK",
    "KeyL",
    "Semicolon",
    "KeyM",
    "Comma",
    "Period",
    "Quote",
    "Slash",
}


@dataclass(frozen=True)
class KeyInfo:
    label: str
    hand: str
    finger: str
    row: int
    col: int


KEY_MAP: dict[str, KeyInfo] = {
    "KeyQ": KeyInfo("Q", "L", "pinky", 0, 0),
    "KeyW": KeyInfo("W", "L", "ring", 0, 1),
    "KeyE": KeyInfo("E", "L", "middle", 0, 2),
    "KeyR": KeyInfo("R", "L", "index", 0, 3),
    "KeyT": KeyInfo("T", "L", "index", 0, 4),
    "CapsLock": KeyInfo("CapsLock", "L", "pinky", 1, -1),
    "KeyA": KeyInfo("A", "L", "pinky", 1, 0),
    "KeyS": KeyInfo("S", "L", "ring", 1, 1),
    "KeyD": KeyInfo("D", "L", "middle", 1, 2),
    "KeyF": KeyInfo("F", "L", "index", 1, 3),
    "KeyG": KeyInfo("G", "L", "index", 1, 4),
    "ShiftLeft": KeyInfo("LShift", "L", "pinky", 2, 0),
    "KeyZ": KeyInfo("Z", "L", "ring", 2, 1),
    "KeyX": KeyInfo("X", "L", "middle", 2, 2),
    "KeyC": KeyInfo("C", "L", "index", 2, 3),
    "KeyV": KeyInfo("V", "L", "index", 2, 4),
    "KeyU": KeyInfo("U", "R", "index", 0, 5),
    "KeyJ": KeyInfo("J", "R", "index", 1, 5),
    "KeyM": KeyInfo("M", "R", "index", 2, 5),
    "KeyI": KeyInfo("I", "R", "index", 0, 6),
    "KeyK": KeyInfo("K", "R", "index", 1, 6),
    "Comma": KeyInfo(",", "R", "index", 2, 6),
    "KeyO": KeyInfo("O", "R", "middle", 0, 7),
    "KeyL": KeyInfo("L", "R", "middle", 1, 7),
    "Period": KeyInfo(".", "R", "middle", 2, 7),
    "KeyP": KeyInfo("P", "R", "ring", 0, 8),
    "Semicolon": KeyInfo(";", "R", "ring", 1, 8),
    "Slash": KeyInfo("/", "R", "ring", 2, 8),
    "BracketLeft": KeyInfo("[", "R", "pinky", 0, 9),
    "Quote": KeyInfo("'", "R", "pinky", 1, 9),
    "Enter": KeyInfo("Enter", "R", "pinky", 1, 10),
    "ShiftRight": KeyInfo("RShift", "R", "pinky", 2, 9),
}

FINGER_ORDER = {
    ("L", "pinky"): 0,
    ("L", "ring"): 1,
    ("L", "middle"): 2,
    ("L", "index"): 3,
    ("R", "index"): 4,
    ("R", "middle"): 5,
    ("R", "ring"): 6,
    ("R", "pinky"): 7,
}
@dataclass
class PairMeasurement:
    combo_id: str
    first: KeyInfo
    second: KeyInfo
    samples: list[float]
    sample_count: int
    robust_mean_ms: float
    median_ms: float
    stddev_ms: float
    labels: set[str]
    pair_name: str


@dataclass
class CategorySummary:
    name: str
    pair_count: int
    total_samples: int
    mean_ms: float
    median_ms: float
    stddev_ms: float
    pair_mean_stddev_ms: float
    trimmed_pair_mean_ms: float
    confidence: str
    note: str
    top_pairs: list[str]

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "pair_count": self.pair_count,
            "total_samples": self.total_samples,
            "mean_ms": self.mean_ms,
            "median_ms": self.median_ms,
            "stddev_ms": self.stddev_ms,
            "pair_mean_stddev_ms": self.pair_mean_stddev_ms,
            "trimmed_pair_mean_ms": self.trimmed_pair_mean_ms,
            "confidence": self.confidence,
            "note": self.note,
            "top_pairs": self.top_pairs,
        }


@dataclass
class RedirectMeasurement:
    combo_id: str
    fingers: tuple[str, str, str]
    hand: str
    robust_mean_ms: float
    sample_count: int
    direction: str
    pingpong: bool


def _stats_payload(values: list[float]) -> dict[str, float | int] | None:
    if not values:
        return None
    return {
        "mean_ms": round(statistics.mean(values), 1),
        "median_ms": round(statistics.median(values), 1),
        "count": len(values),
    }


def load_measurements() -> tuple[list[PairMeasurement], int]:
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    pair_measurements: list[PairMeasurement] = []
    trigram_count = 0

    for combo_id, runs in raw.items():
        parts = combo_id.split("|")
        if len(parts) == 3:
            trigram_count += 1
            continue
        if len(parts) != 2 or parts[1] == "single":
            continue
        if parts[0] not in KEY_MAP or parts[1] not in KEY_MAP:
            continue

        samples: list[float] = []
        for run in runs:
            samples.extend(run.get("samples", []))
        if not samples:
            continue

        first = KEY_MAP[parts[0]]
        second = KEY_MAP[parts[1]]
        pair_measurements.append(
            PairMeasurement(
                combo_id=combo_id,
                first=first,
                second=second,
                samples=samples,
                sample_count=len(samples),
                robust_mean_ms=robust_mean(samples),
                median_ms=statistics.median(samples),
                stddev_ms=statistics.pstdev(samples) if len(samples) > 1 else 0.0,
                labels=classify_pair(first, second),
                pair_name=f"{first.label}->{second.label}",
            )
        )

    return pair_measurements, trigram_count


def load_redirect_measurements() -> list[RedirectMeasurement]:
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    measurements: list[RedirectMeasurement] = []

    for combo_id, runs in raw.items():
        parts = combo_id.split("|")
        if len(parts) != 3 or any(part not in KEY_MAP for part in parts):
            continue

        samples: list[float] = []
        for run in runs:
            samples.extend(run.get("samples", []))
        if not samples:
            continue

        keys = [KEY_MAP[part] for part in parts]
        if len({key.hand for key in keys}) != 1:
            continue

        orders = [FINGER_ORDER[(key.hand, key.finger)] for key in keys]
        delta_one = orders[1] - orders[0]
        delta_two = orders[2] - orders[1]
        if delta_one == 0 or delta_two == 0 or (delta_one > 0) == (delta_two > 0):
            continue

        direction = "inner_to_outer" if delta_one > 0 else "outer_to_inner"
        measurements.append(
            RedirectMeasurement(
                combo_id=combo_id,
                fingers=(keys[0].finger, keys[1].finger, keys[2].finger),
                hand=keys[0].hand,
                robust_mean_ms=robust_mean(samples),
                sample_count=len(samples),
                direction=direction,
                pingpong=keys[0].finger == keys[2].finger,
            )
        )

    return measurements


def filter_pair_measurements(
    measurements: list[PairMeasurement],
    *,
    allowed_keys: set[str] | None = None,
) -> list[PairMeasurement]:
    if allowed_keys is None:
        return measurements
    return [
        measurement
        for measurement in measurements
        if all(part in allowed_keys for part in measurement.combo_id.split("|"))
    ]


def filter_redirect_measurements(
    measurements: list[RedirectMeasurement],
    *,
    allowed_keys: set[str] | None = None,
) -> list[RedirectMeasurement]:
    if allowed_keys is None:
        return measurements
    return [
        measurement
        for measurement in measurements
        if all(part in allowed_keys for part in measurement.combo_id.split("|"))
    ]


def robust_mean(values: list[float]) -> float:
    if not values:
        return 0.0
    if len(values) < 5:
        return statistics.mean(values)
    trim = max(1, len(values) // 10)
    trimmed = sorted(values)[trim:-trim]
    if not trimmed:
        trimmed = values
    return statistics.mean(trimmed)


def classify_pair(first: KeyInfo, second: KeyInfo) -> set[str]:
    labels: set[str] = set()

    same_hand = first.hand == second.hand
    same_finger = same_hand and first.finger == second.finger
    row_gap = abs(first.row - second.row)
    col_gap = abs(first.col - second.col)
    finger_gap = abs(FINGER_ORDER[(first.hand, first.finger)] - FINGER_ORDER[(second.hand, second.finger)])
    direction = movement_direction(first, second)
    side = "outer" if first.finger in {"pinky", "ring"} else "inner"

    if not same_hand:
        labels.add("ordinary_alternation")
        return labels

    if same_finger:
        labels.add("same_finger_repeat")
        labels.add(f"same_finger_repeat:{side}")
        labels.add(f"same_finger_repeat:{side}:{'2u' if row_gap >= 2 or col_gap >= 2 else 'plain'}")
        labels.add(f"same_finger_repeat:{side}:{direction}")
        return labels

    if is_inroll(first, second):
        labels.add("ordinary_roll")
        labels.add("ordinary_roll:inroll")
    else:
        labels.add("ordinary_roll")
        labels.add("ordinary_roll:outroll")

    if finger_gap == 1 and row_gap == 0:
        labels.add("same_row_adjacent_finger")

    if finger_gap == 1 and row_gap > 0:
        scissor_type = "full" if row_gap >= 2 else "half"
        labels.add("scissor")
        labels.add(f"scissor:{scissor_type}")
        labels.add(f"scissor:{direction}")
        if first.finger in {"pinky", "ring"} or second.finger in {"pinky", "ring"}:
            labels.add(f"scissor:outer:{scissor_type}")
        else:
            labels.add(f"scissor:inner:{scissor_type}")

    if max(first.col, second.col) in {4, 5} and same_hand:
        labels.add("lateral_stretch")

    return labels


def movement_direction(first: KeyInfo, second: KeyInfo) -> str:
    if second.row < first.row:
        return "reach"
    if second.row > first.row:
        return "curl"
    return "flat"


def is_inroll(first: KeyInfo, second: KeyInfo) -> bool:
    first_order = FINGER_ORDER[(first.hand, first.finger)]
    second_order = FINGER_ORDER[(second.hand, second.finger)]
    if first.hand == "L":
        return second_order > first_order
    return second_order < first_order


def summarize_categories(measurements: list[PairMeasurement]) -> list[CategorySummary]:
    categories: dict[str, list[PairMeasurement]] = defaultdict(list)
    for measurement in measurements:
        for label in measurement.labels:
            categories[label].append(measurement)

    summaries: list[CategorySummary] = []
    for name, items in sorted(categories.items()):
        all_samples = [sample for item in items for sample in item.samples]
        pair_means = [item.robust_mean_ms for item in items]
        top_pairs = [
            f"{item.pair_name} ({item.robust_mean_ms:.1f}ms)"
            for item in sorted(items, key=lambda value: value.robust_mean_ms, reverse=True)[:3]
        ]
        summaries.append(
            CategorySummary(
                name=name,
                pair_count=len({item.combo_id for item in items}),
                total_samples=sum(item.sample_count for item in items),
                mean_ms=statistics.mean(all_samples),
                median_ms=statistics.median(all_samples),
                stddev_ms=statistics.pstdev(all_samples) if len(all_samples) > 1 else 0.0,
                pair_mean_stddev_ms=statistics.pstdev(pair_means) if len(pair_means) > 1 else 0.0,
                trimmed_pair_mean_ms=robust_mean(pair_means),
                confidence=confidence_label(len({item.combo_id for item in items}), len(all_samples)),
                note=interpret_category(name, items),
                top_pairs=top_pairs,
            )
        )
    return summaries


def confidence_label(pair_count: int, total_samples: int) -> str:
    if pair_count >= 8 and total_samples >= 120:
        return "high"
    if pair_count >= 4 and total_samples >= 60:
        return "medium"
    return "low"


def interpret_category(name: str, items: list[PairMeasurement]) -> str:
    if name.startswith("same_finger_repeat:outer:2u"):
        return "Outer-finger repeat with extra travel; expected to be a major hazard."
    if name.startswith("same_finger_repeat:inner:2u"):
        return "Inner-finger repeat with extra travel; useful for measuring travel penalty."
    if name == "same_finger_repeat:outer:plain":
        return "Baseline outer-finger same-finger repeat."
    if name == "same_finger_repeat:inner:plain":
        return "Baseline inner-finger same-finger repeat."
    if name.startswith("scissor:outer:full"):
        return "Outer adjacent full scissor; prime candidate for worst-family checks."
    if name.startswith("scissor:outer:half"):
        return "Outer adjacent half scissor; compare against full and reach-heavy scissors."
    if name == "ordinary_roll":
        return "General same-hand different-finger rolls."
    if name == "ordinary_alternation":
        return "Opposite-hand transitions; expected to be relatively cheap."
    spread = statistics.mean(item.robust_mean_ms for item in items)
    return f"Movement family summary around {spread:.1f}ms."


def comparison_payload(summaries: list[CategorySummary]) -> dict[str, object]:
    by_name = {summary.name: summary for summary in summaries}

    def mean_for(name: str) -> float | None:
        summary = by_name.get(name)
        return summary.trimmed_pair_mean_ms if summary else None

    outer_plain = mean_for("same_finger_repeat:outer:plain")
    inner_plain = mean_for("same_finger_repeat:inner:plain")
    outer_2u = mean_for("same_finger_repeat:outer:2u")
    inner_2u = mean_for("same_finger_repeat:inner:2u")
    outer_half = mean_for("scissor:outer:half")
    outer_full = mean_for("scissor:outer:full")
    reach_scissor = mean_for("scissor:reach")
    curl_scissor = mean_for("scissor:curl")
    roll = mean_for("ordinary_roll")
    alt = mean_for("ordinary_alternation")

    return {
        "outer_vs_inner_same_finger_plain_ms": difference(outer_plain, inner_plain),
        "outer_vs_inner_same_finger_2u_ms": difference(outer_2u, inner_2u),
        "outer_same_finger_travel_penalty_ms": difference(outer_2u, outer_plain),
        "inner_same_finger_travel_penalty_ms": difference(inner_2u, inner_plain),
        "outer_full_vs_half_scissor_ms": difference(outer_full, outer_half),
        "curl_vs_reach_scissor_ms": difference(curl_scissor, reach_scissor),
        "ordinary_roll_vs_alternation_ms": difference(roll, alt),
    }


def weight_guidance_payload(summaries: list[CategorySummary]) -> dict[str, object]:
    by_name = {summary.name: summary for summary in summaries}

    def summary_payload(name: str) -> dict[str, object] | None:
        summary = by_name.get(name)
        if summary is None:
            return None
        baseline = by_name.get("ordinary_alternation")
        delta_vs_alt = (
            round(summary.trimmed_pair_mean_ms - baseline.trimmed_pair_mean_ms, 1)
            if baseline is not None
            else None
        )
        stance = classify_weight_stance(summary.name, delta_vs_alt)
        return {
            "trimmed_pair_mean_ms": round(summary.trimmed_pair_mean_ms, 1),
            "delta_vs_alternation_ms": delta_vs_alt,
            "confidence": summary.confidence,
            "stance": stance["stance"],
            "reason": stance["reason"],
        }

    groups = {
        "ordinary_alternation": "ordinary_alternation",
        "inroll": "ordinary_roll:inroll",
        "outroll": "ordinary_roll:outroll",
        "same_row_adjacent_finger": "same_row_adjacent_finger",
        "lateral_stretch": "lateral_stretch",
        "scissor_half": "scissor:half",
        "scissor_full": "scissor:full",
        "same_finger_inner_plain": "same_finger_repeat:inner:plain",
        "same_finger_outer_plain": "same_finger_repeat:outer:plain",
        "same_finger_inner_2u": "same_finger_repeat:inner:2u",
        "same_finger_outer_2u": "same_finger_repeat:outer:2u",
    }
    return {key: summary_payload(name) for key, name in groups.items()}


def classify_weight_stance(name: str, delta_vs_alt: float | None) -> dict[str, str]:
    if delta_vs_alt is None:
        return {"stance": "unknown", "reason": "Missing alternation baseline."}

    if "same_finger_repeat" in name:
        if delta_vs_alt >= 180:
            return {"stance": "strong_penalty", "reason": "Clearly much slower than alternation."}
        if delta_vs_alt >= 120:
            return {"stance": "penalty", "reason": "Substantially slower than alternation."}
        return {"stance": "light_penalty", "reason": "Worse than alternation, but not by an extreme margin."}

    if name == "ordinary_roll:inroll":
        if delta_vs_alt <= -20:
            return {"stance": "light_reward_only", "reason": "Faster than alternation, but rewards should stay small."}
        return {"stance": "neutral_to_light_reward", "reason": "Not slow enough to justify a penalty."}

    if name == "ordinary_roll:outroll":
        if delta_vs_alt >= 40:
            return {"stance": "light_penalty", "reason": "Noticeably slower than alternation."}
        if delta_vs_alt >= 15:
            return {"stance": "near_neutral", "reason": "Only modestly slower than alternation."}
        return {"stance": "neutral", "reason": "No strong evidence for reward or penalty."}

    if name == "same_row_adjacent_finger":
        if delta_vs_alt >= 25:
            return {"stance": "near_neutral", "reason": "Mixed family; do not reward broadly."}
        return {"stance": "light_reward_only", "reason": "Slightly favorable at best; keep rewards tiny."}

    if name == "lateral_stretch":
        if delta_vs_alt >= 30:
            return {"stance": "light_penalty", "reason": "Some measured cost, but not a disaster family."}
        if delta_vs_alt >= 0:
            return {"stance": "near_neutral", "reason": "Only mildly slower than alternation."}
        return {"stance": "neutral", "reason": "Benchmark does not support a broad harsh penalty."}

    if "scissor:full" in name:
        if delta_vs_alt >= 120:
            return {"stance": "strong_penalty", "reason": "Full scissors are severe outliers."}
        return {"stance": "penalty", "reason": "Full scissors are clearly costly."}

    if "scissor:half" in name:
        if delta_vs_alt >= 50:
            return {"stance": "penalty", "reason": "Half scissors are consistently costly."}
        return {"stance": "light_penalty", "reason": "Half scissors are bad, but not in same tier as full scissors."}

    if delta_vs_alt >= 100:
        return {"stance": "penalty", "reason": "Clearly slower than alternation."}
    if delta_vs_alt >= 35:
        return {"stance": "light_penalty", "reason": "Some real cost, but avoid over-weighting it."}
    if delta_vs_alt <= -20:
        return {"stance": "light_reward_only", "reason": "Better than alternation, but rewards should stay small."}
    return {"stance": "neutral", "reason": "No strong evidence for a large weight."}


def redirect_summary_payload(measurements: list[RedirectMeasurement]) -> dict[str, object]:
    involvement: dict[str, list[float]] = defaultdict(list)
    pivot: dict[str, list[float]] = defaultdict(list)
    pre: dict[str, list[float]] = defaultdict(list)
    post: dict[str, list[float]] = defaultdict(list)
    direction: dict[str, list[float]] = defaultdict(list)
    pingpong: dict[str, list[float]] = defaultdict(list)
    involvement_conditioned: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    pivot_conditioned: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))

    for measurement in measurements:
        pre_finger, pivot_finger, post_finger = measurement.fingers
        pinky_group = "with_pinky" if "pinky" in measurement.fingers else "without_pinky"
        involvement[pre_finger].append(measurement.robust_mean_ms)
        involvement[pivot_finger].append(measurement.robust_mean_ms)
        involvement[post_finger].append(measurement.robust_mean_ms)
        involvement_conditioned[pre_finger][pinky_group].append(measurement.robust_mean_ms)
        involvement_conditioned[pivot_finger][pinky_group].append(measurement.robust_mean_ms)
        involvement_conditioned[post_finger][pinky_group].append(measurement.robust_mean_ms)
        pivot[pivot_finger].append(measurement.robust_mean_ms)
        pivot_conditioned[pivot_finger][pinky_group].append(measurement.robust_mean_ms)
        pre[pre_finger].append(measurement.robust_mean_ms)
        post[post_finger].append(measurement.robust_mean_ms)
        direction[measurement.direction].append(measurement.robust_mean_ms)
        pingpong["pingpong" if measurement.pingpong else "non_pingpong"].append(measurement.robust_mean_ms)

    return {
        "count": len(measurements),
        "involvement": {finger: _stats_payload(values) for finger, values in involvement.items()},
        "involvement_conditioned": {
            finger: {name: _stats_payload(values) for name, values in sorted(groups.items())}
            for finger, groups in sorted(involvement_conditioned.items())
        },
        "pivot": {finger: _stats_payload(values) for finger, values in pivot.items()},
        "pivot_conditioned": {
            finger: {name: _stats_payload(values) for name, values in sorted(groups.items())}
            for finger, groups in sorted(pivot_conditioned.items())
        },
        "pre": {finger: _stats_payload(values) for finger, values in pre.items()},
        "post": {finger: _stats_payload(values) for finger, values in post.items()},
        "direction": {name: _stats_payload(values) for name, values in direction.items()},
        "pingpong": {name: _stats_payload(values) for name, values in pingpong.items()},
    }


def report_slice_payload(
    *,
    measurements: list[PairMeasurement],
    redirect_measurements: list[RedirectMeasurement],
) -> dict[str, object]:
    summaries = summarize_categories(measurements)
    return {
        "bigram_entries": len(measurements),
        "comparisons": comparison_payload(summaries),
        "compact_taxonomy": [summary.to_dict() for summary in compact_taxonomy(summaries)],
        "weight_guidance": weight_guidance_payload(summaries),
        "redirect_summary": redirect_summary_payload(redirect_measurements),
        "categories": [summary.to_dict() for summary in summaries],
    }


def difference(lhs: float | None, rhs: float | None) -> float | None:
    if lhs is None or rhs is None:
        return None
    return lhs - rhs


def compact_taxonomy(summaries: list[CategorySummary]) -> list[CategorySummary]:
    preferred = [
        "same_finger_repeat:outer:2u",
        "same_finger_repeat:inner:2u",
        "scissor:outer:full",
        "scissor:outer:half",
        "same_finger_repeat:outer:plain",
        "same_finger_repeat:inner:plain",
        "scissor:reach",
        "scissor:curl",
        "ordinary_roll",
        "ordinary_alternation",
    ]
    by_name = {summary.name: summary for summary in summaries}
    return [by_name[name] for name in preferred if name in by_name]


def render_markdown(
    *,
    total_entries: int,
    trigram_entries: int,
    all_pairs_payload: dict[str, object],
    layout_relevant_payload: dict[str, object],
) -> str:
    layout_summaries = [
        CategorySummary(**summary) for summary in layout_relevant_payload["categories"]
    ]
    all_summaries = [CategorySummary(**summary) for summary in all_pairs_payload["categories"]]
    comparisons = layout_relevant_payload["comparisons"]
    weight_guidance = layout_relevant_payload["weight_guidance"]
    redirect_summary = layout_relevant_payload["redirect_summary"]
    all_entries = all_pairs_payload["bigram_entries"]
    layout_entries = layout_relevant_payload["bigram_entries"]
    lines = [
        "# Movement Benchmark Report",
        "",
        "This report summarizes physical timing data from `data/combo_results.json`.",
        "",
        "## Dataset",
        "",
        f"- Bigram entries analyzed: {total_entries}",
        f"- Trigram entries skipped in this report: {trigram_entries}",
        f"- Layout-relevant bigram entries: {layout_entries}",
        f"- Extra benchmark-only bigram entries: {all_entries - layout_entries}",
        "",
        "The weight guidance below uses the layout-relevant slice so modifiers do not inflate runtime penalties.",
        "",
        "## Compact Taxonomy",
        "",
    ]
    for summary in layout_summaries:
        lines.append(
            f"- `{summary.name}`: {summary.trimmed_pair_mean_ms:.1f}ms, "
            f"{summary.pair_count} pairs, {summary.total_samples} samples, "
            f"confidence={summary.confidence}. {summary.note}"
        )

    lines.extend(
        [
            "",
            "## All-Measured vs Layout-Relevant",
            "",
        ]
    )
    for name in (
        "ordinary_alternation",
        "ordinary_roll:inroll",
        "ordinary_roll:outroll",
        "lateral_stretch",
        "scissor:half",
        "scissor:full",
        "same_finger_repeat:inner:plain",
        "same_finger_repeat:outer:plain",
    ):
        all_summary = next((summary for summary in all_summaries if summary.name == name), None)
        layout_summary = next((summary for summary in layout_summaries if summary.name == name), None)
        if all_summary is None or layout_summary is None:
            continue
        lines.append(
            f"- `{name}`: all={all_summary.trimmed_pair_mean_ms:.1f}ms | "
            f"layout-relevant={layout_summary.trimmed_pair_mean_ms:.1f}ms"
        )

    lines.extend(
        [
            "",
            "## Key Comparisons",
            "",
            *[
                f"- `{name}`: {value:.1f}ms" if isinstance(value, (int, float)) and value is not None else f"- `{name}`: n/a"
                for name, value in comparisons.items()
            ],
            "",
            "## Weight Guidance",
            "",
            "These are score-shaping hints, not direct ms-to-weight conversions.",
        ]
    )

    for name, payload in weight_guidance.items():
        if payload is None:
            lines.append(f"- `{name}`: n/a")
            continue
        lines.append(
            f"- `{name}`: {payload['trimmed_pair_mean_ms']:.1f}ms, "
            f"delta_vs_alt={payload['delta_vs_alternation_ms']:.1f}ms, "
            f"stance={payload['stance']}, confidence={payload['confidence']}. "
            f"{payload['reason']}"
        )

    lines.extend(
        [
            "",
            "## Category Summaries",
            "",
            "| Category | Trimmed Pair Mean | Pair Mean Spread | Pairs | Samples | Confidence |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for summary in sorted(layout_summaries, key=lambda item: item.trimmed_pair_mean_ms, reverse=True):
        lines.append(
            f"| `{summary.name}` | {summary.trimmed_pair_mean_ms:.1f} | "
            f"{summary.pair_mean_stddev_ms:.1f} | {summary.pair_count} | "
            f"{summary.total_samples} | {summary.confidence} |"
        )

    lines.extend(
        [
            "",
            "## Redirect Analysis",
            "",
            f"- Redirect trigrams analyzed: {redirect_summary['count']}",
            "",
            "### Redirect Involvement",
            "",
        ]
    )
    for finger, stats in sorted(redirect_summary["involvement"].items()):
        if stats:
            lines.append(f"- `{finger}`: mean={stats['mean_ms']}ms, median={stats['median_ms']}ms, n={stats['count']}")

    lines.extend(["", "### Redirect Involvement Conditioned On Pinky Presence", ""])
    for finger, groups in sorted(redirect_summary["involvement_conditioned"].items()):
        parts: list[str] = []
        for name, stats in groups.items():
            if stats:
                parts.append(f"{name}: mean={stats['mean_ms']}ms, median={stats['median_ms']}ms, n={stats['count']}")
        if parts:
            lines.append(f"- `{finger}`: {' | '.join(parts)}")

    lines.extend(["", "### Redirect Roles", ""])
    for section in ("pivot", "pre", "post"):
        lines.append(f"- `{section}`:")
        for finger, stats in sorted(redirect_summary[section].items()):
            if stats:
                lines.append(
                    f"  {finger}: mean={stats['mean_ms']}ms, median={stats['median_ms']}ms, n={stats['count']}"
                )

    lines.extend(["", "### Redirect Pivot Conditioned On Pinky Presence", ""])
    for finger, groups in sorted(redirect_summary["pivot_conditioned"].items()):
        parts: list[str] = []
        for name, stats in groups.items():
            if stats:
                parts.append(f"{name}: mean={stats['mean_ms']}ms, median={stats['median_ms']}ms, n={stats['count']}")
        if parts:
            lines.append(f"- `{finger}`: {' | '.join(parts)}")

    lines.extend(["", "### Redirect Direction And Pingpong", ""])
    for section in ("direction", "pingpong"):
        for name, stats in sorted(redirect_summary[section].items()):
            if stats:
                lines.append(f"- `{section}:{name}`: mean={stats['mean_ms']}ms, median={stats['median_ms']}ms, n={stats['count']}")

    lines.extend(["", "## Slowest Representative Pairs", ""])
    for summary in sorted(layout_summaries, key=lambda item: item.trimmed_pair_mean_ms, reverse=True)[:12]:
        lines.append(f"- `{summary.name}`: {', '.join(summary.top_pairs)}")

    return "\n".join(lines) + "\n"


def main() -> int:
    if not DATA_PATH.exists():
        raise SystemExit(f"Missing data file: {DATA_PATH}")

    measurements, trigram_count = load_measurements()
    redirect_measurements = load_redirect_measurements()
    layout_relevant_measurements = filter_pair_measurements(
        measurements,
        allowed_keys=LAYOUT_RELEVANT_KEYS,
    )
    layout_relevant_redirects = filter_redirect_measurements(
        redirect_measurements,
        allowed_keys=LAYOUT_RELEVANT_KEYS,
    )
    all_pairs_payload = report_slice_payload(
        measurements=measurements,
        redirect_measurements=redirect_measurements,
    )
    layout_relevant_payload = report_slice_payload(
        measurements=layout_relevant_measurements,
        redirect_measurements=layout_relevant_redirects,
    )

    report = {
        "bigram_entries": len(measurements),
        "trigram_entries_skipped": trigram_count,
        "layout_relevant_keys": sorted(LAYOUT_RELEVANT_KEYS),
        "all_pairs": all_pairs_payload,
        "layout_relevant": layout_relevant_payload,
    }

    JSON_REPORT_PATH.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    TEXT_REPORT_PATH.write_text(
        render_markdown(
            total_entries=len(measurements),
            trigram_entries=trigram_count,
            all_pairs_payload=all_pairs_payload,
            layout_relevant_payload=layout_relevant_payload,
        ),
        encoding="utf-8",
    )
    print(f"Wrote {TEXT_REPORT_PATH}")
    print(f"Wrote {JSON_REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
