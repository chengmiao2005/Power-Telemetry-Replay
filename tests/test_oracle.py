"""Small hand-calculated checks for the independent Python reference."""

import math
import unittest

from oracle import replay


def frame(tick, mv=12_000, ma=1_000):
    return tick, (250 + tick) % 256, mv, ma


class ReplayTests(unittest.TestCase):
    def test_wrap_and_reordering(self):
        frames = [frame(i) for i in range(263)]
        self.assertEqual([frames[i][1] for i in (5, 6, 261, 262)], [255, 0, 255, 0])
        r = replay(reversed(frames), len(frames))
        self.assertEqual(r["invalid_rows"], 0)
        self.assertEqual(r["missing"], 0)
        self.assertEqual(r["max_gap"], 0)
        self.assertEqual(r["power_W"], [12.0] * 263)
        for key in ("observed_J", "lower_J", "upper_J", "short_J", "all_J"):
            self.assertAlmostEqual(r[key], 3.156)

    def test_conflicting_equal_powers_and_repeated_copies(self):
        a, b = frame(1), frame(1, 6_000, 2_000)
        frames = [a, b, frame(2, 3_000), b, frame(0, 1_000), a, a]
        for order in (frames, reversed(frames)):
            r = replay(order, 3)
            self.assertEqual((r["duplicates"], r["conflicts"], r["missing"]), (3, 1, 1))
            self.assertTrue(math.isnan(r["power_W"][1]))
            self.assertEqual(r["short_W"], [1.0, 2.0, 3.0])
            self.assertAlmostEqual(r["observed_J"], 0.004)
            self.assertAlmostEqual(r["upper_J"], 0.079)

    def test_invalid_rows_excluded_before_deduplication(self):
        invalid = [
            frame(-1), frame(2), (1, 250, 1, 1), (0, 506, 1, 1),
            frame(0, -1), frame(0, 15_001), frame(1, 1, -1), frame(1, 1, 5_001),
            frame(0, math.inf), frame(1, 1, math.nan), frame(0, 1.1),
            (0.5, 250, 1, 1), (1, 251.5, 1, 1), frame(1, 1, 2.5),
        ]
        valid = [frame(0, 0, 0), frame(1, 15_000, 5_000), (1.0, 251.0, 15_000.0, 5_000.0)]
        r = replay(invalid * 2 + valid, 2)
        self.assertEqual(r["invalid_rows"], 2 * len(invalid))
        self.assertEqual((r["duplicates"], r["conflicts"]), (1, 0))
        self.assertEqual(r["power_W"], [0.0, 75.0])
        self.assertEqual(r["all_J"], 0.075)

    def test_short_limit_and_long_interior_gap(self):
        r = replay([frame(0, 1_000), frame(4, 5_000), frame(9, 10_000)], 10)
        self.assertEqual((r["missing"], r["max_gap"]), (7, 4))
        self.assertEqual((r["short_filled"], r["unresolved"]), (3, 4))
        self.assertEqual(r["short_W"][:5], [1, 2, 3, 4, 5])
        self.assertTrue(all(map(math.isnan, r["short_W"][5:9])))
        self.assertEqual(r["all_W"], list(range(1, 11)))
        self.assertTrue(math.isnan(r["short_J"]))
        self.assertAlmostEqual(r["all_J"], 0.055)

    def test_interpolate_power_and_preserve_half_nanojoule(self):
        r = replay([frame(0, 1, 1), frame(2, 2, 2)], 3)
        self.assertEqual(r["short_W"], [1e-6, 2.5e-6, 4e-6])
        self.assertEqual(r["short_J"], 7.5e-9)
        self.assertEqual(r["all_J"], r["short_J"])

    def test_edge_gaps_are_not_extrapolated(self):
        r = replay([frame(2), frame(4)], 8)
        self.assertEqual((r["max_gap"], r["short_filled"], r["unresolved"]), (3, 1, 5))
        for key in ("short_W", "all_W"):
            self.assertEqual(r[key][2:5], [12.0] * 3)
            self.assertTrue(all(math.isnan(r[key][t]) for t in (0, 1, 5, 6, 7)))
        self.assertTrue(math.isnan(r["short_J"]) and math.isnan(r["all_J"]))

    def test_empty_and_single_anchor(self):
        for frames, expected_gap in (([], 5), ([frame(1)], 3)):
            r = replay(frames, 5)
            self.assertEqual(r["max_gap"], expected_gap)
            self.assertEqual(r["unresolved"], 5 - len(frames))
            self.assertAlmostEqual(r["lower_J"], len(frames) * 0.012)
            self.assertAlmostEqual(r["upper_J"], r["lower_J"] + r["missing"] * 0.075)
            self.assertTrue(math.isnan(r["short_J"]) and math.isnan(r["all_J"]))


if __name__ == "__main__":
    unittest.main()
