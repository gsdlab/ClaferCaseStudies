"""Unit tests for Wave 6A (KMP restarts, MMIX MOR, 20x20 GoL still lifes, extra 1D CA)."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from harness.problems.wave6_extra import (
    decode_ca1d,
    decode_gol_still,
    decode_kmp_haystack,
    decode_word,
    kmp_restarts_ref,
)

STUDY = Path(__file__).resolve().parents[1]


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, STUDY / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestWave6A(unittest.TestCase):
    def test_generator_parity(self):
        for rel, nm in (
            ("verification/kmp/generate_restarts.py", "kmp_r_gen"),
            ("synthesis/mmix-mor/generate.py", "mor_gen"),
            ("cellular-automata/generate_extra.py", "ca_ex_gen"),
        ):
            mod = _load(rel, nm)
            folder = (STUDY / rel).parent
            for fname, expected in mod.generate_all().items():
                self.assertEqual((folder / fname).read_text(), expected, f"Drift in {folder.name}/{fname}")

    def test_kmp_restarts_oracle(self):
        mod = _load("verification/kmp/generate_restarts.py", "kmp_r_gen2")
        self.assertEqual(mod.kmp_restart_table("eel"), [-1, 0, 1, 0])
        self.assertEqual(mod.kmp_restart_table("cocos"), [-1, 0, 0, 1, 2, 0])
        self.assertTrue(kmp_restarts_ref("eex eel", "eel", [-1, 0, 1, 0]))
        self.assertFalse(kmp_restarts_ref("eeel", "eel", [-1, 0, 0, 0]))
        self.assertFalse(kmp_restarts_ref("cococos", "cocos", [-1, 0, 0, 1, 0, 0]))

    def test_decoders_reject_malformed(self):
        with self.assertRaises(ValueError):
            decode_kmp_haystack({"elements": []}, 5)
        with self.assertRaises(ValueError):
            decode_word({"elements": []}, "Mor64", "x_", 32)
        with self.assertRaises(ValueError):
            decode_gol_still({"elements": []}, 20, None)
        with self.assertRaises(ValueError):
            decode_ca1d({"elements": []}, 3, 15, 90, False, 0, False)


if __name__ == "__main__":
    unittest.main()
