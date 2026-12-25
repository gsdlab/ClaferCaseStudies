"""Native C cross-validation for Wave 6C (SSBE 18.6 LZSS faults, 18.7 strtodx conversion, 18.8 calc.c)."""
from __future__ import annotations

import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.problems.wave6c_extra import (  # noqa: E402
    eval_calc_4byte,
    eval_strtodx_double,
    eval_strtodx_real,
    simulate_lzss_faults,
)


def check_native_strtodx(native_klee: Path) -> None:
    src = (native_klee / "strtodx.c").read_text()
    # Replace klee.h + main() with a clean test harness calling the verbatim strtodx() function
    body = src.split("#define BUFSIZE 7")[0].replace('#include "klee.h"', "")
    driver = r"""
#include <string.h>
#include <stdint.h>
int main(void) {
    const char *tests[] = {"4.2d1", "-3.9", "1e10", "3l-1", "1s-2", "e5", " .42L2", "-2D1", "999999"};
    int n = (int)(sizeof(tests) / sizeof(tests[0]));
    for (int i = 0; i < n; i++) {
        char buf[7];
        memset(buf, 0, sizeof(buf));
        strncpy(buf, tests[i], 6);
        char *endp = NULL;
        double v = strtodx(buf, &endp, 10);
        printf("%d %.17g %ld\n", i, v, (long)(endp - buf));
    }
    return 0;
}
"""
    with tempfile.TemporaryDirectory(prefix="native-strtodx-") as td:
        cfile = Path(td) / "strtodx_test.c"
        exe = Path(td) / "strtodx_test"
        cfile.write_text(body + "\n" + driver)
        subprocess.run(["gcc", "-O2", "-o", str(exe), str(cfile)], check=True)
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.strip().splitlines()
    tests = [b"4.2d1\x00\x00", b"-3.9\x00\x00\x00", b"1e10\x00\x00\x00", b"3l-1\x00\x00\x00",
             b"1s-2\x00\x00\x00", b"e5\x00\x00\x00\x00\x00", b" .42L2\x00", b"-2D1\x00\x00\x00", b"999999\x00"]
    assert len(out) == len(tests)
    for line, buf in zip(out, tests):
        _, v_s, end_s = line.split()
        c_val = float(v_s)
        c_end = int(end_s)
        py_val = eval_strtodx_double(buf)
        py_real = eval_strtodx_real(buf)
        assert c_val == py_val, f"strtodx mismatch on {buf!r}: C={c_val!r} py={py_val!r}"
        assert c_end == py_real["endPos"], f"endPtr mismatch on {buf!r}: C={c_end} py={py_real['endPos']}"
    print(f"Native C strtodx.c verified against Python binary64 + rational oracles ({len(tests)} cases)")


