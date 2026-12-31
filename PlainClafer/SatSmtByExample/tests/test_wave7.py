"""Unit tests for Wave 7 (generator parity, independent oracles, and strict malformed-evidence decoding)."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.problems.wave7_extra import (  # noqa: E402
    HASH_EXPECTED_16,
    HASH_TARGET,
    ROCKEY_PAIRS_3,
    decode_ascii_prog,
    decode_factor,
    decode_megahash_state,
    decode_rockey_program,
    decode_simple_hash,
    decode_surd,
    eval_ascii_prog,
    eval_megahash,
    eval_rockey_program,
    eval_simple_hash64,
    expected_factor_pairs,
    surd_solutions,
    verify_ascii_universal,
)


def _load_mod(tag: str, rel: str):
    spec = importlib.util.spec_from_file_location(tag, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestWave7(unittest.TestCase):
    def test_generator_parity(self):
        gens = [
            ("surd", "surd/generate.py"),
            ("regex-sat", "regex-sat/generate_factor.py"),
            ("synthesis/rockey", "synthesis/rockey/generate.py"),
            ("synthesis/ascii-load", "synthesis/ascii-load/generate.py"),
            ("crypto/megahash", "crypto/megahash/generate.py"),
            ("crypto/simple-hash", "crypto/simple-hash/generate.py"),
            ("transversal-mates", "transversal-mates/generate_wave7.py"),
        ]
        for idx, (subdir, rel) in enumerate(gens):
            mod = _load_mod(f"_w7_gen_{idx}", rel)
            for name, text in mod.generated().items():
                path = ROOT / subdir / name
                self.assertTrue(path.is_file(), f"Missing {subdir}/{name}")
                self.assertEqual(path.read_text(), text, f"Generator drift in {subdir}/{name}")

    def test_oracles(self):
        self.assertEqual(surd_solutions(19487171), {(11, 7)})
        self.assertEqual(surd_solutions(19487172), set())
        self.assertEqual(expected_factor_pairs(15), {(3, 5), (5, 3)})
        self.assertEqual(expected_factor_pairs(17), set())
        self.assertEqual(expected_factor_pairs(91), {(7, 13), (13, 7)})
        prog3 = [(1, 3, 0, False, 3, 0), (2, 0, 3, False, 3, 0), (3, 0, 2, False, 0, 0)]
        for inp, exp in ROCKEY_PAIRS_3:
            self.assertEqual(eval_rockey_program(prog3, inp), exp)
        verify_ascii_universal([("AND", 0x30303030), ("AND", 0x41414141)], 0x00000000, True)
        with self.assertRaises(ValueError):
            verify_ascii_universal(
                [("XOR", 0x43685575), ("SUB", 0x6C747A6F), ("XOR", 0x59525541), ("AND", 0x65755454),
                 ("XOR", 0x57416643), ("AND", 0x76767757), ("SUB", 0x556F7547), ("AND", 0x42424242)],
                0x00000000,
                True,
            )
        self.assertEqual(eval_megahash((0x11223344, 0x55667788, 0x99AABBCC, 0xDDEEFF00)),
                         eval_megahash((0x222222AA, 0x22222222, 0x88, 0x0)))
        for x in HASH_EXPECTED_16:
            self.assertEqual(eval_simple_hash64(x), HASH_TARGET)
        self.assertEqual(eval_ascii_prog([("AND", 0x48273048), ("AND", 0x31504325), ("XOR", 0x61212251), ("SUB", 0x55733244)], 0xDEADBEEF), 0x0BADF00D)

    def test_strict_decoders_reject_malformed(self):
        empty = {"elements": []}
        with self.assertRaises(ValueError):
            decode_surd(empty)
        with self.assertRaises(ValueError):
            decode_factor(empty)
        with self.assertRaises(ValueError):
            decode_rockey_program(empty, 3)
        with self.assertRaises(ValueError):
            decode_ascii_prog(empty, 4)
        with self.assertRaises(ValueError):
            decode_megahash_state(empty, "r0")
        with self.assertRaises(ValueError):
            decode_simple_hash(empty)


if __name__ == "__main__":
    unittest.main()
