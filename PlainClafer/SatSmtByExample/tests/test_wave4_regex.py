"""Unit tests for Wave 4 (Chapter 6 Regular Expressions): generator parity, oracles, and strict decoders."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from harness.problems.regex_extra import (
    csv_az_ref,
    decode_bitstring,
    decode_config_tokens,
    decode_csv_word,
    ref_fsm_config,
    ref_naive_config,
)

STUDY = Path(__file__).resolve().parents[1]


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, STUDY / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestWave4Regex(unittest.TestCase):
    def test_generator_parity(self):
        mod = _load("regular-expressions/generate_extra.py", "regex_extra_gen")
        for fname, expected in mod.generate_all().items():
            self.assertEqual((STUDY / "regular-expressions" / fname).read_text(), expected,
                             f"Drift in regular-expressions/{fname}")

    def test_oracles(self):
        self.assertEqual(len(csv_az_ref(5)), 128)
        self.assertTrue(ref_fsm_config(("sp", "tab", "alpha", "eq", "digit", "sp")))
        self.assertFalse(ref_fsm_config(("sp", "alpha", "eq")))
        self.assertTrue(ref_naive_config(("sp", "alpha", "eq"), 1))
        self.assertFalse(ref_naive_config(("sp", "alpha", "eq"), 2))
        self.assertFalse(ref_naive_config(("tab", "alpha", "eq", "digit"), 2))
        self.assertTrue(ref_naive_config(("tab", "alpha", "eq", "digit"), 3))
        self.assertTrue(ref_naive_config(("alpha", "eq", "digit", "other"), 3))
        self.assertFalse(ref_naive_config(("alpha", "eq", "digit", "other"), 4))

    def test_decoders_reject_malformed(self):
        with self.assertRaises(ValueError):
            decode_bitstring({"elements": []}, "Div3", 8)
        with self.assertRaises(ValueError):
            decode_config_tokens({"elements": []}, 6)
        with self.assertRaises(ValueError):
            decode_csv_word({"elements": []}, 5)


if __name__ == "__main__":
    unittest.main()
