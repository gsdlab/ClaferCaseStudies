"""Unit tests for Chapter 23 (Toy Solvers) generators, oracles, and strict decoders."""
from __future__ import annotations

import unittest

from solvers.generate import build_all
from harness.problems.solvers import (
    adder4_solutions,
    barrel_shifter_solutions,
    common_divisors,
    decode_adder4,
    decode_adder4_modular,
    decode_barrel_shifter,
    decode_binsearch_temporal,
    decode_factor8,
    decode_gcd,
    decode_popcnt4,
    decode_popsicles_step,
    factor_pairs,
    popcnt4_solutions,
)


def _elem(ident, value=None, elements=()):
    d = {"ident": ident}
    if value is not None:
        d["value"] = value
    if elements:
        d["elements"] = list(elements)
    return d


def _inst(prob_elems):
    return {"elements": [_elem("Problem", elements=prob_elems)]}


class ToySolversTest(unittest.TestCase):
    def test_generated_models_match_checked_in_files(self):
        files = build_all()
        self.assertEqual(len(files), 21)
        for path, content in files.items():
            self.assertTrue(path.exists(), f"Missing generated file: {path}")
            self.assertEqual(path.read_text(), content, f"Stale generated file: {path}")

    def test_reference_oracles(self):
        self.assertEqual(len(popcnt4_solutions()), 70)
        self.assertEqual(factor_pairs(221), {(13, 17)})
        self.assertEqual(factor_pairs(210), {(2, 105), (3, 70), (5, 42), (6, 35), (7, 30), (10, 21), (14, 15)})
        self.assertEqual(factor_pairs(251), set())
        self.assertEqual(len(adder4_solutions(4)), 16)
        self.assertEqual(common_divisors((861, 3969, 840)), {1, 3, 7, 21})
        self.assertEqual(barrel_shifter_solutions("shl"), {(0x02468ACF, 3)})
        self.assertEqual(barrel_shifter_solutions("shr"), set())

    def test_decoders_reject_corrupted_evidence(self):
        with self.assertRaises(ValueError):
            decode_popcnt4(_inst([_elem("x1"), _elem("x2"), _elem("x3")]), grouped=False)
        with self.assertRaises(ValueError):
            decode_factor8(_inst([_elem("a0"), _elem("b0")]), 221)
        with self.assertRaises(ValueError):
            decode_adder4(_inst([_elem("a0"), _elem("sum2")]))
        with self.assertRaises(ValueError):
            decode_adder4_modular({"elements": [_elem("adder", elements=[_elem("a0"), _elem("sum2")])]})
        with self.assertRaises(ValueError):
            decode_gcd(_inst([_elem("x", 1), _elem("y", 1), _elem("z", 1), _elem("gcd", 21)]))
        with self.assertRaises(ValueError):
            decode_barrel_shifter(_inst([_elem("b_hi")]), "shl", masked=True)
        with self.assertRaises(ValueError):
            decode_popsicles_step(_inst([_elem("a", 0), _elem("b", 1), _elem("c", 2), _elem("val", 12)]))
        with self.assertRaises(ValueError):
            decode_binsearch_temporal({"states": []})


if __name__ == "__main__":
    unittest.main()
