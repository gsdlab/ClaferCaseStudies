"""Unit tests for Wave 5 (Ch 9.1.1 Europe map MaxSMT, Ch 10.1.1 popsicles SMT-LIB, Ch 12.2.4 3-MOLS)."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from harness.problems.wave5_extra import decode_europe_coloring, decode_mols3

STUDY = Path(__file__).resolve().parents[1]


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, STUDY / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestWave5(unittest.TestCase):
    def test_map_coloring_parity(self):
        mod = _load("map-coloring/generate.py", "map_gen_test")
        for fname, expected in mod.generate_all().items():
            self.assertEqual((STUDY / "map-coloring" / fname).read_text(), expected)

    def test_mols3_parity(self):
        mod = _load("orthogonal-latin/generate_mols3.py", "mols3_gen_test")
        for fname, expected in mod.generate_all().items():
            self.assertEqual((STUDY / "orthogonal-latin" / fname).read_text(), expected)

    def test_decoders_reject_malformed(self):
        mod = _load("map-coloring/generate.py", "map_gen_test2")
        with self.assertRaises(ValueError):
            decode_europe_coloring({"elements": []}, mod.BORDERS)
        with self.assertRaises(ValueError):
            decode_mols3({"elements": []}, 4)


if __name__ == "__main__":
    unittest.main()
