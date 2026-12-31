"""Unit tests for Chapter 16 (Toy Decompiler) generators, oracles, and strict decoders."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

from harness.problems.toy_decompiler import (
    align2grain16,
    decode_align2grain,
    decode_div_mult,
    decode_fahr,
    decode_rewrite_temporal,
    div_by_mult_64,
    fahr_to_celsius,
)

GEN_PATH = Path(__file__).resolve().parents[1] / "toy-decompiler/generate.py"
_SPEC = importlib.util.spec_from_file_location("toy_decompiler_generate", GEN_PATH)
assert _SPEC and _SPEC.loader
_GEN = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_GEN)


def _elem(ident, value=None, elements=()):
    d = {"ident": ident}
    if value is not None:
        d["value"] = value
    if elements:
        d["elements"] = list(elements)
    return d


def _inst(prob_elems):
    return {"elements": [_elem("Problem", elements=prob_elems)]}


class ToyDecompilerTest(unittest.TestCase):
    def test_generated_models_match_checked_in_files(self):
        files = _GEN.build_all()
        self.assertEqual(len(files), 33)
        for path, content in files.items():
            self.assertTrue(path.exists(), f"Missing generated file: {path}")
            self.assertEqual(path.read_text(), content, f"Stale generated file: {path}")

    def test_reference_oracles(self):
        self.assertEqual(fahr_to_celsius(212), (100, 0))
        self.assertEqual(fahr_to_celsius(32), (0, 0))
        self.assertEqual(fahr_to_celsius(98), (36, 6))
        self.assertEqual(align2grain16(100, 16), 112)
        self.assertEqual(align2grain16(112, 16), 112)
        for k in range(8):
            g = 1 << k
            for i in (0, 1, g - 1, g, g + 1, 1000):
                r = align2grain16(i, g)
                self.assertGreaterEqual(r, i)
                self.assertLess(r, i + g)
                self.assertEqual(r % g, 0)
        probes = [0, 1, 9, 10, 16, 17, 1233, 1234, (1 << 63) + 77, (1 << 64) - 1]
        for x in probes:
            self.assertEqual(div_by_mult_64(x, 0xCCCCCCCCCCCCCCCD, 67), x // 10)
            self.assertEqual(div_by_mult_64(x, 0xF0F0F0F0F0F0F0F1, 68), x // 17)
            self.assertEqual(div_by_mult_64(x, 0x6A37991A23AEAD6F, 73), x // 1234)
        # magic - 1 fails at x == divisor
        self.assertNotEqual(div_by_mult_64(10, 0xCCCCCCCCCCCCCCCC, 67), 1)
        self.assertNotEqual(div_by_mult_64(17, 0xF0F0F0F0F0F0F0F0, 68), 1)

    def test_decoders_reject_corrupted_evidence(self):
        with self.assertRaises(ValueError):
            decode_fahr(_inst([_elem("arg1", 212), _elem("rax", 99), _elem("rdx", 0)]))
        with self.assertRaises(ValueError):
            decode_div_mult(
                _inst([_elem("x", 100), _elem("q_div", 10), _elem("q_mul", 9), _elem("r_mul", 0)]),
                10, 0xCCCCCCCCCCCCCCCD, 67,
            )
        with self.assertRaises(ValueError):
            decode_rewrite_temporal({"states": []})
        with self.assertRaises(ValueError):
            decode_align2grain(_inst([_elem("shift", elements=[])]))


if __name__ == "__main__":
    unittest.main()
