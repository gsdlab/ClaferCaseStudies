"""Native source replays for Chapter 23 (Toy Solvers): SAT_backtrack, SAT_WL, MK85 adder/shifter/binsearch."""
from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

from harness.common import require
from harness.problems.solvers import adder4_solutions, barrel_shifter_solutions, popcnt4_solutions


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_solvers_native(path: Path) -> dict:
    """Replay SAT_backtrack.py on POPCNT4.cnf & tmp.cnf, SAT_WL.py, MK85 SMT puzzles, and binsearch.c."""
    import z3

    sroot = path.parents[1]  # solvers/
    p_bt = path
    p_pop4 = path.parent / "POPCNT4.cnf"
    p_satwl = sroot / "SAT_WL/SAT_WL.py"
    p_bvadd = sroot / "MK85/adder/bvadd_example.smt"
    p_tmpcnf = sroot / "MK85/adder/tmp.cnf"
    p_shifter_tex = sroot / "MK85/shifter_EN.tex"
    p_binsearch = sroot / "MK85/MaxSMT/binsearch.c"
    require(all(p.exists() for p in (p_bt, p_pop4, p_satwl, p_bvadd, p_tmpcnf, p_shifter_tex, p_binsearch)),
            "Missing Chapter 23 solver sources")

    # 1. Run unmodified SAT_backtrack.py on POPCNT4.cnf (70 solutions) and MK85 tmp.cnf (16 solutions)
    # Note: SAT_backtrack.py exits with DIMACS UNSAT code 20 after exhausting all solutions.
    r_pop = subprocess.run([sys.executable, str(p_bt), str(p_pop4)], capture_output=True, text=True, timeout=20)
    require(r_pop.returncode in (0, 10, 20) and "solutions= 70" in r_pop.stdout,
            f"SAT_backtrack on POPCNT4.cnf failed (rc={r_pop.returncode}): {r_pop.stdout[-120:]}")
    r_add = subprocess.run([sys.executable, str(p_bt), str(p_tmpcnf)], capture_output=True, text=True, timeout=20)
    require(r_add.returncode in (0, 10, 20) and "solutions= 16" in r_add.stdout,
            f"SAT_backtrack on tmp.cnf failed (rc={r_add.returncode}): {r_add.stdout[-120:]}")

    # 2. Run unmodified SAT_WL.py on POPCNT4.cnf
    r_wl = subprocess.run([sys.executable, str(p_satwl), str(p_pop4)], capture_output=True, text=True, timeout=20)
    require(r_wl.returncode in (0, 10) and "SAT" in r_wl.stdout,
            f"SAT_WL on POPCNT4.cnf failed (rc={r_wl.returncode}): {r_wl.stdout}")

    # 3. Verify bvadd_example.smt (16 solutions) and shifter_EN.tex SMT listing vs prose in Z3
    a4, b4 = z3.BitVecs("a b", 4)
    sv4 = z3.Solver()
    sv4.add(a4 + b4 == 4)
    got4 = set()
    while sv4.check() == z3.sat:
        m = sv4.model()
        pair = (m.eval(a4, True).as_long(), m.eval(b4, True).as_long())
        got4.add(pair)
        sv4.add(z3.Or(a4 != pair[0], b4 != pair[1]))
    require(got4 == adder4_solutions(4), "Native Z3 bvadd4 mismatch")

    a32, b32 = z3.BitVecs("a b", 32)
    sv_shl = z3.Solver()
    sv_shl.add((a32 & 0xF1110100) == 0, (a32 << b32) == 0x12345678)
    require(sv_shl.check() == z3.sat, "Shifter bvshl should be SAT")
    m_shl = sv_shl.model()
    sol_shl = (m_shl.eval(a32, True).as_long(), m_shl.eval(b32, True).as_long())
    require(sol_shl == (0x02468ACF, 3), f"Unexpected shifter solution: {sol_shl}")
    sv_shl.add(z3.Or(a32 != sol_shl[0], b32 != sol_shl[1]))
    require(sv_shl.check() == z3.unsat, "Shifter bvshl solution must be unique")

    sv_shr = z3.Solver()
    sv_shr.add((a32 & 0xF1110100) == 0, z3.LShR(a32, b32) == 0x12345678)
    require(sv_shr.check() == z3.unsat, "Prose shifter bvlshr must be UNSAT")
    require(barrel_shifter_solutions("shl") == {(0x02468ACF, 3)} and barrel_shifter_solutions("shr") == set(),
            "Python barrel shifter oracle mismatch")
    require(len(popcnt4_solutions()) == 70, "POPCNT4 oracle count mismatch")

    # 4. Compile and run unmodified binsearch.c with cc
    with tempfile.TemporaryDirectory(prefix="clafer-binsearch-") as td:
        exe = Path(td) / "binsearch"
        subprocess.run(["cc", "-O2", "-o", str(exe), str(p_binsearch)], check=True, capture_output=True)
        res = subprocess.run([str(exe)], check=True, capture_output=True, text=True)
        require("found, idx=0xd or 13" in res.stdout, f"Unexpected binsearch.c output: {res.stdout}")

    shifter_prose_bug = ("a>>b" in p_shifter_tex.read_text() and "bvshl a b" in p_shifter_tex.read_text())

    return {
        "case": "toy-solvers",
        "status": "passed",
        "source_sha256": _sha256(p_bt),
        "popcnt4_sha256": _sha256(p_pop4),
        "satwl_sha256": _sha256(p_satwl),
        "binsearch_sha256": _sha256(p_binsearch),
        "shifter_prose_vs_smt_discrepancy": shifter_prose_bug,
        "adaptation": "Executed unmodified SAT_backtrack.py on POPCNT4.cnf (70) and MK85 tmp.cnf (16), SAT_WL.py on POPCNT4.cnf, compiled and ran binsearch.c with cc, and confirmed shifter_EN.tex bvshl unique vs prose bvlshr UNSAT in Z3.",
    }
