import unittest

from rtkey.geometry import canonical_geometry


class GeometryTests(unittest.TestCase):
    def test_wide_angle_assignments_match_expected_fingers(self) -> None:
        geometry = canonical_geometry()

        left_index_keys = {key_id for key_id, key in geometry.keys.items() if key.finger == "left_index"}
        right_index_keys = {key_id for key_id, key in geometry.keys.items() if key.finger == "right_index"}
        left_pinky_keys = {key_id for key_id, key in geometry.keys.items() if key.finger == "left_pinky"}
        right_pinky_keys = {key_id for key_id, key in geometry.keys.items() if key.finger == "right_pinky"}
        left_ring_keys = {key_id for key_id, key in geometry.keys.items() if key.finger == "left_ring"}
        right_ring_keys = {key_id for key_id, key in geometry.keys.items() if key.finger == "right_ring"}

        self.assertEqual(left_index_keys, {"r", "t", "f", "g", "c", "v"})
        self.assertEqual(right_index_keys, {"u", "i", "j", "k", "m", "comma"})
        self.assertEqual(left_pinky_keys, {"q", "a", "lshift"})
        self.assertEqual(right_pinky_keys, {"lbracket", "apostrophe", "rshift"})
        self.assertEqual(left_ring_keys, {"w", "s", "z"})
        self.assertEqual(right_ring_keys, {"p", "semicolon", "slash"})
        self.assertNotIn("y", geometry.keys)
        self.assertNotIn("h", geometry.keys)
        self.assertNotIn("b", geometry.keys)
        self.assertNotIn("n", geometry.keys)


if __name__ == "__main__":
    unittest.main()
