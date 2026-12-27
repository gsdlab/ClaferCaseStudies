"""Unit tests for Wave 3 (Chapter 8 puzzles): generator parity, independent oracles, and strict decoders."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from harness.problems.puzzles_extra import (
    INKALA_UNIQUE,
    KILLER_UNIQUE,
    ZEBRA_UNIQUE,
    decode_mk85_ops,
    decode_numberlink,
    decode_numberlink_closure,
    decode_pipe_8x16,
    decode_queens_bool,
    decode_queens_int,
    decode_rubik_moves,
    decode_rubik_temporal_moves,
    decode_sudoku_bool,
    decode_sudoku_grid,
    decode_zebra_houses,
    decode_zebra_int,
    decode_zebra_onehot,
    mk85_tree1_solutions,
    queens_all_92,
    queens_fundamental_12,
    verify_sudoku_grid,
    verify_zebra,
)

STUDY = Path(__file__).resolve().parents[1]


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, STUDY / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestWave3GeneratorParity(unittest.TestCase):
    def test_sudoku_variants_parity(self):
        mod = _load("sudoku/generate_variants.py", "sudoku_var_gen")
        for fname, expected in mod.generate_all().items():
            self.assertEqual((STUDY / "sudoku" / fname).read_text(), expected, f"Drift in sudoku/{fname}")

    def test_pipe_parity(self):
        mod = _load("pipe/generate.py", "pipe_gen_test")
        for fname, expected in mod.generate_all().items():
            self.assertEqual((STUDY / "pipe" / fname).read_text(), expected, f"Drift in pipe/{fname}")

    def test_queens_variants_parity(self):
        mod = _load("queens/generate_variants.py", "queens_var_gen")
        for fname, expected in mod.generate_all().items():
            self.assertEqual((STUDY / "queens" / fname).read_text(), expected, f"Drift in queens/{fname}")

    def test_rubik_parity(self):
        mod = _load("rubik/generate.py", "rubik_gen_test")
        for fname, expected in mod.generate_all().items():
            self.assertEqual((STUDY / "rubik" / fname).read_text(), expected, f"Drift in rubik/{fname}")

    def test_numberlink_parity(self):
        mod = _load("numberlink/generate.py", "nl_gen_test")
        for fname, expected in mod.generate_all().items():
            self.assertEqual((STUDY / "numberlink" / fname).read_text(), expected, f"Drift in numberlink/{fname}")

    def test_mk85_parity(self):
        mod = _load("missing-operators/generate_mk85.py", "mk85_gen_test")
        for fname, expected in mod.generate_all().items():
            self.assertEqual((STUDY / "missing-operators" / fname).read_text(), expected, f"Drift in missing-operators/{fname}")


class TestWave3OraclesAndStrictDecoders(unittest.TestCase):
    def test_reference_oracles(self):
        verify_sudoku_grid(INKALA_UNIQUE)
        verify_sudoku_grid(KILLER_UNIQUE)
        verify_zebra(ZEBRA_UNIQUE, True)
        self.assertEqual(len(queens_all_92()), 92)
        self.assertEqual(len(queens_fundamental_12()), 12)
        self.assertEqual(len(mk85_tree1_solutions(13, None)), 4)
        self.assertEqual(mk85_tree1_solutions(13, None), mk85_tree1_solutions(13, 256))
        self.assertEqual(len(mk85_tree1_solutions(52, None)), 0)
        self.assertEqual(len(mk85_tree1_solutions(52, 256)), 2)

    def test_sudoku_decoders_reject_malformed(self):
        with self.assertRaises(ValueError):
            decode_sudoku_grid({"elements": []})
        with self.assertRaises(ValueError):
            decode_sudoku_bool({"elements": [{"ident": "Board", "elements": []}]})
        bad_grid = tuple((1,) * 9 for _ in range(9))
        with self.assertRaises(ValueError):
            verify_sudoku_grid(bad_grid)

    def test_zebra_decoders_reject_malformed(self):
        with self.assertRaises(ValueError):
            decode_zebra_int({"elements": []})
        with self.assertRaises(ValueError):
            decode_zebra_houses({"elements": [{"ident": "Street", "elements": []}]})
        with self.assertRaises(ValueError):
            decode_zebra_onehot({"elements": [{"ident": "ZebraSAT", "elements": []}]})
        bad_z = dict(ZEBRA_UNIQUE)
        bad_z["Norwegian"] = 2
        with self.assertRaises(ValueError):
            verify_zebra(bad_z, True)

    def test_queens_rubik_pipe_numberlink_mk85_decoders_reject_malformed(self):
        with self.assertRaises(ValueError):
            decode_queens_bool({"elements": [{"ident": "Board", "elements": []}]}, "Board")
        with self.assertRaises(ValueError):
            decode_queens_int({"elements": []})
        with self.assertRaises(ValueError):
            decode_rubik_moves({"elements": [{"ident": "PocketCube", "elements": []}]}, "PocketCube", 4)
        with self.assertRaises(ValueError):
            decode_rubik_temporal_moves({"states": []}, "Cube", 4)
        with self.assertRaises(ValueError):
            decode_mk85_ops({"elements": [{"ident": "Expr7Z", "elements": []}]}, "Expr7Z")
        with self.assertRaises(ValueError):
            decode_numberlink({"elements": []}, "Numberlink", ["1 1"], False)
        with self.assertRaises(ValueError):
            decode_numberlink_closure({"elements": []})
        pipe_mod = _load("pipe/generate.py", "pipe_gen_test2")
        with self.assertRaises(ValueError):
            decode_pipe_8x16({"elements": [{"ident": "Pipe8x16", "elements": []}]},
                             pipe_mod.CELLS_8X16, pipe_mod.ORIENTATIONS)


if __name__ == "__main__":
    unittest.main()
