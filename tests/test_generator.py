from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

from rtkey.cli import main
from rtkey.config import load_config
from rtkey.corpus import build_corpus_stats, build_corpus_stats_for_chars
from rtkey.generator import _get_search_objective, generate_layouts, parse_locked_characters
from rtkey.layouts import load_layout


REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "tests" / "fixtures"
DEFAULT_CONFIG = REPO_ROOT / "examples" / "config" / "default.toml"


class GeneratorTests(unittest.TestCase):
    def test_parse_locked_characters_ignores_spacing(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        locked = parse_locked_characters(layout, "asdf jkl;")

        self.assertEqual(locked, {"a", "s", "d", "f", "j", "k", "l", ";"})

    def test_parse_locked_characters_rejects_missing_keys(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        with self.assertRaisesRegex(ValueError, "Locked keys are not present"):
            parse_locked_characters(layout, "1")

    def test_generate_layouts_keeps_locked_positions_fixed(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats(
            "thequickbrownfoxjumpsoverthelazydogthequickbrownfox",
            max_skip_distance=config.max_skip_distance,
        )

        generated = generate_layouts(
            layout,
            corpus,
            config,
            locked="asdf jkl;",
            steps=60,
            restarts=6,
            top_n=3,
            seed=7,
        )

        self.assertGreaterEqual(len(generated.entries), 1)
        self.assertLessEqual(len(generated.entries), 3)
        self.assertGreater(generated.distinct_layouts_tested, 1)
        self.assertEqual(
            [entry.score for entry in generated.entries],
            sorted((entry.score for entry in generated.entries), reverse=True),
        )
        for entry in generated.entries:
            for char in "asdfjkl;":
                self.assertEqual(
                    entry.layout.char_to_position[char],
                    layout.char_to_position[char],
                )

    def test_generate_layouts_returns_base_when_everything_is_locked(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("abcdefgabcdefg", max_skip_distance=config.max_skip_distance)
        locked = "".join(layout.position_to_char.values())

        generated = generate_layouts(
            layout,
            corpus,
            config,
            locked=locked,
            steps=10,
            restarts=2,
            top_n=3,
            seed=1,
        )

        self.assertEqual(len(generated.entries), 1)
        self.assertEqual(generated.entries[0].layout.position_to_char, layout.position_to_char)
        self.assertEqual(generated.distinct_layouts_tested, 1)

    def test_search_objective_is_cached_for_same_inputs(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("thequickbrownfox", max_skip_distance=config.max_skip_distance)

        _, first = _get_search_objective(layout, corpus, config, trigram_precision=100)
        _, second = _get_search_objective(layout, corpus, config, trigram_precision=100)

        self.assertIs(first, second)

    def test_search_objective_cache_includes_skip_multiplier(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats("thequickbrownfox", max_skip_distance=config.max_skip_distance)
        config_path = FIXTURES / "_tmp_skip_cache.toml"
        try:
            config_path.write_text(
                "\n".join(
                    [
                        "[analysis]",
                        "max_skip_distance = 1",
                        "",
                        "[weights.derived]",
                        "skip_multiplier = 0.5",
                    ]
                ),
                encoding="utf-8",
            )
            tweaked = load_config(config_path)

            _, first = _get_search_objective(layout, corpus, config, trigram_precision=100)
            _, second = _get_search_objective(layout, corpus, tweaked, trigram_precision=100)

            self.assertIsNot(first, second)
        finally:
            if config_path.exists():
                config_path.unlink()

    def test_generate_layouts_reuses_exact_final_scores_on_repeat_run(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats(
            "thequickbrownfoxjumpsoverthelazydogthequickbrownfox",
            max_skip_distance=config.max_skip_distance,
        )

        first = generate_layouts(
            layout,
            corpus,
            config,
            locked="asdf jkl;",
            steps=30,
            restarts=4,
            top_n=3,
            seed=11,
        )

        with patch("rtkey.generator.analyze_layout") as analyze_mock:
            second = generate_layouts(
                layout,
                corpus,
                config,
                locked="asdf jkl;",
                steps=30,
                restarts=4,
                top_n=3,
                seed=11,
            )

        analyze_mock.assert_not_called()
        self.assertEqual(
            [(entry.layout.position_to_char, entry.score) for entry in first.entries],
            [(entry.layout.position_to_char, entry.score) for entry in second.entries],
        )
        self.assertEqual(first.distinct_layouts_tested, second.distinct_layouts_tested)

    def test_cli_gen_renders_generated_layouts(self) -> None:
        stdout = StringIO()

        with redirect_stdout(stdout):
            exit_code = main(
                [
                    "gen",
                    str(FIXTURES / "layout_valid.toml"),
                    "--corpus",
                    str(FIXTURES / "corpus_easy.txt"),
                    "--config",
                    str(DEFAULT_CONFIG),
                    "--pins",
                    "asdf jkl;",
                    "--steps",
                    "20",
                    "--restarts",
                    "4",
                    "--seed",
                    "3",
                ]
            )

        text = stdout.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn("Generated Layouts | FixtureLayout | corpus_easy", text)
        self.assertIn("Locked: asdf jkl;", text)
        self.assertIn("Distinct layouts tested:", text)
        self.assertIn(" 1. FixtureLayout_gen_1", text)

    def test_cli_gen_supports_symbol_only_layers_with_movable_blanks(self) -> None:
        stdout = StringIO()
        corpus_path = FIXTURES / "_tmp_number_corpus.txt"
        try:
            corpus_path.write_text("2024 314159 8675309 101010", encoding="utf-8")

            with redirect_stdout(stdout):
                exit_code = main(
                    [
                        "gen",
                        str(FIXTURES / "layer_numbers.toml"),
                        "--corpus",
                        str(corpus_path),
                        "--config",
                        str(DEFAULT_CONFIG),
                        "--steps",
                        "20",
                        "--restarts",
                        "4",
                        "--seed",
                        "5",
                    ]
                )
        finally:
            if corpus_path.exists():
                corpus_path.unlink()

        text = stdout.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn("Generated Layouts | NumberLayer | _tmp_number_corpus", text)
        self.assertIn("Distinct layouts tested:", text)
        self.assertIn(" 1. NumberLayer_gen_1", text)
        self.assertIn("·", text)

    def test_symbol_only_generation_deduplicates_render_identical_blank_layouts(self) -> None:
        layout = load_layout(FIXTURES / "layer_numbers.toml")
        config = load_config(DEFAULT_CONFIG)
        corpus = build_corpus_stats_for_chars(
            "1234512345",
            {"1", "2", "3", "4", "5"},
            max_skip_distance=config.max_skip_distance,
        )

        generated = generate_layouts(
            layout,
            corpus,
            config,
            steps=20,
            restarts=4,
            top_n=3,
            seed=2,
        )

        rendered_layouts = [tuple(sorted(entry.layout.position_to_char.items())) for entry in generated.entries]
        self.assertEqual(len(rendered_layouts), len(set(rendered_layouts)))

    def test_cli_top_supports_metric_sort_and_filter(self) -> None:
        stdout = StringIO()

        with redirect_stdout(stdout):
            exit_code = main(
                [
                    "top",
                    "--corpus",
                    str(FIXTURES / "corpus_easy.txt"),
                    "--config",
                    str(DEFAULT_CONFIG),
                    "--sort",
                    "sfbs",
                    "--filter",
                    "sfb < 100",
                    "--limit",
                    "3",
                ]
            )

        text = stdout.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn("Top Layouts | corpus_easy", text)
        self.assertIn("sort=sfb", text)
        self.assertIn("filter=sfb < 100", text)
        self.assertIn("| SFB:", text)

    def test_cli_top_supports_powershell_safe_filter_operator_aliases(self) -> None:
        stdout = StringIO()

        with redirect_stdout(stdout):
            exit_code = main(
                [
                    "top",
                    "--corpus",
                    str(FIXTURES / "corpus_easy.txt"),
                    "--config",
                    str(DEFAULT_CONFIG),
                    "--sort",
                    "scs_bad",
                    "--filter",
                    "scs_bad",
                    "le",
                    "100",
                    "--limit",
                    "3",
                ]
            )

        text = stdout.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn("sort=scs_bad", text)
        self.assertIn("filter=scs_bad <= 100", text)

    def test_cli_top_supports_home_row_mode(self) -> None:
        stdout = StringIO()

        with redirect_stdout(stdout):
            exit_code = main(
                [
                    "top",
                    "--corpus",
                    str(FIXTURES / "corpus_easy.txt"),
                    "--config",
                    str(DEFAULT_CONFIG),
                    "--hr",
                    "--limit",
                    "5",
                ]
            )

        text = stdout.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn("home_rows", text)


if __name__ == "__main__":
    unittest.main()
