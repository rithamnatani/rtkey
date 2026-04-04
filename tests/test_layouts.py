from pathlib import Path
import unittest

from rtkey.layouts import load_layout


FIXTURES = Path(__file__).parent / "fixtures"
EXAMPLE_LAYOUTS = Path(__file__).resolve().parents[1] / "examples" / "layouts"


class LayoutTests(unittest.TestCase):
    def test_load_valid_layout(self) -> None:
        layout = load_layout(FIXTURES / "layout_valid.toml")
        self.assertEqual(layout.name, "FixtureLayout")
        self.assertEqual(layout.position_to_char["q"], "q")
        self.assertEqual(layout.char_to_position["m"], "comma")
        self.assertEqual(layout.char_to_position[";"], "apostrophe")

    def test_duplicate_characters_fail(self) -> None:
        with self.assertRaisesRegex(ValueError, "Duplicate character"):
            load_layout(FIXTURES / "layout_duplicate.toml")

    def test_symbol_only_layer_with_movable_blanks_loads(self) -> None:
        layout = load_layout(FIXTURES / "layer_numbers.toml")

        self.assertEqual(sum(1 for char in layout.char_to_position if char.isalpha()), 0)
        self.assertEqual(sum(1 for char in layout.position_to_char.values() if char == "·"), 20)
        self.assertEqual(layout.char_to_position["1"], "q")

    def test_example_layouts_load(self) -> None:
        expected_subset = {
            "apt.toml",
            "canary.toml",
            "colemak_dh.toml",
            "colemak.toml",
            "dvorak.toml",
            "gallium.toml",
            "graphite.toml",
            "halmak.toml",
            "krai.toml",
            "mtgap.toml",
            "nerps.toml",
            "norman.toml",
            "qgmlwy.toml",
            "qwerty.toml",
            "rain.toml",
            "recurva.toml",
            "rthium.toml",
            "semimak.toml",
            "strdy.toml",
            "sturdy.toml",
            "whorf.toml",
            "workman.toml",
        }
        found = sorted(path.name for path in EXAMPLE_LAYOUTS.glob("*.toml"))
        self.assertTrue(expected_subset.issubset(set(found)))
        self.assertGreaterEqual(len(found), len(expected_subset))
        for name in found:
            layout = load_layout(EXAMPLE_LAYOUTS / name)
            self.assertEqual(sum(1 for char in layout.char_to_position if char.isalpha()), 26)


if __name__ == "__main__":
    unittest.main()
