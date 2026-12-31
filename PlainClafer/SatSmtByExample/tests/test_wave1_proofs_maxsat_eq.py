"""Generator parity, oracle invariants, and malformed-evidence tests for Wave 1 (Ch. 4, 14, 3)."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.problems import equations_extra, maxsat_extra, proofs


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class Wave1GeneratorParityTest(unittest.TestCase):
    def _assert_parity(self, gen_rel: str, base_dir: Path, mod_name: str):
        mod = _load(gen_rel, mod_name)
        generated = mod.models()
        self.assertGreater(len(generated), 0)
        for rel, expected in generated.items():
            target = base_dir / rel
            self.assertTrue(target.exists(), f"Missing generated file {target}")
            self.assertEqual(target.read_text(), expected, f"Stale generated file {target}")

    def test_proofs_parity(self):
        self._assert_parity("proofs/generate.py", ROOT / "proofs", "proofs_gen")

    def test_gcd_lcm_parity(self):
        self._assert_parity("gcd-lcm/generate.py", ROOT / "gcd-lcm", "gcd_lcm_gen")

    def test_fanout_parity(self):
        self._assert_parity("circuit-tests/fanout_generate.py", ROOT / "circuit-tests", "fanout_gen")

    def test_modinv_parity(self):
        self._assert_parity("modinv/generate.py", ROOT / "modinv", "modinv_gen")

    def test_spreadsheet_parity(self):
        self._assert_parity("spreadsheet/generate.py", ROOT / "spreadsheet", "spreadsheet_gen")

    def test_taocp_ex15_parity(self):
        self._assert_parity("taocp-ex15/generate.py", ROOT / "taocp-ex15", "taocp_ex15_gen")

    def test_leading32_parity(self):
        self._assert_parity("de-bruijn/leading32_generate.py", ROOT / "de-bruijn", "leading32_gen")

    def test_knuth114a_parity(self):
        self._assert_parity("minesweeper/knuth114a_generate.py", ROOT / "minesweeper", "knuth114a_gen")

    def test_blackbox_parity(self):
        self._assert_parity("tomography/blackbox_generate.py", ROOT / "tomography", "blackbox_gen")

    def test_klee_paths_parity(self):
        self._assert_parity("school-equations/klee_paths_generate.py", ROOT / "school-equations", "klee_paths_gen")


class Wave1OracleAndDecoderTest(unittest.TestCase):
    def test_proofs_oracles(self):
        self.assertEqual(proofs.bitrev64_ref(0x0123456789ABCDEF), 0xF7B3D591E6A2C480)
        self.assertEqual(proofs.abs32_ref((-42) & 0xFFFFFFFF), 42)
        self.assertEqual(proofs.abs32_ref(0x80000000), 0x80000000)
        self.assertTrue(proofs.haszero32_ref(0x12003456))
        self.assertFalse(proofs.haszero32_ref(0x12345678))
        self.assertEqual(proofs.bvashr32_ref(0x80000010, 4), 0xF8000001)
        self.assertEqual(proofs.bvashr32_ref(0x80000010, 32), 0xFFFFFFFF)

    def test_proofs_decoder_rejects_malformed(self):
        with self.assertRaises(ValueError):
            proofs.decode_ite({"elements": []})
        # Contradictory out1 != out2
        bad_ite = {
            "elements": [
                {"ident": "ite", "elements": [{"ident": "out1"}]}
            ]
        }
        with self.assertRaises(ValueError):
            proofs.decode_ite(bad_ite)

    def test_maxsat_extra_oracles_and_malformed(self):
        mod = _load("circuit-tests/fanout_generate.py", "fanout_gen_t")
        det, undet = mod.fanout_fault_detectors()
        self.assertEqual(undet, [("s->q", 1)])
        self.assertEqual(len(det), 99)
        with self.assertRaises(ValueError):
            maxsat_extra.check_fanout_suite(frozenset({0, 1, 2}), ROOT)
        with self.assertRaises(ValueError):
            maxsat_extra.decode_gcd_pair(
                {"elements": [{"ident": "Problem", "elements": [
                    {"ident": "x", "value": 7}, {"ident": "y", "value": 3}, {"ident": "g", "value": 2},
                ]}]},
                14,
                8,
            )
        with self.assertRaises(ValueError):
            maxsat_extra.decode_lcm_pair(
                {"elements": [{"ident": "Problem", "elements": [
                    {"ident": "x", "value": 2}, {"ident": "y", "value": 2}, {"ident": "lcm", "value": 10},
                ]}]},
                4,
                6,
            )

    def test_equations_extra_oracles_and_malformed(self):
        self.assertEqual(len(equations_extra.taocp_ex15_solutions()), 128)
        self.assertEqual(equations_extra.chekhov_cloth_ref(), (63, 75))
        self.assertEqual(len(equations_extra.knuth114a_solutions(ROOT, [])), 28)
        self.assertEqual(len(equations_extra.knuth114a_solutions(ROOT, [(7, 23, 5), (7, 25, 5)])), 8)
        self.assertEqual(
            equations_extra.knuth114a_solutions(ROOT, [(7, 23, 5), (7, 25, 5), (4, 24, 2), (5, 24, 2)]),
            {frozenset({(2, 23), (6, 24), (7, 24)})},
        )
        bb = _load("tomography/blackbox_generate.py", "bb_t")
        self.assertEqual(bb.trace_ray(4, {(1, 1), (1, 3)}, "T", 2), ("R", -1))
        self.assertEqual(bb.trace_ray(4, {(1, 1), (1, 3)}, "T", 1), ("H", -1))
        self.assertEqual(bb.trace_ray(4, {(1, 1), (1, 3)}, "T", 0), ("L", 0))
        with self.assertRaises(ValueError):
            equations_extra.decode_sheet({"elements": [{"ident": "Sheet", "elements": []}]}, ["A0"])
        with self.assertRaises(ValueError):
            equations_extra.decode_blackbox_temporal({"states": []})


if __name__ == "__main__":
    unittest.main()
