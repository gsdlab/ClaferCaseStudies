"""Generator parity, oracle invariants, and malformed-evidence tests for Wave 2 (Chapter 22)."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.problems import other_extra


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class Wave2GeneratorParityTest(unittest.TestCase):
    def _assert_parity(self, gen_rel: str, base_dir: Path, mod_name: str):
        mod = _load(gen_rel, mod_name)
        generated = mod.models()
        self.assertGreater(len(generated), 0)
        for rel, expected in generated.items():
            target = base_dir / rel
            self.assertTrue(target.exists(), f"Missing generated file {target}")
            self.assertEqual(target.read_text(), expected, f"Stale generated file {target}")

    def test_mus_parity(self):
        self._assert_parity("mus/generate.py", ROOT / "mus", "mus_gen")

    def test_regex_sat_parity(self):
        self._assert_parity("regex-sat/generate.py", ROOT / "regex-sat", "regex_sat_gen")

    def test_mk85_tsort_parity(self):
        self._assert_parity("dependency-order/mk85_generate.py", ROOT / "dependency-order", "mk85_tsort_gen")

    def test_package_manager_parity(self):
        self._assert_parity("package-manager/generate.py", ROOT / "package-manager", "pkg_gen")

    def test_tiling_parity(self):
        self._assert_parity("tiling/generate.py", ROOT / "tiling", "tiling_gen")

    def test_jobshop_parity(self):
        self._assert_parity("job-shop/generate.py", ROOT / "job-shop", "jobshop_gen")


class Wave2OracleAndDecoderTest(unittest.TestCase):
    def test_tsort_count(self):
        self.assertEqual(len(other_extra.tsort_orders()), 150)

    def test_jobshop_validator_rejects_overlap_and_precedence(self):
        jobs = [[(0, 3), (1, 2)], [(0, 2), (1, 2)]]
        other_extra.verify_jobshop_schedule(jobs, {(0, 0): 0, (0, 1): 3, (1, 0): 3, (1, 1): 5}, 7)
        # Machine 0 overlap
        with self.assertRaises(ValueError):
            other_extra.verify_jobshop_schedule(jobs, {(0, 0): 0, (0, 1): 3, (1, 0): 2, (1, 1): 4}, 7)
        # Job precedence violation
        with self.assertRaises(ValueError):
            other_extra.verify_jobshop_schedule(jobs, {(0, 0): 2, (0, 1): 4, (1, 0): 0, (1, 1): 2}, 7)

    def test_tiling_validator_rejects_overlap_and_gap(self):
        board = ["**", "**"]
        tiles = [["*", "*"]]
        # Valid
        other_extra.verify_tiling(
            board, tiles, [(0, frozenset({(0, 0), (0, 1)})), (0, frozenset({(1, 0), (1, 1)}))], "x"
        )
        # Overlap
        with self.assertRaises(ValueError):
            other_extra.verify_tiling(
                board, tiles, [(0, frozenset({(0, 0), (0, 1)})), (0, frozenset({(0, 1), (1, 1)}))], "x"
            )
        # Uncovered cell
        with self.assertRaises(ValueError):
            other_extra.verify_tiling(board, tiles, [(0, frozenset({(0, 0), (0, 1)}))], "x")

    def test_decoder_rejects_malformed(self):
        with self.assertRaises(ValueError):
            other_extra.decode_mus_drops({"elements": []})
        with self.assertRaises(ValueError):
            other_extra.decode_jobshop({"elements": []}, [[(0, 1)]])


if __name__ == "__main__":
    unittest.main()
