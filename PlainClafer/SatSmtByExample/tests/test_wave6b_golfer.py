"""Unit tests for Wave 6B (Chapter 11 Social Golfer table generator, oracle, and strict decoder)."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.problems.golfer_table import decode_sgp_instance, verify_sgp_schedule  # noqa: E402
sys.path.insert(0, str(ROOT / "social-golfer"))
import generate_table as sgp_table_gen  # noqa: E402


class TestWave6BGolferTable(unittest.TestCase):
    def test_table_generator_parity(self):
        tdir = ROOT / "social-golfer/table"
        expected = sgp_table_gen.generate_table_files(ROOT / "social-golfer/table_schedules.json")
        self.assertEqual(len(expected), 102)
        for name, text in expected.items():
            path = tdir / name
            self.assertTrue(path.is_file(), f"Missing generated file {name}")
            self.assertEqual(path.read_text(), text, f"Generator drift in {name}")

    def test_all_44_table_schedules_valid_with_symmetry(self):
        data = json.loads((ROOT / "social-golfer/table_schedules.json").read_text())
        self.assertEqual(len(data), 53)
        wit = 0
        for case, info in data.items():
            self.assertTrue(info["symmetry"], f"{case} should satisfy native symmetry")
            if info["schedule"] is not None:
                verify_sgp_schedule(info["schedule"], info["groups"], info["players"], info["weeks"], True)
                wit += 1
        self.assertEqual(wit, 49)

    def test_algebraic_ag2_reproducibility(self):
        for case, q, weeks in sgp_table_gen.ALGEBRAIC_AG2_CASES:
            sched = sgp_table_gen.build_ag2_schedule(q, weeks)
            verify_sgp_schedule(sched, q, q, weeks, True)
            self.assertTrue(sgp_table_gen.check_symmetry_holds(sched))

    def test_oracle_rejects_bad_schedule(self):
        bad = [[[1, 2], [3, 4]], [[1, 2], [3, 4]]]
        with self.assertRaises(ValueError):
            verify_sgp_schedule(bad, 2, 2, 2, True)

    def test_strict_decoder_rejects_malformed(self):
        with self.assertRaises(ValueError):
            decode_sgp_instance({"elements": []}, 2, 2, 2, True)
        # Missing members or bad rank raises ValueError, not KeyError
        malformed = {
            "elements": [
                {"ident": "p1", "uid": "p1$1", "elements": []},
                {"ident": "p2", "uid": "p2$1", "elements": [{"ident": "rank", "value": 2}]},
                {"ident": "w1", "uid": "w1$1", "elements": []},
            ]
        }
        with self.assertRaises(ValueError):
            decode_sgp_instance(malformed, 1, 2, 1, True)


if __name__ == "__main__":
    unittest.main()
