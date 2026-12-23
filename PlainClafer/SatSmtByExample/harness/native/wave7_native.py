"""Native cross-validation replays for Wave 7 (SSBE 3.17, 15.2.2, 15.2.5, 19.2, 19.2.7, 22.2.1)."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.problems.wave7_extra import (  # noqa: E402
    HASH_EXPECTED_16,
    HASH_TARGET,
    ROCKEY_PAIRS_3,
    ROCKEY_PAIRS_5,
    ROCKEY_PAIRS_6,
    eval_ascii_prog,
    eval_megahash,
    eval_rockey_program,
    eval_simple_hash64,
    expected_factor_pairs,
    surd_solutions,
)


def check_native_regex_factor() -> None:
    pat = re.compile(r"^(11+?)\1+$")
    for n in (15, 17, 91):
        m = pat.match("1" * n)
        if expected_factor_pairs(n):
            assert m is not None
            g = len(m.group(1))
            assert (g, n // g) in expected_factor_pairs(n)
        else:
            assert m is None
    print("Native Python regex ^(11+?)\\1+$ verified on n=15, 17, 91")


def check_native_megahash_c(native_root: Path) -> None:
    src = (native_root / "crypto/1.c").read_text()
    body = src.split("int main()")[0]
    driver = r"""
#include <stdio.h>
#include <stdint.h>
#include <assert.h>
""" + body + r"""
int main(void) {
    uint32_t a[4] = {0x11223344u, 0x55667788u, 0x99aabbccu, 0xddeeff00u};
    uint32_t b[4] = {0x222222aau, 0x22222222u, 0x00000088u, 0x00000000u};
    megahash(a);
    megahash(b);
    printf("%08x %08x %08x %08x\n", a[0], a[1], a[2], a[3]);
    printf("%08x %08x %08x %08x\n", b[0], b[1], b[2], b[3]);
    return 0;
}
"""
    with tempfile.TemporaryDirectory(prefix="native-megahash-") as td:
        cf = Path(td) / "mh.c"
        exe = Path(td) / "mh"
        cf.write_text(driver)
        subprocess.run(["gcc", "-O2", "-o", str(exe), str(cf)], check=True)
        lines = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.strip().splitlines()
    d1 = tuple(int(h, 16) for h in lines[0].split())
    d2 = tuple(int(h, 16) for h in lines[1].split())
    assert d1 == d2 == eval_megahash((0x11223344, 0x55667788, 0x99AABBCC, 0xDDEEFF00))
    print(f"Native C crypto/1.c megahash verified colliding digest {[hex(x) for x in d1]}")


def check_native_simple_hash(native_root: Path) -> None:
    r3 = subprocess.run(["python3", str(native_root / "crypto/hash/3.py")], capture_output=True, text=True, check=True)
    found = {int(l) for l in r3.stdout.splitlines() if l.strip().isdigit()}
    assert found == HASH_EXPECTED_16
    for x in found:
        assert eval_simple_hash64(x) == HASH_TARGET
    print("Native Z3Py crypto/hash/3.py verified exact 16 preimages")


def check_native_ascii_book_discrepancy() -> None:
    # Verify book's p. 432 8-step alphabetic sequence fails on EAX=0 (returns 0x40404040, not 0x0!)
    alpha8 = [
        ("XOR", 0x43685575), ("SUB", 0x6C747A6F), ("XOR", 0x59525541), ("AND", 0x65755454),
        ("XOR", 0x57416643), ("AND", 0x76767757), ("SUB", 0x556F7547), ("AND", 0x42424242),
    ]
    v0 = eval_ascii_prog(alpha8, 0)
    assert v0 == 0x40404040, f"Expected 0x40404040 on EAX=0 for overfitted alpha8, got {hex(v0)}"
    # Verify book's 4-step 0x0badf00d and 5-step 0xf3c37766 sequences
    p_bad = [("AND", 0x48273048), ("AND", 0x31504325), ("XOR", 0x61212251), ("SUB", 0x55733244)]
    p_f3c = [("AND", 0x21283024), ("AND", 0x58504050), ("SUB", 0x31377B56), ("SUB", 0x3F2F3B5E), ("XOR", 0x7C5A3E2A)]
    for x in (0, 1, 0xFFFFFFFF, 0x12345678):
        assert eval_ascii_prog(p_bad, x) == 0x0BADF00D
        assert eval_ascii_prog(p_f3c, x) == 0xF3C37766
    print("Native ASCII-load concrete checks & p. 432 alpha8 overfitting discrepancy verified")


def check_native_rockey_and_surd() -> None:
    assert surd_solutions(19487171) == {(11, 7)}
    assert not surd_solutions(19487172)
    prog3 = [(1, 3, 0, False, 3, 0), (2, 0, 3, False, 3, 0), (3, 0, 2, False, 0, 0)]
    for inp, outp in ROCKEY_PAIRS_3:
        assert eval_rockey_program(prog3, inp) == outp
    prog5 = [(1, 3, 3, False, 1, 0), (2, 0, 0, True, 0, 22), (0, 0, 1, True, 0, 19), (0, 5, 0, True, 0, 42), (3, 5, 2, False, 1, 0)]
    for inp, outp in ROCKEY_PAIRS_5:
        assert eval_rockey_program(prog5, inp) == outp
    prog6 = [(0, 2, 0, False, 1, 0), (1, 0, 2, True, 0, 13), (3, 3, 3, False, 0, 0), (3, 4, 1, False, 3, 0), (2, 5, 2, False, 0, 0), (0, 5, 1, False, 0, 0)]
    for inp, outp in ROCKEY_PAIRS_6:
        assert eval_rockey_program(prog6, inp) == outp
    print("Native surd & Rockey 3/5/6-step programs verified")


if __name__ == "__main__":
    raw = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SAT_SMT_SOURCES")
    if not raw:
        raise SystemExit("Usage: python3 wave7_native.py /path/to/current_tree (or set SAT_SMT_SOURCES)")
    native_root = Path(raw)
    check_native_regex_factor()
    check_native_megahash_c(native_root)
    check_native_simple_hash(native_root)
    check_native_ascii_book_discrepancy()
    check_native_rockey_and_surd()
    print("ALL NATIVE REPLAYS PASSED!")
