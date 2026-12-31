"""Unit tests for Wave 6C (SSBE 18.8 calc general parser, 18.6 LZSS faults, 18.7 strtodx conversion, 12.2.3 order-6 MOLS)."""
from __future__ import annotations

from fractions import Fraction
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.problems.wave6c_extra import (  # noqa: E402
    decode_calc_general,
    decode_latin_pair6,
    decode_lzss_fault,
    decode_strtodx_double,
    decode_strtodx_real,
    eval_calc_4byte,
    eval_strtodx_double,
    eval_strtodx_real,
    simulate_lzss_faults,
)
sys.path.insert(0, str(ROOT / "calculator"))
import generate_general as calc_gen  # noqa: E402
sys.path.insert(0, str(ROOT / "lzss"))
import generate_memory_errors as lzss_err_gen  # noqa: E402
sys.path.insert(0, str(ROOT / "strtodx"))
import generate_conversion as strtodx_conv_gen  # noqa: E402
sys.path.insert(0, str(ROOT / "orthogonal-latin"))
import generate_order6 as mols6_gen  # noqa: E402


class TestWave6C(unittest.TestCase):
    def test_generator_parity(self):
        for subdir, mod in [
            ("calculator", calc_gen),
            ("lzss", lzss_err_gen),
            ("strtodx", strtodx_conv_gen),
            ("orthogonal-latin", mols6_gen),
        ]:
            for name, text in mod.generated().items():
                path = ROOT / subdir / name
                self.assertTrue(path.is_file(), f"Missing {subdir}/{name}")
                self.assertEqual(path.read_text(), text, f"Generator drift in {subdir}/{name}")

    def test_calc_oracle_edge_cases(self):
        self.assertEqual(eval_calc_4byte(45, 49, 50)["value"], -12)
        self.assertEqual(eval_calc_4byte(40, 55, 41)["value"], 7)
        self.assertTrue(eval_calc_4byte(53, 126, 0)["trailingJunk"])
        self.assertEqual(eval_calc_4byte(49, 94, 50)["outcome"], "caretLoop")
        self.assertEqual(eval_calc_4byte(40, 55, 0)["outcome"], "missingRightParen")
        self.assertEqual(eval_calc_4byte(-2, 0, 0)["outcome"], "isdigitUB")
        self.assertEqual(eval_calc_4byte(-1, 0, 0)["outcome"], "exitBadChar")
        self.assertEqual(eval_calc_4byte(53, 41, -128)["outcome"], "returned")
        self.assertEqual(eval_calc_4byte(45, 45, 53)["outcome"], "exitUnexpectedToken")

    def test_lzss_fault_oracle(self):
        self.assertEqual(simulate_lzss_faults(bytes([0x04, 0x00, 0x0f, 0x00, 0x02, 0x41] + [0] * 9))[0], 1)
        self.assertEqual(simulate_lzss_faults(bytes([0x00, 0x00, 0x0f, 0x00, 0x0f] + [0] * 10))[0], 2)
        self.assertEqual(simulate_lzss_faults(bytes([0x00, 0xee, 0xf0] + [0] * 12))[0], 3)
        self.assertEqual(simulate_lzss_faults(bytes.fromhex("ff42756666616c6f200962eff4eef4")), (0, 23))

    def test_strtodx_oracles(self):
        r1 = eval_strtodx_real(b"4.2d1\x00\x00")
        self.assertTrue(r1["usedNonStdExpMark"])
        self.assertEqual(r1["val"], Fraction(42))
        self.assertEqual(r1["intReturn"], 42)
        r2 = eval_strtodx_real(b"-3.9\x00\x00\x00")
        self.assertEqual(r2["val"], Fraction(-39, 10))
        self.assertEqual(r2["intReturn"], -3)
        r3 = eval_strtodx_real(b"1e10\x00\x00\x00")
        self.assertTrue(r3["int32OverflowUB"])
        self.assertIsNone(r3["intReturn"])
        self.assertEqual(eval_strtodx_double(b"3l-1\x00\x00\x00"), 0.3)

    def test_strict_decoders_reject_malformed(self):
        for fn in (decode_calc_general, decode_lzss_fault, decode_strtodx_real,
                   decode_strtodx_double, decode_latin_pair6):
            with self.assertRaises(ValueError):
                fn({"elements": []})


if __name__ == "__main__":
    unittest.main()
