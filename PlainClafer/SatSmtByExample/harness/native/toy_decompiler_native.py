"""Native source replay for Chapter 16 (Toy Decompiler)."""
from __future__ import annotations

import hashlib
from pathlib import Path
from harness.common import require


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_toy_decompiler(path: Path) -> dict:
    """Verify Toy Decompiler's exported .smt equivalence files directly in Z3, isolating the 64-bit shift bug."""
    import z3

    tests_dir = path.parent / "tests"
    require(path.exists() and tests_dir.is_dir(), "Missing toy_decompiler/files/td.py or tests/")

    valid_smts = [
        "AND_by_shifts2.s.smt",
        "De_Morgan1.s.smt",
        "De_Morgan2.s.smt",
        "XOR1.s.smt",
        "add2.s.smt",
        "add_by_not_neg.s.smt",
        "align2grain.s.smt",
        "fahr_to_celsius.s.smt",
        "fahr_to_celsius_obf2.s.smt",
        "mul31_GCC.s.smt",
        "t5_obf.s.smt",
        "t7_obf.s.smt",
        "t9_obf.s.smt",
        "t10_obf.s.smt",
        "t11_obf.s.smt",
    ]
    checked = 0
    for name in valid_smts:
        smt_path = tests_dir / name
        require(smt_path.exists(), f"Missing {name}")
        sv = z3.Solver()
        sv.add(z3.parse_smt2_file(str(smt_path)))
        # Notice td.py wraps equivalence in (assert (forall (...) (= lhs rhs))), so sat == valid!
        require(sv.check() == z3.sat, f"Native {name} did not prove valid (sat)")
        checked += 1

    # Confirm the 64-bit shift-by-64 bug in div_by_mult10_unsigned.s.smt & div_by_mult1234_unsigned.s.smt
    buggy_unsat = []
    for name in ("div_by_mult10_unsigned.s.smt", "div_by_mult1234_unsigned.s.smt"):
        smt_path = tests_dir / name
        sv = z3.Solver()
        sv.add(z3.parse_smt2_file(str(smt_path)))
        require(sv.check() == z3.unsat, f"Expected buggy {name} to be UNSAT (false universal)")
        buggy_unsat.append(name)

    return {
        "case": "toy-decompiler",
        "status": "passed",
        "source_sha256": _sha256(path),
        "valid_smt_files_checked": checked,
        "buggy_smt_files_confirmed_unsat": buggy_unsat,
        "source_discrepancy": "div_by_mult10_unsigned.s.smt and div_by_mult1234_unsigned.s.smt shift a 64-bit bvmul right by #x40 (64), yielding 0 instead of the 128-bit high half.",
        "adaptation": "Loaded unchanged .smt test files directly into Z3; verified 15 valid universal equivalences (sat) and confirmed 2 buggy 64-bit div_by_mult .smt files are UNSAT.",
    }
