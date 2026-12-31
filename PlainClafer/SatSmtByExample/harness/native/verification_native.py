"""Native source replays for Chapter 5 (Verification): int_over, popcount, KMP, Boyer-Moore."""
from __future__ import annotations

import contextlib
import hashlib
import io
import subprocess
import tempfile
from pathlib import Path

from harness.common import require
from harness.problems.verification import (
    dietz_mean32,
    hakmem169_32,
    popcount64a,
    popcount64b,
    popcount64c,
    popcount64_table,
    search_brute,
    search_cat_bm,
    search_cat_brute,
    search_cocos_dfa,
    search_eel_dfa,
    search_ok_dfa,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_int_over(path: Path) -> dict:
    """Replay verif/int_over/1.py and 2.py unchanged, plus Z3 Dietz/LLVM/abs checks."""
    import z3

    p1 = path
    p2 = path.parent / "2.py"
    p_itoa = path.parent / "itoa_KR.c"
    require(p1.exists() and p2.exists() and p_itoa.exists(), "Missing verif/int_over sources")

    # Replay 1.py unchanged
    out1 = io.StringIO()
    with contextlib.redirect_stdout(out1):
        try:
            exec(compile(p1.read_text(), str(p1), "exec"), {"__name__": "__main__"})
        except SystemExit as exc:
            require(exc.code in (None, 0), f"1.py exited with {exc.code}")
    s1 = out1.getvalue()
    require("a32=0x1 or 1" in s1 and "b32=0x7fffffff or 2147483647" in s1, f"Unexpected 1.py output: {s1}")
    # Document the subtle print bug in 1.py line 45 (_out32_extended = m[out32].as_long())
    print_bug = "out32_extended=0x80000000 or 2147483648" in s1

    # Replay 2.py unchanged
    out2 = io.StringIO()
    with contextlib.redirect_stdout(out2):
        try:
            exec(compile(p2.read_text(), str(p2), "exec"), {"__name__": "__main__"})
        except SystemExit as exc:
            require(exc.code in (None, 0), f"2.py exited with {exc.code}")
    s2 = out2.getvalue()
    require("a32=0x200000 or 2097152" in s2, f"Unexpected 2.py output: {s2}")

    # Confirm Dietz floor vs C/Z3 truncating SDiv and LLVM __addvsi3 guard
    a32, b32 = z3.BitVecs("a32 b32", 32)
    a64, b64 = z3.SignExt(32, a32), z3.SignExt(32, b32)
    dietz32 = ((a32 ^ b32) >> 1) + (a32 & b32)
    dietz64 = ((a64 ^ b64) >> 1) + (a64 & b64)

    sv = z3.Solver()
    sv.add(z3.SignExt(32, dietz32) != dietz64)
    require(sv.check() == z3.unsat, "Dietz32 != Dietz64!")

    sv2 = z3.Solver()
    sv2.add(z3.SignExt(32, dietz32) != (a64 + b64) / 2)
    require(sv2.check() == z3.sat, "Expected Dietz vs truncating SDiv counterexample on negative odd sum")
    m = sv2.model()
    av, bv = m[a32].as_signed_long(), m[b32].as_signed_long()
    require(dietz_mean32(av, bv) == (av + bv) // 2 and (av + bv) < 0 and (av + bv) % 2 != 0,
            "Unexpected Dietz vs SDiv witness")

    # Confirm abs(INT_MIN) is the unique 32-bit abs() overflow
    sv3 = z3.Solver()
    abs32 = z3.If(a32 < 0, -a32, a32)
    abs64 = z3.If(a64 < 0, -a64, a64)
    sv3.add(z3.SignExt(32, abs32) != abs64)
    require(sv3.check() == z3.sat, "abs32 overflow should be SAT")
    int_min = sv3.model()[a32].as_signed_long()
    require(int_min == -(1 << 31), f"Expected INT_MIN, got {int_min}")
    sv3.add(a32 != -(1 << 31))
    require(sv3.check() == z3.unsat, "INT_MIN must be unique abs32 overflow")

    return {
        "case": "verif-int-over",
        "status": "passed",
        "source_sha256": _sha256(p1),
        "chunks_sha256": _sha256(p2),
        "itoa_sha256": _sha256(p_itoa),
        "source_print_bug_m_out32": print_bug,
        "dietz_vs_sdiv_discrepancy": f"a={av}, b={bv}",
        "adaptation": "Executed unchanged 1.py and 2.py in memory; verified Dietz floor-vs-SDiv and unique INT_MIN abs() in Z3Py.",
    }


def check_popcount(path: Path) -> dict:
    """Compile verif/popcount/files/1.c functions with cc and check t1.smt in Z3."""
    import z3

    p_c = path
    p_smt = path.parent / "t1.smt"
    require(p_c.exists() and p_smt.exists(), "Missing verif/popcount sources")

    # 1. Verify t1.smt (popcount64a == popcount64_naive) directly in Z3
    sv = z3.Solver()
    sv.add(z3.parse_smt2_file(str(p_smt)))
    require(sv.check() == z3.unsat, "Native t1.smt popcount64a == naive was not UNSAT")

    # 2. Compile unmodified 1.c functions into a small driver and test boundary/random 64-bit words
    c_src = p_c.read_text()
    # Strip main() from 1.c in memory to link a test harness calling every function verbatim
    idx = c_src.rfind("int main()")
    require(idx > 0, "Could not locate main() in 1.c")
    probes = [0, 1, 0xFFFFFFFFFFFFFFFF, 0x5555555555555555, 0xAAAAAAAAAAAAAAAA,
              0x123456789ABCDEF0, 0xFEDCBA9876543210, 0x8000000000000001]
    harness_lines = [
        c_src[:idx],
        "int main(void) {",
        "  uint64_t xs[] = {" + ", ".join(f"{x}ULL" for x in probes) + "};",
        "  for (int i = 0; i < (int)(sizeof(xs)/sizeof(xs[0])); i++) {",
        "    uint64_t x = xs[i];",
        "    int ref = popcount64_naive(x);",
        "    assert(popcount64a(x) == ref);",
        "    assert(popcount64b(x) == ref);",
        "    assert(popcount64c(x) == ref);",
        "    assert(popcount64d(x) == ref);",
        "    assert(popcount64d_unrolled(x) == ref);",
        "    assert(popcount64_table(x) == ref);",
        "    assert(popcount64_table2(x) == ref);",
        "    assert(hakmem169_64(x) == ref);",
        "  }",
        "  return 0;",
        "}",
    ]
    with tempfile.TemporaryDirectory() as td:
        src_file = Path(td) / "pop_test.c"
        bin_file = Path(td) / "pop_test"
        src_file.write_text("\n".join(harness_lines))
        subprocess.run(["cc", "-O2", "-o", str(bin_file), str(src_file)], check=True, capture_output=True)
        subprocess.run([str(bin_file)], check=True, capture_output=True)

    for x in probes:
        ref = bin(x).count("1")
        require(popcount64a(x) == ref and popcount64b(x) == ref and popcount64c(x) == ref
                and popcount64_table(x) == ref and hakmem169_32(x & 0xFFFFFFFF) == bin(x & 0xFFFFFFFF).count("1"),
                f"Python popcount oracle mismatch on {hex(x)}")

    return {
        "case": "verif-popcount",
        "status": "passed",
        "source_sha256": _sha256(p_c),
        "smt_sha256": _sha256(p_smt),
        "probes_checked": len(probes),
        "t1_smt_result": "unsat",
        "adaptation": "Loaded t1.smt directly in Z3 (UNSAT); compiled unmodified 1.c functions with cc and tested 8 64-bit words across all 9 functions.",
    }


def check_kmp(path: Path) -> dict:
    """Compile verif/KMP/files_1/{ok.c,kmp_eel2.c,kmp_cocos.c} and run kmp.py tests."""
    p_cocos = path
    p_ok = path.parent / "ok.c"
    p_eel = path.parent / "kmp_eel2.c"
    p_py = path.parents[1] / "files_2/kmp.py"
    require(all(p.exists() for p in (p_ok, p_eel, p_cocos, p_py)), "Missing verif/KMP sources")

    with tempfile.TemporaryDirectory() as td:
        # Compile C functions from ok.c, kmp_eel2.c, kmp_cocos.c (strip #if 1 check() block)
        def strip_check(text: str) -> str:
            cut = text.find("#if 1")
            require(cut > 0, "Missing #if 1 guard in KMP C file")
            return text[:cut]

        driver = "\n".join([
            "#include <assert.h>",
            "#include <string.h>",
            strip_check(p_ok.read_text()),
            strip_check(p_eel.read_text()),
            strip_check(p_cocos.read_text()),
            """
            int main(void) {
                assert(search_ok_1("oook", 4) == 2 && search_ok_2("oook", 4) == 2);
                assert(search_eel_brute("eeel", 4) == 1);
                assert(search_eel_naive("eeel", 4) == 4);
                assert(search_eel_fixed("eeel", 4) == 1);
                assert(search_cocos_brute("ccocos", 6) == 1);
                assert(search_cocos_naive("ccocos", 6) == 6);
                assert(search_cocos_fixed("ccocos", 6) == 1);
                assert(search_cocos_brute("cococos", 7) == 2);
                assert(search_cocos_fixed("cococos", 7) == 2);
                assert(search_cocos_brute("coccocos", 8) == 3);
                assert(search_cocos_fixed("coccocos", 8) == 3);
                return 0;
            }
            """,
        ])
        src_file = Path(td) / "kmp_test.c"
        bin_file = Path(td) / "kmp_test"
        src_file.write_text(driver)
        subprocess.run(["cc", "-O2", "-o", str(bin_file), str(src_file)], check=True, capture_output=True)
        subprocess.run([str(bin_file)], check=True, capture_output=True)

        # Replay kmp.py in temp dir so .gv files stay inside tempdir
        py_out = io.StringIO()
        code = p_py.read_text()
        with contextlib.redirect_stdout(py_out):
            import os
            old_cwd = os.getcwd()
            try:
                os.chdir(td)
                exec(compile(code, str(p_py), "exec"), {"__name__": "__main__"})
            finally:
                os.chdir(old_cwd)

    require(search_eel_dfa("eeel", False) == 4 and search_eel_dfa("eeel", True) == 1, "Python eel oracle mismatch")
    require(search_cocos_dfa("ccocos", "naive") == 6 and search_cocos_dfa("ccocos", "fixed") == 1, "Python cocos oracle mismatch")
    require(search_ok_dfa("oook") == 2 and search_brute("coccocos", "cocos") == 3, "Python ok/brute oracle mismatch")

    return {
        "case": "verif-kmp",
        "status": "passed",
        "source_sha256": _sha256(p_cocos),
        "eel_sha256": _sha256(p_eel),
        "ok_sha256": _sha256(p_ok),
        "py_sha256": _sha256(p_py),
        "adaptation": "Compiled ok.c, kmp_eel2.c, and kmp_cocos.c with cc to verify all counterexamples and fixes; ran kmp.py in a temporary directory.",
    }


def check_boyer_moore(path: Path) -> dict:
    """Compile and execute unmodified BM_cat_v1.c and BM_cat_v2.c with cc."""
    p_v1 = path
    p_v2 = path.parent / "BM_cat_v2.c"
    require(p_v1.exists() and p_v2.exists(), "Missing verif/boyer_moore sources")

    with tempfile.TemporaryDirectory() as td:
        for label, src in (("v1", p_v1), ("v2", p_v2)):
            exe = Path(td) / f"bm_{label}"
            subprocess.run(["cc", "-O2", "-o", str(exe), str(src)], check=True, capture_output=True)
            res = subprocess.run([str(exe)], check=True, capture_output=True, text=True)
            if label == "v1":
                require("search_cat_BM_v1 read_ops=5" in res.stdout, "Missing BM_v1 cacat read_ops=5")
            else:
                require("search_cat_BM_v2 read_ops=4" in res.stdout, "Missing BM_v2 cacat read_ops=4")

    require(search_cat_brute("cacat") == (2, 7), "Brute cacat reads mismatch")
    require(search_cat_bm("cacat", "v1") == (2, 5), "BM v1 cacat reads mismatch")
    require(search_cat_bm("cacat", "v2") == (2, 4), "BM v2 cacat reads mismatch")

    return {
        "case": "verif-boyer-moore",
        "status": "passed",
        "source_sha256": _sha256(p_v1),
        "v2_sha256": _sha256(p_v2),
        "adaptation": "Compiled and ran unmodified BM_cat_v1.c and BM_cat_v2.c with cc; verified all 14 built-in assertions and read_ops counts.",
    }
