from pathlib import Path
import unittest

from rtkey.corpus import build_corpus_stats
from rtkey.inspectors import (
    collect_lsb_sections,
    collect_redirect_sections,
    collect_scissor_sections,
    collect_skip_scissor_sections,
    collect_sfb_sections,
    collect_sfs_sections,
)
from rtkey.layouts import load_layout


FIXTURES = Path(__file__).parent / "fixtures"


class InspectorTests(unittest.TestCase):
    def test_lsb_sections_collect_bad_subset_and_scissors_skip_them(self) -> None:
        layout = load_layout(FIXTURES / "layout_lsb.toml")
        corpus = build_corpus_stats("st ;u 'u at", max_skip_distance=1)

        lsb_sections = collect_lsb_sections(layout, corpus)
        self.assertEqual([item.pattern for item in lsb_sections[0].items], ["'u", ";u", "at", "st"])
        self.assertEqual([item.pattern for item in lsb_sections[1].items], ["'u", ";u", "at", "st"])

        scissor_sections = collect_scissor_sections(layout, corpus)
        for section in scissor_sections:
            self.assertEqual(section.items, [])

    def test_sfb_and_sfs_sections_include_bad_subsets(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        sfb_sections = collect_sfb_sections(layout, build_corpus_stats("qaqa", max_skip_distance=1))
        self.assertEqual(sfb_sections[0].items[0].pattern, "qa")
        self.assertEqual(sfb_sections[0].items[0].count, 2)
        self.assertGreater(sfb_sections[0].items[0].percent, 0.0)
        self.assertEqual(sfb_sections[1].items[0].pattern, "qa")
        self.assertEqual(sfb_sections[1].items[0].count, 2)

        sfs_sections = collect_sfs_sections(layout, build_corpus_stats("qyaqya", max_skip_distance=1))
        self.assertEqual(sfs_sections[0].items[0].pattern, "qa")
        self.assertEqual(sfs_sections[0].items[0].count, 2)
        self.assertEqual(sfs_sections[1].items[0].pattern, "qa")
        self.assertEqual(sfs_sections[1].items[0].count, 2)

    def test_redirect_and_scissor_sections_collect_expected_patterns(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        redirect_sections = collect_redirect_sections(layout, build_corpus_stats("sdasda", max_skip_distance=1))
        self.assertEqual(redirect_sections[0].items[0].pattern, "sda")
        self.assertEqual(redirect_sections[0].items[0].count, 2)
        self.assertEqual(redirect_sections[1].items[0].pattern, "sda")
        self.assertEqual(redirect_sections[1].items[0].count, 2)

        scissor_sections = collect_scissor_sections(layout, build_corpus_stats("wawr", max_skip_distance=1))
        self.assertEqual(scissor_sections[0].items[0].pattern, "aw")
        self.assertEqual(scissor_sections[0].items[0].count, 1)
        self.assertEqual(scissor_sections[1].items, [])
        self.assertEqual(scissor_sections[2].items, [])
        self.assertEqual(scissor_sections[3].items[0].pattern, "aw")
        self.assertEqual(scissor_sections[3].items[0].count, 1)
        self.assertEqual(scissor_sections[4].items[0].pattern, "aw")
        self.assertEqual(scissor_sections[4].items[0].count, 1)

    def test_bad_half_gap_scissors_only_flag_the_nasty_shapes(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        sections = collect_scissor_sections(layout, build_corpus_stats("srqdpegl", max_skip_distance=1))
        bad_half_gap_patterns = [item.pattern for item in sections[8].items]

        self.assertIn("sr", bad_half_gap_patterns)
        self.assertIn("qd", bad_half_gap_patterns)
        self.assertNotIn("pe", bad_half_gap_patterns)
        self.assertNotIn("gl", bad_half_gap_patterns)

    def test_skip_scissor_sections_collect_bad_and_alt_red_subsets(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")

        sections = collect_skip_scissor_sections(layout, build_corpus_stats("wjc qsx", max_skip_distance=1))

        self.assertEqual([item.pattern for item in sections[0].items], ["qx", "wc"])
        self.assertEqual([item.pattern for item in sections[1].items], ["qx"])
        self.assertEqual([item.pattern for item in sections[2].items], ["qx"])
        self.assertEqual([item.pattern for item in sections[3].items], ["wc"])


if __name__ == "__main__":
    unittest.main()
