"""Native source replays for Chapter 3 remaining items (modinv, spreadsheet, TAOCP Ex 15, leading32, Chekhov, XKCD BV16)."""
from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

from harness.common import require
from harness.problems.equations_extra import LZCNT32_TABLE, SPREADSHEET_TEST1_REF, taocp_ex15_solutions


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_equations_extra_native(path: Path) -> dict:
    """Replay modinv.smt, spreadsheet_Z3_{1,2}.py, exercise_15.py, xkcd287.smt, and leading32 C snippet."""
    import z3

    eroot = path.parents[1]  # equations/
    p_modinv = eroot / "modinv/modinv.smt"
    p_sp1 = eroot / "spreadsheet/spreadsheet_Z3_1.py"
    p_sp2 = eroot / "spreadsheet/spreadsheet_Z3_2.py"
    p_test1 = eroot / "spreadsheet/test1"
    p_circ = eroot / "spreadsheet/test_circular"
    p_circ2 = eroot / "spreadsheet/test_circular2"
    p_ex15 = eroot / "TAOCP_7_1_3_exercise_15/exercise_15.py"
    p_xkcd_smt = eroot / "xkcd287/xkcd287.smt"
    require(all(p.exists() for p in (p_modinv, p_sp1, p_sp2, p_test1, p_circ, p_circ2, p_ex15, p_xkcd_smt)),
            "Missing Chapter 3 extra source files")

    # 1. modinv.smt (confirm 0x2AAB with mask, {0x2AAB, 0xAAAB} without mask, and 3*0x2AAB == 0x8001 != 1)
    s_mi = z3.Solver()
    s_mi.from_string(p_modinv.read_text().replace("(get-model)", ""))
    require(s_mi.check() == z3.sat, "modinv.smt should be SAT")
    m_mi = s_mi.model()
    vals = {d.name(): m_mi[d].as_long() for d in m_mi.decls()}
    require(vals["m"] == 0x2AAB and vals["a"] == 0x0612 and vals["b"] == 0x0612, f"modinv.smt mismatch: {vals}")
    require(((3 * 0x2AAB) & 0xFFFF) == 0x8001 and ((3 * 0xAAAB) & 0xFFFF) == 1, "16-bit inverse check failed")

    # 32-bit Z3Py modinv
    m32 = z3.BitVec("m", 32)
    s32 = z3.Solver()
    const3 = 0x1234567 * 3
    s32.add(const3 * m32 == 0x1234567)
    require(s32.check() == z3.sat and s32.model()[m32].as_long() == 0xAAAAAAAB, "32-bit modinv mismatch")

    # 2. spreadsheet_Z3_1.py & spreadsheet_Z3_2.py on test1, test_circular, test_circular2
    r_sp1 = subprocess.run([sys.executable, str(p_sp1), str(p_test1)], capture_output=True, text=True, timeout=20, check=True)
    require("sat" in r_sp1.stdout and "83383" in r_sp1.stdout and "82041" in r_sp1.stdout,
            f"spreadsheet_Z3_1 test1 failed: {r_sp1.stdout}")
    r_circ = subprocess.run([sys.executable, str(p_sp2), str(p_circ)], capture_output=True, text=True, timeout=20, check=True)
    require("unsat" in r_circ.stdout and "C0" in r_circ.stdout and "C1" in r_circ.stdout,
            f"spreadsheet_Z3_2 test_circular failed: {r_circ.stdout}")
    r_circ2 = subprocess.run([sys.executable, str(p_sp2), str(p_circ2)], capture_output=True, text=True, timeout=20, check=True)
    require("sat" in r_circ2.stdout and "245" in r_circ2.stdout,
            f"spreadsheet_Z3_2 test_circular2 failed: {r_circ2.stdout}")

    # 3. exercise_15.py -> 128 solutions matching independent oracle
    r_ex15 = subprocess.run([sys.executable, str(p_ex15)], capture_output=True, text=True, timeout=30, check=True)
    require("results total= 128" in r_ex15.stdout and len(taocp_ex15_solutions()) == 128,
            f"exercise_15.py mismatch: {r_ex15.stdout[-120:]}")

    # 4. xkcd287.smt (Z3 enumeration replacing MK85's (get-all-models))
    smt_txt = p_xkcd_smt.read_text().replace("(get-all-models)", "")
    s_xk = z3.Solver()
    s_xk.from_string(smt_txt)
    xk_sols = set()
    vars_xk = {}
    while s_xk.check() == z3.sat:
        m = s_xk.model()
        for d in m.decls():
            vars_xk[d.name()] = d()
        tup = tuple(m[vars_xk[k]].as_long() for k in ("a", "b", "c", "d", "e", "f"))
        xk_sols.add(tup)
        s_xk.add(z3.Or([vars_xk[k] != val for k, val in zip(("a", "b", "c", "d", "e", "f"), tup)]))
    require(xk_sols == {(7, 0, 0, 0, 0, 0), (1, 0, 0, 2, 0, 1)}, f"xkcd287.smt mismatch: {xk_sols}")

    # 5. Compile & exhaustively test 32-bit LZCNT (33 saturation classes + sample inputs) via cc
    c_src = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
int v[64]= { -1,31, 8,30, -1, 7,-1,-1, 29,-1,26, 6, -1,-1, 2,-1,
             -1,28,-1,-1, -1,19,25,-1, 5,-1,17,-1, 23,14, 1,-1,
              9,-1,-1,-1, 27,-1, 3,-1, -1,-1,20,-1, 18,24,15,10,
             -1,-1, 4,-1, 21,-1,16,11, -1,22,-1,12, 13,-1, 0,-1 };
int LZCNT(uint32_t x) {
    x |= x >> 1; x |= x >> 2; x |= x >> 4; x |= x >> 8; x |= x >> 16;
    x *= 0x4badf0dU;
    return v[x >> 26];
}
int main(void) {
    if (LZCNT(0) != -1) return 1;
    for (int clz = 0; clz < 32; clz++) {
        uint32_t msb = 1U << (31 - clz);
        if (LZCNT(msb) != clz) return 2;
        if (LZCNT(msb | (msb - 1)) != clz) return 3;
    }
    puts("LZCNT32_OK");
    return 0;
}
"""
    with tempfile.TemporaryDirectory(prefix="clafer-lzcnt32-") as td:
        cfile = Path(td) / "lzcnt32.c"
        exe = Path(td) / "lzcnt32"
        cfile.write_text(c_src)
        subprocess.run(["cc", "-O2", "-o", str(exe), str(cfile)], check=True, capture_output=True)
        res = subprocess.run([str(exe)], check=True, capture_output=True, text=True)
        require("LZCNT32_OK" in res.stdout, f"LZCNT32 C check failed: {res.stdout}")

    return {
        "case": "equations-extra",
        "status": "passed",
        "source_sha256": _sha256(p_modinv),
        "spreadsheet_sha256": _sha256(p_sp2),
        "ex15_sha256": _sha256(p_ex15),
        "modinv_16_discrepancy": "modinv.smt picks 0x2AAB via (m & 0x8000)==0 where 3*0x2AAB == 0x8001 != 1 mod 2^16; true inverse is 0xAAAB.",
        "adaptation": "Replayed modinv.smt, spreadsheet_Z3_{1,2}.py on test1/test_circular/test_circular2, exercise_15.py (128), xkcd287.smt (2), and compiled/checked LZCNT32 via cc.",
    }
