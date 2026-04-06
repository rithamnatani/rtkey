from pathlib import Path
import unittest

from rtkey.analyzer import analyze_layout
from rtkey.cli import _resolve_config_path, _resolve_corpus_path, _resolve_layout_path
from rtkey.compact import is_bad_scissor_pair
from rtkey.config import load_config
from rtkey.corpus import build_corpus_stats, load_corpus
from rtkey.layouts import load_layout
from rtkey.models import Key
from rtkey.patterns import _is_concordant, _scissor_distance_factor, buckets_for_key_bigram, key_for_char
from rtkey.reporting import render_analysis_text
from rtkey.metrics import compute_compact_debug, compute_compact_summary
from rtkey.scoring import resolve_weight


FIXTURES = Path(__file__).parent / "fixtures"
REF_CONFIG = Path(__file__).resolve().parents[1] / "examples" / "config" / "ref.toml"


class AnalysisTests(unittest.TestCase):
    def test_cli_resolves_bare_names_without_extensions(self) -> None:
        self.assertEqual(_resolve_layout_path("rain").name, "rain.toml")
        self.assertEqual(_resolve_corpus_path("mixed").name, "mixed.txt")
        self.assertEqual(_resolve_config_path("default").name, "default.toml")

    def test_cli_defaults_to_mixed_corpus(self) -> None:
        self.assertEqual(_resolve_corpus_path(None).name, "mixed.txt")

    def test_exact_override_applies(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("qaqa", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = result.buckets["same_finger_bigram:pinky"]
        self.assertIn("outroll:same_row:flat:pinky-ring", config.exact_weights)
        self.assertEqual(bucket.weight, 0.0)
        self.assertAlmostEqual(
            result.total_score,
            config.score_offset + sum(stat.score for stat in result.buckets.values()),
        )

    def test_expected_pattern_buckets_exist(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("asdfqazplmoknijbuhy", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        categories = {stat.category for stat in result.buckets.values()}
        self.assertIn("finger_travel", categories)
        self.assertIn("position", categories)
        self.assertIn("alternation", categories)
        self.assertTrue({"inroll", "outroll", "redirect", "scissor"} & categories)

    def test_finger_travel_bucket_uses_mirrored_finger_name(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("qqqqqqqqqq", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = result.buckets["finger_travel:pinky"]
        self.assertGreater(bucket.frequency, 0.0)
        self.assertEqual(bucket.weight, 0.0)

    def test_skip_multiplier_loads_from_config(self) -> None:
        config = load_config(REF_CONFIG)

        self.assertEqual(config.skip_multiplier, 0.0)
        self.assertEqual(config.generation.baseline_layout, "colemak")
        self.assertEqual(config.generation.compare_metrics, ("sfb", "sfs"))
        self.assertEqual(config.generation.caps, {})

    def test_reference_config_loads_full_bucket_space(self) -> None:
        config = load_config(REF_CONFIG)

        self.assertIn("same_finger_bigram:pinky", config.exact_weights)
        self.assertIn("scissor:home:middle-index:up", config.exact_weights)
        self.assertIn("scissor:middle-index:up", config.exact_weights)
        self.assertIn("finger_travel:pinky", config.exact_weights)
        self.assertIn("outroll:same_row:flat:pinky-ring", config.exact_weights)

    def test_position_bucket_tracks_t_and_u_penalty(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("tyu", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        left_corner = result.buckets["position:t"]
        right_corner = result.buckets["position:u"]
        self.assertEqual(left_corner.count, 1)
        self.assertEqual(right_corner.count, 1)
        self.assertAlmostEqual(left_corner.frequency, 1 / 3, places=6)
        self.assertAlmostEqual(right_corner.frequency, 1 / 3, places=6)
        self.assertEqual(left_corner.weight, 0.0)
        self.assertEqual(right_corner.weight, 0.0)

    def test_finger_travel_penalizes_reach_more_than_home_for_same_finger(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config_path = FIXTURES / "_tmp_finger_travel.toml"
        try:
            config_path.write_text(
                "\n".join(
                    [
                        "[analysis]",
                        "max_skip_distance = 1",
                        "",
                        "[weights.categories]",
                        "finger_travel = -1.0",
                    ]
                ),
                encoding="utf-8",
            )
            config = load_config(config_path)

            home = analyze_layout(
                layout,
                build_corpus_stats("aqa", max_skip_distance=config.max_skip_distance),
                config,
            )
            high_travel = analyze_layout(
                layout,
                build_corpus_stats("qzq", max_skip_distance=config.max_skip_distance),
                config,
            )
        finally:
            if config_path.exists():
                config_path.unlink()

        self.assertLess(
            high_travel.buckets["finger_travel:pinky"].score,
            home.buckets["finger_travel:pinky"].score,
        )

    def test_reference_config_uses_sparse_position_overrides(self) -> None:
        config = load_config(REF_CONFIG)

        self.assertIn("outroll:same_row:flat:pinky-ring", config.exact_weights)

    def test_reference_config_includes_position_overrides(self) -> None:
        config = load_config(REF_CONFIG)

        self.assertIn("position:t", config.exact_weights)
        self.assertIn("position:u", config.exact_weights)

    def test_reference_config_simplifies_overlapping_penalties(self) -> None:
        config = load_config(REF_CONFIG)

        self.assertEqual(config.category_weights["finger_travel"], 0.0)
        self.assertEqual(config.category_weights["same_finger_bigram"], 0.0)
        self.assertEqual(config.category_weights["same_finger_skipgram"], 0.0)
        self.assertEqual(config.category_weights["scissor"], 0.0)
        self.assertEqual(config.category_weights["redirect_involvement"], 0.0)

    def test_same_finger_and_scissor_metadata_are_reported(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("qaqwaw", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        self.assertIn("same_finger_bigram:pinky", result.buckets)
        self.assertIn("scissor:pinky", result.buckets)
        self.assertIn("scissor:ring", result.buckets)
        self.assertEqual(result.buckets["scissor:pinky"].distinct_patterns, 2)
        self.assertEqual(result.buckets["same_finger_bigram:pinky"].distinct_patterns, 2)

    def test_gap_scissor_bucket_exists_for_medial_row_change(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("srsr", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = "scissor:ring"
        self.assertIn(bucket, result.buckets)
        self.assertEqual(result.buckets[bucket].weight, 0.0)

    def test_exact_roll_override_applies_to_out_roll(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("sas", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = result.buckets["outroll:same_row:flat:pinky-ring"]
        self.assertEqual(bucket.weight, 0.0)

    def test_exact_roll_override_is_mirrored_on_right_hand(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("opo", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = result.buckets["outroll:same_row:flat:pinky-ring"]
        self.assertEqual(bucket.weight, 0.0)

    def test_prefix_override_applies_to_family_bucket(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("sss", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = result.buckets["same_finger_bigram:ring"]
        self.assertEqual(bucket.weight, 0.0)

    def test_middle_index_reach_scissor_override_applies(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("dr", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        bucket = result.buckets["scissor:middle-index:up"]
        self.assertEqual(bucket.weight, 0.0)

    def test_scissor_weighting_favors_verticality_over_horizontal_span(self) -> None:
        narrow = (
            Key("narrow-middle", 0, 2, "left", "left_middle"),
            Key("narrow-index", 2, 3, "left", "left_index"),
        )
        wide = (
            Key("wide-middle", 0, 2, "left", "left_middle"),
            Key("wide-index", 2, 4, "left", "left_index"),
        )
        shallow = (
            Key("shallow-middle", 0, 2, "left", "left_middle"),
            Key("shallow-index", 1, 3, "left", "left_index"),
        )

        self.assertGreater(_scissor_distance_factor(*narrow), _scissor_distance_factor(*wide))
        self.assertGreater(_scissor_distance_factor(*narrow), _scissor_distance_factor(*shallow))

    def test_skip_scissor_weighting_uses_same_distance_shape(self) -> None:
        narrow = (
            Key("narrow-middle", 0, 2, "right", "right_middle"),
            Key("narrow-index", 2, 3, "right", "right_index"),
        )
        wide = (
            Key("wide-middle", 0, 2, "right", "right_middle"),
            Key("wide-index", 2, 4, "right", "right_index"),
        )

        self.assertGreater(_scissor_distance_factor(*narrow), _scissor_distance_factor(*wide))

    def test_redirect_involvement_weights_exist(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("asa", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        self.assertIn("redirect", {stat.category for stat in result.buckets.values()})
        self.assertIn("redirect_involvement:pinky", result.buckets)
        self.assertIn("redirect_involvement:ring", result.buckets)

    def test_compact_report_uses_new_summary_shape(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("qwertyuiopasdfghjklzxcvbnm", max_skip_distance=config.max_skip_distance)
        result = analyze_layout(layout, corpus, config)

        text = render_analysis_text(layout, corpus, result, config, corpus_label="fixture")

        self.assertIn("FixtureLayout |", text)
        self.assertIn("fixture |", text)
        self.assertIn("Alt:", text)
        self.assertIn("SSc:", text)
        self.assertIn("Scr:", text)
        self.assertIn("LSB:", text)
        self.assertIn("Spc:", text)
        self.assertIn("Finger usage (%):", text)
        self.assertNotIn("Category breakdown:", text)
        self.assertNotIn("Top negative buckets:", text)

    def test_verbose_report_keeps_detailed_sections(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)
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
        config = load_config(REF_CONFIG)
        corpus = build_corpus_stats("asdfjkl;qweruiopzxcvbnm", max_skip_distance=config.max_skip_distance)

        summary = compute_compact_summary(layout, corpus)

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

        summary = compute_compact_summary(layout, corpus)

        self.assertAlmostEqual(summary["alt"], (4 / 7) * 100, places=6)
        self.assertAlmostEqual(summary["rol"], 0.0, places=6)
        self.assertAlmostEqual(summary["sfb"], (3 / 7) * 100, places=6)

    def test_bigram_alt_and_roll_are_pair_based(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(REF_CONFIG)

        alt_summary = compute_compact_summary(layout, build_corpus_stats("qy", max_skip_distance=config.max_skip_distance))
        self.assertAlmostEqual(alt_summary["alt"], 100.0, places=6)
        self.assertAlmostEqual(alt_summary["rol"], 0.0, places=6)

        roll_summary = compute_compact_summary(layout, build_corpus_stats("as", max_skip_distance=config.max_skip_distance))
        self.assertAlmostEqual(roll_summary["alt"], 0.0, places=6)
        self.assertAlmostEqual(roll_summary["rol"], 100.0, places=6)
        self.assertAlmostEqual(roll_summary["rol_in"], 100.0, places=6)

    def test_repeat_sequences_are_excluded_from_travel_sfb_and_sfs(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        corpus = build_corpus_stats("fffjfff", max_skip_distance=1)

        summary = compute_compact_summary(layout, corpus)
        debug = compute_compact_debug(layout, corpus)

        self.assertAlmostEqual(summary["sfb"], 0.0, places=6)
        self.assertAlmostEqual(summary["sfs"], 0.0, places=6)
        self.assertGreater(debug["repeat_bigram_percent"], 0.0)
        self.assertGreater(debug["repeat_trigram_percent"], 0.0)

    def test_bad_redirect_uses_custom_outer_load_definition(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        corpus = build_corpus_stats("sda", max_skip_distance=1)

        summary = compute_compact_summary(layout, corpus)

        self.assertGreater(summary["red"], 0.0)
        self.assertAlmostEqual(summary["red_bad"], summary["red"], places=6)

        safer_summary = compute_compact_summary(layout, build_corpus_stats("dsf", max_skip_distance=1))
        self.assertGreater(safer_summary["red"], 0.0)
        self.assertAlmostEqual(safer_summary["red_bad"], 0.0, places=6)

    def test_same_finger_skip_counts_as_sfs_in_reference_mode(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        corpus = build_corpus_stats("qja", max_skip_distance=1)

        summary = compute_compact_summary(layout, corpus)

        self.assertAlmostEqual(summary["sfs"], 100.0, places=6)

    def test_bad_same_finger_stats_track_outer_and_long_travel(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        sfb_summary = compute_compact_summary(layout, build_corpus_stats("aq", max_skip_distance=1))
        self.assertAlmostEqual(sfb_summary["sfb"], 100.0, places=6)
        self.assertAlmostEqual(sfb_summary["sfb_bad"], 100.0, places=6)

        sfs_summary = compute_compact_summary(layout, build_corpus_stats("qja", max_skip_distance=1))
        self.assertAlmostEqual(sfs_summary["sfs_bad"], 100.0, places=6)

    def test_gap_scissor_summary_tracks_half_gap_subset(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        summary = compute_compact_summary(layout, build_corpus_stats("srsr", max_skip_distance=1))

        self.assertGreater(summary["gsr"], 0.0)
        self.assertAlmostEqual(summary["gsr"], summary["hgs"], places=6)
        self.assertAlmostEqual(summary["gsr_bad"], 0.0, places=6)

    def test_middle_index_scissor_counts_as_bad(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        summary = compute_compact_summary(layout, build_corpus_stats("dr", max_skip_distance=1))

        self.assertGreater(summary["srs"], 0.0)
        self.assertAlmostEqual(summary["srs_bad"], summary["srs"], places=6)
        self.assertAlmostEqual(summary["scs_bad"], summary["srs_bad"], places=6)

    def test_bottom_row_middle_index_pairs_are_not_bad_scissors(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        left_middle = key_for_char(layout, "x")
        left_index = key_for_char(layout, "f")
        right_middle = key_for_char(layout, ".")
        right_index = key_for_char(layout, "k")

        self.assertFalse(is_bad_scissor_pair(left_middle, left_index))
        self.assertFalse(is_bad_scissor_pair(right_middle, right_index))

    def test_row_specific_scissor_buckets_split_home_and_bottom_rows(self) -> None:
        home_row = buckets_for_key_bigram(
            Key("d", 1, 1, "left", "left_middle"),
            Key("r", 0, 2, "left", "left_index"),
        )
        bottom_row = buckets_for_key_bigram(
            Key("x", 2, 1, "left", "left_middle"),
            Key("f", 1, 2, "left", "left_index"),
        )

        self.assertIn("scissor:home:middle-index:up", home_row)
        self.assertIn("scissor:bottom:middle-index:up", bottom_row)

    def test_lsb_summary_tracks_bad_subset(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        summary = compute_compact_summary(layout, build_corpus_stats("st at ;u 'u", max_skip_distance=1))

        self.assertGreater(summary["lsb"], 0.0)
        self.assertAlmostEqual(summary["lsb"], summary["lsb_bad"], places=6)

    def test_concordance_uses_physical_finger_height_model(self) -> None:
        layout = load_layout(Path(__file__).resolve().parents[1] / "examples" / "layouts" / "graphite.toml")

        self.assertTrue(_is_concordant(key_for_char(layout, "h"), key_for_char(layout, "o")))
        self.assertTrue(_is_concordant(key_for_char(layout, "c"), key_for_char(layout, "t")))
        self.assertFalse(_is_concordant(key_for_char(layout, "s"), key_for_char(layout, "r")))

    def test_skip_scissor_summary_tracks_bad_and_alt_red_subsets(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        alt_summary = compute_compact_summary(layout, build_corpus_stats("wjc", max_skip_distance=1))
        self.assertAlmostEqual(alt_summary["sks"], 100.0, places=6)
        self.assertAlmostEqual(alt_summary["sks_alt"], 100.0, places=6)
        self.assertAlmostEqual(alt_summary["sks_red"], 0.0, places=6)
        self.assertAlmostEqual(alt_summary["sks_bad"], 0.0, places=6)

        red_summary = compute_compact_summary(layout, build_corpus_stats("qsx", max_skip_distance=1))
        self.assertAlmostEqual(red_summary["sks"], 100.0, places=6)
        self.assertAlmostEqual(red_summary["sks_red"], 100.0, places=6)
        self.assertAlmostEqual(red_summary["sks_alt"], 0.0, places=6)
        self.assertAlmostEqual(red_summary["sks_bad"], 100.0, places=6)

    def test_scissor_summary_merges_adjacent_and_gap_families(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        summary = compute_compact_summary(layout, build_corpus_stats("wasrsr", max_skip_distance=1))

        self.assertAlmostEqual(summary["scs"], summary["srs"] + summary["gsr"], places=6)
        self.assertAlmostEqual(summary["scs_bad"], summary["srs_bad"] + summary["gsr_bad"], places=6)

    def test_sfs_red_and_alt_are_split_by_trigram_shape(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        alt_summary = compute_compact_summary(layout, build_corpus_stats("qya", max_skip_distance=1))
        self.assertAlmostEqual(alt_summary["sfs"], 100.0, places=6)
        self.assertAlmostEqual(alt_summary["sfs_alt"], 100.0, places=6)
        self.assertAlmostEqual(alt_summary["sfs_red"], 0.0, places=6)

        red_summary = compute_compact_summary(layout, build_corpus_stats("qwa", max_skip_distance=1))
        self.assertAlmostEqual(red_summary["sfs"], 100.0, places=6)
        self.assertAlmostEqual(red_summary["sfs_red"], 100.0, places=6)
        self.assertAlmostEqual(red_summary["sfs_alt"], 0.0, places=6)

    def test_skip_multiplier_derives_skip_weights(self) -> None:
        config_path = FIXTURES / "_tmp_skip_multiplier.toml"
        try:
            config_path.write_text(
                "\n".join(
                    [
                        "[weights.derived]",
                        "skip_multiplier = 0.25",
                        "",
                        "[weights.categories]",
                        "same_finger_bigram = -8.0",
                        "scissor = -4.0",
                        "",
                        "[weights.exact]",
                        '"same_finger_bigram:pinky" = -12.0',
                        '"scissor:home:middle-index:up" = -6.0',
                        '"scissor:bottom:middle-index:up" = -1.5',
                    ]
                ),
                encoding="utf-8",
            )

            config = load_config(config_path)

            self.assertEqual(config.skip_multiplier, 0.25)
            self.assertEqual(
                resolve_weight("same_finger_skipgram:pinky", config),
                -3.0,
            )
            self.assertEqual(resolve_weight("scissor:home:middle-index:up", config), -6.0)
            self.assertEqual(resolve_weight("scissor:bottom:middle-index:up", config), -1.5)
            self.assertEqual(resolve_weight("scissor_skipgram:ring", config), -1.0)
        finally:
            if config_path.exists():
                config_path.unlink()


if __name__ == "__main__":
    unittest.main()
