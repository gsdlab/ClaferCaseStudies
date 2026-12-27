"""Unit tests for Chapter 5 (Verification) generators, oracles, and strict decoders."""
from __future__ import annotations

import itertools
import unittest

from verification.generate import build_all
from harness.problems.verification import (
    INT32_MAX,
    INT32_MIN,
    decode_add_overflow,
    decode_bm_cat,
    decode_dietz,
    decode_kmp,
    decode_mean_overflow,
    dietz_mean32,
    hakmem169_32,
    popcount64a,
    popcount64b,
    popcount64c,
    popcount64_table,
    search_brute,
    search_cat_bm,
    search_cat_brute,
    search_cocos_dfa,
    search_eel_dfa,
    search_ok_dfa,
    trunc_div2,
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


class VerificationTest(unittest.TestCase):
    def test_generated_models_match_checked_in_files(self):
        files = build_all()
        self.assertGreaterEqual(len(files), 55)
        for path, content in files.items():
            self.assertTrue(path.exists(), f"Missing generated file: {path}")
            self.assertEqual(path.read_text(), content, f"Stale generated file: {path}")

    def test_dietz_floor_vs_truncating_sdiv(self):
        pairs = [
            (0, 0), (1, INT32_MAX), (INT32_MAX, INT32_MAX),
            (INT32_MIN, INT32_MIN), (INT32_MIN, INT32_MAX),
            (-1, -2), (-3, -4), (-1, 0), (5, -2),
        ]
        for a, b in pairs:
            self.assertEqual(dietz_mean32(a, b), (a + b) // 2)
        self.assertEqual(dietz_mean32(-1, -2), -2)
        self.assertEqual(trunc_div2(-1 + -2), -1)

    def test_popcount_oracles_agree_exhaustively_on_12bit_and_64bit_probes(self):
        for x in range(1 << 12):
            ref = bin(x).count("1")
            self.assertEqual(popcount64a(x), ref)
            self.assertEqual(popcount64b(x), ref)
            self.assertEqual(popcount64c(x), ref)
            self.assertEqual(popcount64_table(x), ref)
            self.assertEqual(hakmem169_32(x), ref)
        for x in (0, 1, (1 << 64) - 1, 0x123456789ABCDEF0, 0xFEDCBA9876543210, 0x8000000000000001):
            ref = bin(x).count("1")
            self.assertEqual(popcount64a(x), ref)
            self.assertEqual(popcount64b(x), ref)
            self.assertEqual(popcount64c(x), ref)
            self.assertEqual(popcount64_table(x), ref)
        self.assertEqual(hakmem169_32(0xFFFFFFFF), 32)

    def test_kmp_and_boyer_moore_exhaustive_small_strings(self):
        eel_fails = []
        for tup in itertools.product(("e", "l", "_"), repeat=4):
            s = "".join(tup)
            br = search_brute(s, "eel")
            self.assertEqual(search_eel_dfa(s, True), br)
            if search_eel_dfa(s, False) != br:
                eel_fails.append(s)
        self.assertEqual(eel_fails, ["eeel"])

        for tup in itertools.product(("o", "k", "_"), repeat=6):
            s = "".join(tup)
            self.assertEqual(search_ok_dfa(s), search_brute(s, "ok"))

        self.assertEqual(
            ["".join(t) for t in itertools.product(("c", "o", "s", "_"), repeat=6)
             if search_cocos_dfa("".join(t), "naive") != search_brute("".join(t), "cocos")],
            ["ccocos"],
        )
        self.assertEqual(
            ["".join(t) for t in itertools.product(("c", "o", "s", "_"), repeat=6)
             if search_cocos_dfa("".join(t), "fix1") != search_brute("".join(t), "cocos")],
            [],
        )
        self.assertEqual(
            ["".join(t) for t in itertools.product(("c", "o", "s", "_"), repeat=7)
             if search_cocos_dfa("".join(t), "fix1") != search_brute("".join(t), "cocos")],
            ["cococos"],
        )
        self.assertEqual(
            ["".join(t) for t in itertools.product(("c", "o", "s", "_"), repeat=7)
             if search_cocos_dfa("".join(t), "fix2") != search_brute("".join(t), "cocos")],
            [],
        )
        self.assertEqual(search_cocos_dfa("coccocos", "fix2"), 8)
        self.assertEqual(search_cocos_dfa("coccocos", "fixed"), 3)

        bug_hits = 0
        for tup in itertools.product(("c", "a", "t", "_"), repeat=7):
            s = "".join(tup)
            br, _ = search_cat_brute(s)
            self.assertEqual(search_cat_bm(s, "v1")[0], br)
            self.assertEqual(search_cat_bm(s, "v2")[0], br)
            if search_cat_bm(s, "buggy-skip-a")[0] != br:
                bug_hits += 1
        self.assertGreater(bug_hits, 0)
        self.assertEqual(search_cat_brute("cacat"), (2, 7))
        self.assertEqual(search_cat_bm("cacat", "v1"), (2, 5))
        self.assertEqual(search_cat_bm("cacat", "v2"), (2, 4))

    def test_decoders_reject_corrupted_evidence(self):
        bad_add = _inst([
            _elem("a32", 1), _elem("b32", INT32_MAX),
            _elem("out32", 0), _elem("out64", 1 << 31),
        ])
        with self.assertRaises(ValueError):
            decode_add_overflow(bad_add)

        bad_mean = _inst([
            _elem("a32", 1), _elem("b32", INT32_MAX),
            _elem("out32", 0), _elem("out64", 1 << 30),
        ])
        with self.assertRaises(ValueError):
            decode_mean_overflow(bad_mean)

        bv32 = lambda v: {"type": "bv", "width": 32, "hex": f"0x{v & 0xFFFFFFFF:08x}", "unsigned": str(v & 0xFFFFFFFF)}
        bad_dietz = _inst([
            _elem("a", bv32(1)), _elem("b", bv32(1)),
            _elem("d", bv32(0)), _elem("fl", bv32(1)), _elem("tr", bv32(1)),
        ])
        with self.assertRaises(ValueError):
            decode_dietz(bad_dietz)

        bad_kmp = _inst([
            _elem("s0", elements=[_elem("e")]),
            _elem("s1", elements=[_elem("e")]),
            _elem("s2", elements=[_elem("e")]),
            _elem("s3", elements=[_elem("l")]),
            _elem("bruteRet", 0),
            _elem("dfaRet", 4),
        ])
        with self.assertRaises(ValueError):
            decode_kmp(bad_kmp, 4, ("e", "l"), "eel")

        bad_bm = _inst([
            _elem("s0", elements=[_elem("c")]),
            _elem("s1", elements=[_elem("a")]),
            _elem("s2", elements=[_elem("c")]),
            _elem("s3", elements=[_elem("a")]),
            _elem("s4", elements=[_elem("t")]),
            _elem("bruteRet", 2),
            _elem("bruteReads", 7),
            _elem("bmRet", 2),
            _elem("bmReads", 99),
        ])
        with self.assertRaises(ValueError):
            decode_bm_cat(bad_bm, 5, "v2")


if __name__ == "__main__":
    unittest.main()