def check_native_calc(native_klee: Path) -> None:
    src = (native_klee / "calc.c").read_text()
    # Build an instrumented copy of verbatim calc.c scanner/parser with a loop guard for '^'
    # and clean exit codes to verify our Python oracle against the compiled C code.
    patched = src.replace('#include "klee.h"', "")
    patched = patched.replace("exit(1);", "return_code = 101; goto done_err;")
    # Simpler: compile calc.c with a small main() override reading 3 signed bytes from argv!
    cut = src.index("int main(void)")
    end_main = src.index("// Just die on any error.")
    head = src[:cut].replace('#include "klee.h"', "")
    tail = src[end_main:]
    # Guard '^' loop with a counter so native binary exits with code 99 instead of hanging
    tail = tail.replace(
        "while (look_ahead == ADD_OP)\n    {",
        "int guard = 0;\n    while (look_ahead == ADD_OP)\n    { if (++guard > 16) { puts(\"CARET_LOOP\"); exit(99); }",
    )
    tail = tail.replace("exit(1);", 'puts("MISSING_RPAREN"); exit(1);')
    tail = tail.replace(
        "//printf (\"bad character: 0x%x\\n\", ch);\n            exit(0);",
        'puts("BAD_CHAR"); exit(2);',
    )
    tail = tail.replace(
        "//printf(\"unexpected token: %d\\n\", look_ahead);\n            exit(0);",
        'puts("UNEXPECTED"); exit(3);',
    )
    tail = tail.replace(
        "rtn /= factor();",
        '{ int d = factor(); if (d == 0) { puts("ZERO_DIV"); exit(4); } rtn /= d; }',
    )
    tail = tail.replace(
        "rtn %= factor();",
        '{ int d = factor(); if (d == 0) { puts("ZERO_DIV"); exit(4); } rtn %= d; }',
    )
    driver = r"""
int main(int argc, char **argv) {
    input[0] = (char)atoi(argv[1]);
    input[1] = (char)atoi(argv[2]);
    input[2] = (char)atoi(argv[3]);
    input[3] = 0;
    input_idx = 0;
    init();
    int val = expr();
    printf("RETURNED %d %d\n", val, look_ahead != END_INPUT ? 1 : 0);
    return 0;
}
"""
    with tempfile.TemporaryDirectory(prefix="native-calc-") as td:
        cfile = Path(td) / "calc_test.c"
        exe = Path(td) / "calc_test"
        cfile.write_text(head + driver + "\n" + tail)
        subprocess.run(["gcc", "-O2", "-o", str(exe), str(cfile)], check=True)
        # Test non-UB edge inputs covering every branch of calc.c
        samples = [
            (45, 49, 50),   # "-12" -> -12
            (40, 55, 41),   # "(7)" -> 7
            (32, 45, 53),   # " -5" -> -5
            (53, 126, 0),   # "5~" -> 5 (trailingJunk!)
            (53, 41, 0),    # "5)" -> 5 (trailingJunk!)
            (49, 94, 50),   # "1^2" -> CARET_LOOP
            (45, 49, 94),   # "-1^" -> CARET_LOOP
            (40, 55, 0),    # "(7" -> MISSING_RPAREN
            (45, 40, 55),   # "-(7" -> MISSING_RPAREN
            (45, 45, 53),   # "--5" -> UNEXPECTED
            (56, 47, 48),   # "8/0" -> ZERO_DIV
            (-1, 0, 0),     # EOF -> BAD_CHAR (not UB)
            (65, 0, 0),     # "A" -> BAD_CHAR
            (53, 41, -128), # "5)\x80" -> 5 (t2 never scanned!)
        ]
        for b0, b1, b2 in samples:
            r = subprocess.run([str(exe), str(b0), str(b1), str(b2)], capture_output=True, text=True)
            out = r.stdout.strip()
            py = eval_calc_4byte(b0, b1, b2)
            if py["outcome"] == "returned":
                assert r.returncode == 0 and out == f"RETURNED {py['value']} {1 if py['trailingJunk'] else 0}", (
                    f"calc.c mismatch on {(b0,b1,b2)}: C=({r.returncode},{out!r}) py={py}"
                )
            elif py["outcome"] == "caretLoop":
                assert r.returncode == 99 and out == "CARET_LOOP", f"mismatch on {(b0,b1,b2)}: {out!r}"
            elif py["outcome"] == "missingRightParen":
                assert r.returncode == 1 and out == "MISSING_RPAREN", f"mismatch on {(b0,b1,b2)}: {out!r}"
            elif py["outcome"] == "exitBadChar":
                assert r.returncode == 2 and out == "BAD_CHAR", f"mismatch on {(b0,b1,b2)}: {out!r}"
            elif py["outcome"] == "exitUnexpectedToken":
                assert r.returncode == 3 and out == "UNEXPECTED", f"mismatch on {(b0,b1,b2)}: {out!r}"
            elif py["outcome"] == "zeroDivisor":
                assert r.returncode == 4 and out == "ZERO_DIV", f"mismatch on {(b0,b1,b2)}: {out!r}"
            else:
                raise AssertionError(f"Unexpected python outcome {py}")
    print(f"Native C calc.c verified against Python oracle ({len(samples)} edge cases)")


