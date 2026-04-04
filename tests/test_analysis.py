from pathlib import Path
import unittest

from rtkey.analyzer import analyze_layout
from rtkey.config import load_config
from rtkey.corpus import build_corpus_stats, load_corpus
from rtkey.layouts import load_layout
from rtkey.patterns import _is_concordant, key_for_char
from rtkey.reporting import _compute_compact_debug, _compute_compact_summary, render_analysis_text


FIXTURES = Path(__file__).parent / "fixtures"
DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "examples" / "config" / "default.toml"


class AnalysisTests(unittest.TestCase):
    def test_exact_override_applies(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("qaqa", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = result.buckets["same_finger_bigram:outer:plain:curl:adjacent_row:left_pinky"]
        self.assertEqual(bucket.weight, -5.9)
        self.assertAlmostEqual(result.total_score, sum(stat.score for stat in result.buckets.values()))

    def test_expected_pattern_buckets_exist(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("asdfqazplmoknijbuhy", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        categories = {stat.category for stat in result.buckets.values()}
        self.assertIn("hand_alternation_bigram", categories)
        self.assertTrue({"inward_roll", "outward_roll", "redirect", "scissor_bigram"} & categories)

    def test_outer_same_finger_and_scissor_metadata_are_reported(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("qaqwaw", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        self.assertIn("same_finger_bigram:outer:plain:curl:adjacent_row:left_pinky", result.buckets)
        self.assertIn("same_finger_bigram:outer:plain:reach:adjacent_row:left_pinky", result.buckets)
        scissor_bucket = "scissor_bigram:half:curl:concordant:left_ring-left_pinky"
        self.assertIn(scissor_bucket, result.buckets)
        self.assertEqual(result.buckets[scissor_bucket].distinct_patterns, 1)

    def test_gap_scissor_bucket_exists_for_medial_row_change(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("srsr", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = "gap_scissor_bigram:reach:discordant:left_ring-left_index"
        self.assertIn(bucket, result.buckets)
        self.assertEqual(result.buckets[bucket].weight, -0.55)

    def test_exact_roll_override_applies_to_bad_outer_roll(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("sas", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = result.buckets["outward_roll_bigram:same_row:flat:left_ring-left_pinky"]
        self.assertEqual(bucket.weight, -0.45)

    def test_exact_roll_override_is_mirrored_on_right_hand(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("opo", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = result.buckets["outward_roll_bigram:same_row:flat:right_pinky-right_ring"]
        self.assertEqual(bucket.weight, -0.45)

    def test_sus_roll_bucket_exists_for_outer_outroll_pair(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("po", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = "sus_roll_bigram:same_row:flat:right_pinky-right_ring"
        self.assertIn(bucket, result.buckets)
        self.assertEqual(result.buckets[bucket].weight, -0.25)

    def test_prefix_override_applies_to_family_bucket(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("ooo", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = result.buckets["same_finger_bigram:outer:plain:flat:same_row:right_ring"]
        self.assertEqual(bucket.weight, -6.2)

    def test_redirect_role_and_involvement_weights_exist(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("asa", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        self.assertIn("redirect_role_pivot:left_ring", result.buckets)
        self.assertIn("redirect_role_pre:left_pinky", result.buckets)
        self.assertIn("redirect_role_post:left_pinky", result.buckets)
        self.assertIn("redirect_involvement:left_pinky", result.buckets)

    def test_compact_report_uses_new_summary_shape(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("qwertyuiopasdfghjklzxcvbnm", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        text = render_analysis_text(layout, corpus, result, config, corpus_label="fixture")

        self.assertIn("FixtureLayout |", text)
        self.assertIn("fixture |", text)
        self.assertIn("Alt:", text)
        self.assertIn("SKS:", text)
        self.assertIn("Scs:", text)
        self.assertIn("LSB:", text)
        self.assertIn("Finger usage (%):", text)
        self.assertNotIn("Category breakdown:", text)
        self.assertNotIn("Top negative buckets:", text)

    def test_verbose_report_keeps_detailed_sections(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("qaqa", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        text = render_analysis_text(layout, corpus, result, config, corpus_label="fixture", verbose=True)

        self.assertIn("Category breakdown:", text)
        self.assertIn("Top negative buckets:", text)
        self.assertIn("Roll and gap highlights:", text)
        self.assertIn("Compact family summary:", text)
        self.assertIn("Exact bucket stats:", text)
        self.assertIn("Gsr:", text)
        self.assertIn("Hgs:", text)

    def test_compact_summary_splits_add_up(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("asdfjkl;qweruiopzxcvbnm", max_skip_distance=config.max_skip_distance)

        summary = _compute_compact_summary(layout, corpus)

        self.assertAlmostEqual(summary["rol"], summary["rol_in"] + summary["rol_out"], places=6)
        self.assertAlmostEqual(summary["one"], summary["one_in"] + summary["one_out"], places=6)
        self.assertAlmostEqual(summary["rtl"], summary["rtl_in"] + summary["rtl_out"], places=6)
        self.assertAlmostEqual(summary["srs"], summary["srs_in"] + summary["srs_out"], places=6)
        self.assertAlmostEqual(summary["hsr"], summary["hsr_in"] + summary["hsr_out"], places=6)
        self.assertAlmostEqual(summary["gsr"], summary["gsr_in"] + summary["gsr_out"], places=6)
        self.assertAlmostEqual(summary["hgs"], summary["hgs_in"] + summary["hgs_out"], places=6)
        self.assertAlmostEqual(summary["sfs"], summary["sfs_red"] + summary["sfs_alt"], places=6)

    def test_easy_fixture_has_expected_alt_and_same_finger_rates(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        corpus = load_corpus(FIXTURES / "corpus_easy.txt", max_skip_distance=1)

        summary = _compute_compact_summary(layout, corpus)

        self.assertAlmostEqual(summary["alt"], 0.0, places=6)
        self.assertAlmostEqual(summary["sfb"], (3 / 7) * 100, places=6)

    def test_repeat_sequences_are_excluded_from_travel_sfb_and_sfs(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        corpus = build_corpus_stats("fffjfff", max_skip_distance=1)

        summary = _compute_compact_summary(layout, corpus)
        debug = _compute_compact_debug(layout, corpus)

        self.assertAlmostEqual(summary["sfb"], 0.0, places=6)
        self.assertAlmostEqual(summary["sfs"], 0.0, places=6)
        self.assertGreater(debug["repeat_bigram_percent"], 0.0)
        self.assertGreater(debug["repeat_trigram_percent"], 0.0)

    def test_bad_redirect_uses_custom_outer_load_definition(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        corpus = build_corpus_stats("sda", max_skip_distance=1)

        summary = _compute_compact_summary(layout, corpus)

        self.assertGreater(summary["red"], 0.0)
        self.assertAlmostEqual(summary["red_bad"], summary["red"], places=6)

        safer_summary = _compute_compact_summary(layout, build_corpus_stats("dsf", max_skip_distance=1))
        self.assertGreater(safer_summary["red"], 0.0)
        self.assertAlmostEqual(safer_summary["red_bad"], 0.0, places=6)

    def test_same_finger_skip_counts_as_sfs_in_reference_mode(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        corpus = build_corpus_stats("qja", max_skip_distance=1)

        summary = _compute_compact_summary(layout, corpus)

        self.assertAlmostEqual(summary["sfs"], 100.0, places=6)

    def test_bad_same_finger_stats_track_outer_and_long_travel(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        sfb_summary = _compute_compact_summary(layout, build_corpus_stats("aq", max_skip_distance=1))
        self.assertAlmostEqual(sfb_summary["sfb"], 100.0, places=6)
        self.assertAlmostEqual(sfb_summary["sfb_bad"], 100.0, places=6)

        sfs_summary = _compute_compact_summary(layout, build_corpus_stats("qja", max_skip_distance=1))
        self.assertAlmostEqual(sfs_summary["sfs_bad"], 100.0, places=6)

    def test_gap_scissor_summary_tracks_half_gap_subset(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        summary = _compute_compact_summary(layout, build_corpus_stats("srsr", max_skip_distance=1))

        self.assertGreater(summary["gsr"], 0.0)
        self.assertAlmostEqual(summary["gsr"], summary["hgs"], places=6)
        self.assertGreater(summary["gsr_bad"], 0.0)
        self.assertLess(summary["gsr_bad"], summary["gsr"])

    def test_lsb_summary_tracks_bad_subset(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        summary = _compute_compact_summary(layout, build_corpus_stats("st at ;u 'u", max_skip_distance=1))

        self.assertGreater(summary["lsb"], 0.0)
        self.assertAlmostEqual(summary["lsb"], summary["lsb_bad"], places=6)

    def test_concordance_uses_physical_finger_height_model(self) -> None:
        layout = load_layout(Path(__file__).resolve().parents[1] / "examples" / "layouts" / "graphite.toml")

        self.assertTrue(_is_concordant(key_for_char(layout, "h"), key_for_char(layout, "o")))
        self.assertTrue(_is_concordant(key_for_char(layout, "c"), key_for_char(layout, "t")))
        self.assertFalse(_is_concordant(key_for_char(layout, "s"), key_for_char(layout, "r")))

    def test_skip_scissor_summary_tracks_bad_and_alt_red_subsets(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        alt_summary = _compute_compact_summary(layout, build_corpus_stats("wjc", max_skip_distance=1))
        self.assertAlmostEqual(alt_summary["sks"], 100.0, places=6)
        self.assertAlmostEqual(alt_summary["sks_alt"], 100.0, places=6)
        self.assertAlmostEqual(alt_summary["sks_red"], 0.0, places=6)
        self.assertAlmostEqual(alt_summary["sks_bad"], 0.0, places=6)

        red_summary = _compute_compact_summary(layout, build_corpus_stats("qsx", max_skip_distance=1))
        self.assertAlmostEqual(red_summary["sks"], 100.0, places=6)
        self.assertAlmostEqual(red_summary["sks_red"], 100.0, places=6)
        self.assertAlmostEqual(red_summary["sks_alt"], 0.0, places=6)
        self.assertAlmostEqual(red_summary["sks_bad"], 100.0, places=6)

    def test_scissor_summary_merges_adjacent_and_gap_families(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        summary = _compute_compact_summary(layout, build_corpus_stats("wasrsr", max_skip_distance=1))

        self.assertAlmostEqual(summary["scs"], summary["srs"] + summary["gsr"], places=6)
        self.assertAlmostEqual(summary["scs_bad"], summary["srs_bad"] + summary["gsr_bad"], places=6)

    def test_sfs_red_and_alt_are_split_by_trigram_shape(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        alt_summary = _compute_compact_summary(layout, build_corpus_stats("qya", max_skip_distance=1))
        self.assertAlmostEqual(alt_summary["sfs"], 100.0, places=6)
        self.assertAlmostEqual(alt_summary["sfs_alt"], 100.0, places=6)
        self.assertAlmostEqual(alt_summary["sfs_red"], 0.0, places=6)

        red_summary = _compute_compact_summary(layout, build_corpus_stats("qwa", max_skip_distance=1))
        self.assertAlmostEqual(red_summary["sfs"], 100.0, places=6)
        self.assertAlmostEqual(red_summary["sfs_red"], 100.0, places=6)
        self.assertAlmostEqual(red_summary["sfs_alt"], 0.0, places=6)


if __name__ == "__main__":
    unittest.main()
