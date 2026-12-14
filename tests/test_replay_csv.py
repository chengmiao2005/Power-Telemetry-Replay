"""Hand-checked CSV, missing-data and custom threshold cases."""

from io import StringIO
import json
from pathlib import Path
import unittest

from check_results import check_sweep
from replay_csv import HEADER, report

CAPTURE = Path(__file__).resolve().parents[1] / "examples" / "mixed_capture.csv"
PREFIX = ",".join(HEADER) + "\n"


class CaptureTests(unittest.TestCase):
    def test_example_summary_and_json(self):
        with CAPTURE.open(encoding="utf-8-sig", newline="") as stream:
            data = report(stream, 32)
        self.assertEqual(data, {
            "samples": 32, "max_gap_ms": 3, "invalid_rows": 2,
            "duplicates": 2, "conflicts": 1, "missing": 9,
            "short_filled": 5, "unresolved": 4, "max_gap": 4,
            "observed_J": 0.4776, "lower_J": 0.4776, "upper_J": 1.1526,
            "short_J": None, "all_J": 0.6816,
        })
        self.assertEqual(json.loads(json.dumps(data, allow_nan=False)), data)

    def test_gap_policy_and_trace(self):
        for limit, filled in [(0, 0), (1, 2), (3, 5), (4, 9)]:
            with self.subTest(limit=limit), CAPTURE.open(encoding="utf-8-sig") as stream:
                data = report(stream, 32, limit, trace=True)
                self.assertEqual(data["short_filled"], filled)
                self.assertEqual(data["short_W"].count(None), 9 - filled)
                self.assertEqual(data["power_W"].count(None), 9)
                self.assertEqual(data["all_J"], 0.6816)
                self.assertEqual(data["short_J"], 0.6816 if filled == 9 else None)
                self.assertEqual((data["lower_J"], data["upper_J"]), (0.4776, 1.1526))
                json.dumps(data, allow_nan=False)

    def test_numeric_input_and_missing_edges(self):
        stream = StringIO(PREFIX + "1,251,1.2e4,1000\r\n1,251,12000,1.00000000000000001\n"
                          "0,250,,10\n2,252,NaN,20\n2,252,1e999999,0\n")
        data = report(stream, 3, 100, trace=True)
        self.assertEqual(data["invalid_rows"], 4)
        self.assertEqual(data["all_W"], [None, 12, None])
        self.assertIsNone(data["all_J"])

    def test_malformed_files_fail_clearly(self):
        for text in ("", PREFIX.replace("seq8", "sequence"), PREFIX + "1,251,0\n",
                     PREFIX + "0,250,0,0,0\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                report(StringIO(text), 2)

    def test_invalid_size_or_limit(self):
        for n, limit in [(0, 3), (True, 3), (1, -1), (1, 0.1), (1, False)]:
            with self.subTest(n=n, limit=limit), self.assertRaises(ValueError):
                report(StringIO(PREFIX), n, limit)

    def test_out_of_range_sweep_position(self):
        with self.assertRaisesRegex(AssertionError, "Unexpected or duplicate gap"):
            check_sweep([{"gap_ms": "20", "start_ms": "981"}])


if __name__ == "__main__":
    unittest.main()
