"""Native source replays for Chapter 17 (Symbolic Execution)."""
from __future__ import annotations

import contextlib
import hashlib
import io
from pathlib import Path

from harness.common import require
from harness.problems.symbolic import crc32_sym_1byte, lcg_outputs, merge_sort_stable_6, tgif_classify


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_symbolic_exec(path: Path) -> dict:
    """Replay Chapter 17 Python/Z3Py symbolic scripts unchanged in memory."""
    base = path.parents[1]  # symbolic/exec/
    p_xor = base / "1_XOR/xor_swap.py"
    p_end = base / "2_assembly/1.py"
    p_fft = base / "3_FFT/FFT_symb_2.py"
    p_crc2 = base / "4_CRC/2.py"
    p_crc_tbl = base / "4_CRC/1byte_tbl.txt"
    p_lcg_test = base / "5_LCG/LCG_test.py"
    p_lcg_z3 = base / "5_LCG/Z3_solve.py"
    p_tgif1 = base / "6_TGIF/Z3_solve1.py"
    p_tgif2 = base / "6_TGIF/Z3_solve2.py"
    p_div = base / "7_div/1.py"
    p_sort = base / "8_sorting/1.py"
    p_path_tex = base / "path.tex"
    all_files = (p_xor, p_end, p_fft, p_crc2, p_crc_tbl, p_lcg_test, p_lcg_z3, p_tgif1, p_tgif2, p_div, p_sort, p_path_tex)
    require(all(p.exists() for p in all_files), "Missing Chapter 17 symbolic/exec sources")

    def run_py(script: Path) -> str:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            exec(compile(script.read_text(), str(script), "exec"), {"__name__": "__main__"})
        return buf.getvalue()

    # 1. XOR swap symbolic expression
    out_xor = run_py(p_xor)
    require("new_X ((X^Y)^(Y^(X^Y)))" in out_xor and "new_Y (Y^(X^Y))" in out_xor, f"Unexpected xor_swap output: {out_xor}")

    # 2. Endianness swap expression
    out_end = run_py(p_end)
    require("(((initial_ECX&65280)|(initial_ECX<<16))<<8)" in out_end, f"Unexpected endian output: {out_end}")

    # 3. FFT symbolic
    out_fft = run_py(p_fft)
    require("0 :" in out_fft and "7 :" in out_fft, "Unexpected FFT_symb_2 output")

    # 4. 4_CRC/2.py (1-byte mode) matches 1byte_tbl.txt verbatim
    crc2_src = p_crc2.read_text()
    require("BYTES=8" in crc2_src or "BYTES=1" in crc2_src, "Unexpected 4_CRC/2.py")
    buf_crc = io.StringIO()
    with contextlib.redirect_stdout(buf_crc):
        exec(compile(crc2_src.replace("BYTES=8", "BYTES=1", 1), str(p_crc2), "exec"), {"__name__": "__main__"})
    require(buf_crc.getvalue().strip() == p_crc_tbl.read_text().strip(), "4_CRC/2.py 1-byte table differs from 1byte_tbl.txt")
    require(crc32_sym_1byte(0) != crc32_sym_1byte(1), "CRC32 oracle sanity check failed")

    # 5. LCG_test.py & Z3_solve.py
    lcg_nums = [int(ln.strip()) for ln in run_py(p_lcg_test).splitlines() if ln.strip()]
    require(lcg_nums[:4] == [4583, 16304, 14440, 32315] == lcg_outputs(11223344, 4), f"LCG_test mismatch: {lcg_nums[:4]}")
    out_lcg_z3 = run_py(p_lcg_z3)
    require("x = " in out_lcg_z3, f"Unexpected LCG Z3_solve output: {out_lcg_z3}")
    solved_x = int(out_lcg_z3.split("x = ", 1)[1].split("]")[0].strip())
    require(lcg_outputs(solved_x, 2) == [4583, 16304], f"Native LCG seed {solved_x} does not match outputs")

    # 6. TGIF Z3_solve1.py & Z3_solve2.py + path.tex listing discrepancy check
    out_t1 = run_py(p_tgif1)
    require("x = " in out_t1, f"Unexpected TGIF Z3_solve1 output: {out_t1}")
    t1_x = int(out_t1.split("x = ", 1)[1].split(",")[0].split("]")[0].strip())
    require(t1_x > 0 and tgif_classify(t1_x)[1] == 5, f"Native TGIF1 timestamp {t1_x} is not Friday")

    out_t2 = run_py(p_tgif2)
    require("x = " in out_t2, f"Unexpected TGIF Z3_solve2 output: {out_t2}")
    t2_x = int(out_t2.split("x = ", 1)[1].split(",")[0].split("]")[0].strip())
    require(t2_x > 0 and tgif_classify(t2_x)[3] == "partyTime", f"Native TGIF2 timestamp {t2_x} is not partyTime")

    path_tex_bug = p_path_tex.read_text().count("TGIF_CBMC1.c") >= 2

    # 7. Division by zero warning
    out_div = run_py(p_div)
    require("warning: division by zero if (((y*2)+(z*4))-12)==0" in out_div, f"Unexpected 7_div output: {out_div}")

    # 8. Merge sort trace
    out_sort = run_py(p_sort)
    require("input4 (1)" in out_sort and "input1 (22)" in out_sort, "Unexpected 8_sorting output")
    require(merge_sort_stable_6([22, 7, 2, 1, 8, 4]) == [(1, 3), (2, 2), (4, 5), (7, 1), (8, 4), (22, 0)],
            "Merge sort oracle mismatch")

    return {
        "case": "symbolic-exec",
        "status": "passed",
        "source_sha256": _sha256(p_lcg_z3),
        "tgif1_sha256": _sha256(p_tgif1),
        "tgif2_sha256": _sha256(p_tgif2),
        "native_lcg_seed": solved_x,
        "native_tgif1_ts": t1_x,
        "native_tgif2_ts": t2_x,
        "path_tex_duplicate_cbmc1_listing": path_tex_bug,
        "adaptation": "Executed unchanged Chapter 17 Python/Z3Py scripts in memory (with BYTES=1 on 4_CRC/2.py to match 1byte_tbl.txt).",
    }
