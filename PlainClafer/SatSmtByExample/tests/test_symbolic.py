"""Unit tests for Chapter 17 (Symbolic Execution) generators, oracles, and decoders."""
from __future__ import annotations

import itertools
import unittest

from symbolic.generate import build_all
from harness.problems.symbolic import (
    bswap32,
    crc32_sym_1byte,
    decode_div_by_zero,
    decode_lcg_seed,
    decode_merge_sort_6,
    decode_tgif,
    decode_xor_swap_static,
    decode_xor_swap_temporal,
    div_by_zero_bounded_solutions,
    lcg_outputs,
    merge_sort_stable_6,
    tgif_classify,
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


class SymbolicExecTest(unittest.TestCase):
    def test_generated_models_match_checked_in_files(self):
        files = build_all()
        self.assertEqual(len(files), 38)
        for path, content in files.items():
            self.assertTrue(path.exists(), f"Missing generated file: {path}")
            self.assertEqual(path.read_text(), content, f"Stale generated file: {path}")

    def test_reference_oracles(self):
        self.assertEqual(bswap32(0x12345678), 0x78563412)
        self.assertEqual(bswap32(bswap32(0xDEADBEEF)), 0xDEADBEEF)
        self.assertEqual(lcg_outputs(11223344, 4), [4583, 16304, 14440, 32315])
        self.assertEqual(lcg_outputs(11223344 ^ (1 << 31), 4), [4583, 16304, 14440, 32315])
        self.assertEqual(lcg_outputs(1874369009, 3), [4583, 16304, 24642])
        self.assertEqual(tgif_classify(0), (0, 4, 0, "notFriday"))
        self.assertEqual(tgif_classify(86400), (1, 5, 0, "fridayEarly"))
        self.assertEqual(tgif_classify(151200), (1, 5, 18, "partyTime"))
        self.assertEqual(tgif_classify(154799)[3], "partyTime")
        self.assertEqual(tgif_classify(159744)[3], "partyTime")
        self.assertEqual(tgif_classify(165600)[3], "partyTime")
        self.assertEqual(tgif_classify(2977521920)[1], 5)
        self.assertEqual(tgif_classify(3359753856)[1], 5)
        self.assertEqual(len(div_by_zero_bounded_solutions()), 9)
        self.assertIn((0, 3), div_by_zero_bounded_solutions())
        # CRC32 linearity over all 256 1-byte inputs
        base = crc32_sym_1byte(0)
        basis = [crc32_sym_1byte(1 << b) ^ base for b in range(8)]
        for x in range(256):
            lin = base
            for b in range(8):
                if (x >> b) & 1:
                    lin ^= basis[b]
            self.assertEqual(crc32_sym_1byte(x), lin)
        # Merge sort stability on ties
        for tup in itertools.product((0, 1, 2), repeat=6):
            out = merge_sort_stable_6(list(tup))
            for i in range(5):
                self.assertLessEqual(out[i][0], out[i + 1][0])
                if out[i][0] == out[i + 1][0]:
                    self.assertLess(out[i][1], out[i + 1][1])

    def test_decoders_reject_corrupted_evidence(self):
        with self.assertRaises(ValueError):
            decode_xor_swap_static(_inst([_elem("x0"), _elem("nx0")]))
        with self.assertRaises(ValueError):
            decode_xor_swap_temporal({"states": []})
        with self.assertRaises(ValueError):
            decode_lcg_seed(_inst([]), [4583, 16304])
        with self.assertRaises(ValueError):
            decode_tgif(_inst([_elem("ts", 86400), _elem("dayno", 1), _elem("wday", 4)]), False)
        with self.assertRaises(ValueError):
            decode_div_by_zero(_inst([_elem("y", 1), _elem("z", 3)]))
        with self.assertRaises(ValueError):
            decode_merge_sort_6(_inst(
                [_elem(f"a{i}", i) for i in range(6)]
                + [_elem(f"ov{t}", 5 - t) for t in range(6)]
                + [_elem(f"oid{t}", 5 - t) for t in range(6)]
            ))


if __name__ == "__main__":
    unittest.main()