def check_native_lzss() -> None:
    # Verify simulate_lzss_faults matches an instrumented C copy of klee_lzss1.c's decompress_lzss
    code = r"""
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>

#define N 4096
#define F 18
#define THRESHOLD 2
#define DST_CAP 23

void run_lzss(const uint8_t *src, uint32_t srclen, int *first_fault, int *final_dst) {
    const uint8_t *srcend = src + srclen;
    bool init[N];
    int i, j, k, r, c;
    unsigned int flags;
    int dst = 0;
    *first_fault = 0;
    for (i = 0; i < N - F; i++) init[i] = true;
    for (i = N - F; i < N; i++) init[i] = false;
    r = N - F;
    flags = 0;
    for (;;) {
        if (((flags >>= 1) & 0x100) == 0) {
            if (src < srcend) c = *src++; else break;
            flags = c | 0xFF00;
        }
        if (flags & 1) {
            if (src < srcend) c = *src++; else break;
            if (dst >= DST_CAP && *first_fault == 0) *first_fault = 1;
            dst++;
            init[r++] = true;
            r &= (N - 1);
        } else {
            if (src < srcend) i = *src++; else break;
            if (src < srcend) j = *src++; else break;
            i |= ((j & 0xF0) << 4);
            j = (j & 0x0F) + THRESHOLD;
            for (k = 0; k <= j; k++) {
                if (!init[(i + k) & (N - 1)] && *first_fault == 0) *first_fault = 3;
                if (dst >= DST_CAP && *first_fault == 0) *first_fault = 2;
                dst++;
                init[r++] = true;
                r &= (N - 1);
            }
        }
    }
    *final_dst = dst;
}

int main(int argc, char **argv) {
    uint8_t buf[16];
    int n = argc - 1;
    for (int i = 0; i < n; i++) buf[i] = (uint8_t)atoi(argv[i + 1]);
    int ff = 0, fd = 0;
    run_lzss(buf, (uint32_t)n, &ff, &fd);
    printf("%d %d\n", ff, fd);
    return 0;
}
"""
    samples = [
        bytes([0x04, 0x00, 0x0f, 0x00, 0x02, 0x41] + [0] * 9),  # 18 + 5 + literal -> line 36 OOB!
        bytes([0x00, 0x00, 0x0f, 0x00, 0x0f] + [0] * 10),       # 18 + 18 -> line 46 OOB!
        bytes([0x00, 0xee, 0xf0] + [0] * 12),                   # offset 0xfee = 4078 -> uninit read!
        bytes([0xff] + [65] * 8 + [0xff] + [66] * 5),           # all literals (13 bytes) -> fault 0!
        bytes.fromhex("ff42756666616c6f200962eff4eef4"),        # book klee_lzss1 witness -> fault 0, dst 23!
    ]
    with tempfile.TemporaryDirectory(prefix="native-lzss-") as td:
        cfile = Path(td) / "lzss_test.c"
        exe = Path(td) / "lzss_test"
        cfile.write_text(code)
        subprocess.run(["gcc", "-O2", "-o", str(exe), str(cfile)], check=True)
        for s in samples:
            r = subprocess.run([str(exe), *[str(b) for b in s]], capture_output=True, text=True, check=True)
            c_ff, c_fd = map(int, r.stdout.strip().split())
            py_ff, py_fd = simulate_lzss_faults(s)
            assert (c_ff, c_fd) == (py_ff, py_fd), f"LZSS mismatch on {s.hex()}: C={(c_ff,c_fd)} py={(py_ff,py_fd)}"
    print(f"Native C decompress_lzss verified against Python oracle ({len(samples)} cases)")


if __name__ == "__main__":
    raw = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SAT_SMT_SOURCES")
    if not raw:
        raise SystemExit("Usage: python3 wave6c_native.py /path/to/current_tree (or set SAT_SMT_SOURCES)")
    native_klee = Path(raw) / "KLEE"
    check_native_strtodx(native_klee)
    check_native_calc(native_klee)
    check_native_lzss()
    print("ALL KLEE C NATIVE REPLAYS PASSED!")
