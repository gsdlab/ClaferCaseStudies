"""Native source replays for Chapter 13 (CRC): KLEE/CBMC C witnesses and CRC_cracker.py."""
from __future__ import annotations

import contextlib
import hashlib
import io
import re
import subprocess
import tempfile
from pathlib import Path

from harness.common import require
from harness.problems.crc import (
    EXPECTED_CRC16_SOURCE_UNTIED_POLYS,
    EXPECTED_CRC64_ISO_1SAMPLE,
    HEAD_BYTES,
    TAIL_BYTES,
    crc64_ecma,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_crc64_c(path: Path) -> dict:
    """Compile unmodified crc64() from CRC/KLEE/klee_CRC64.c and check all 5 published witnesses."""
    p_k1 = path
    p_k2 = path.parent / "klee_CRC64_v2.c"
    p_ku = path.parent / "klee_CRC64_undisciplined.c"
    p_kz = path.parent / "klee_CRC64_zero.c"
    p_c3 = path.parents[1] / "CBMC/CBMC_crc64_find_3.c"
    require(all(p.exists() for p in (p_k1, p_k2, p_ku, p_kz, p_c3)), "Missing CRC KLEE/CBMC sources")

    src = p_k1.read_text()
    # Extract verbatim crc64() function before int main() and omit #include "klee.h"
    main_idx = src.find("int main()")
    require(main_idx > 0, "Could not locate main() in klee_CRC64.c")
    fn_src = src[:main_idx].replace('#include "klee.h"', "#include <assert.h>")

    driver = fn_src + r"""
int main(void) {
    unsigned char w1[] = "Hello, world!.. xnzhtcktymchxy ... and goodbye";
    assert(crc64(0, w1, 46) == 0x12345678abcdef12ULL);

    unsigned char w2[] = "Hello, world!.. \r\xc6\x98\x14\x05\xd2X\xef\xc2^\r\x01\x1b\xc9 ... and goodbye";
    uint64_t mid = 0;
    memcpy(&mid, w2 + 16, 8);
    assert(mid == 0xef58d2051498c60dULL);
    assert(crc64(0, w2, 46) == mid);

    unsigned char wu[] = "undisciplined";
    assert(crc64(0, wu, 13) == 0x811265a32d6ac13aULL);

    unsigned char wz[] = "adnwsskbroggni";
    assert(crc64(0, wz, 14) == 0ULL);

    unsigned char wh[] = "8493a5648600c495";
    assert(crc64(0, wh, 16) == 0ULL);
    return 0;
}
"""
    with tempfile.TemporaryDirectory(prefix="clafer-crc64-") as td:
        cfile = Path(td) / "crc64_test.c"
        exe = Path(td) / "crc64_test"
        cfile.write_text(driver)
        subprocess.run(["cc", "-O2", "-o", str(exe), str(cfile)], check=True, capture_output=True)
        subprocess.run([str(exe)], check=True, capture_output=True)

    # Cross-check independent Python oracle on all 5 witnesses
    require(crc64_ecma(HEAD_BYTES + b"xnzhtcktymchxy" + TAIL_BYTES) == 0x12345678ABCDEF12, "alter1 oracle mismatch")
    v2 = HEAD_BYTES + b"\r\xc6\x98\x14\x05\xd2X\xef\xc2^\r\x01\x1b\xc9" + TAIL_BYTES
    require(crc64_ecma(v2) == int.from_bytes(v2[16:24], "little") == 0xEF58D2051498C60D, "alter2 oracle mismatch")
    require(crc64_ecma(b"undisciplined") == 0x811265A32D6AC13A, "undisciplined oracle mismatch")
    require(crc64_ecma(b"adnwsskbroggni") == 0, "zero14 oracle mismatch")
    require(crc64_ecma(b"8493a5648600c495") == 0, "hex16 oracle mismatch")

    return {
        "case": "crc64-c",
        "status": "passed",
        "source_sha256": _sha256(p_k1),
        "v2_sha256": _sha256(p_k2),
        "undisciplined_sha256": _sha256(p_ku),
        "zero_sha256": _sha256(p_kz),
        "cbmc_hex16_sha256": _sha256(p_c3),
        "witnesses_verified": 5,
        "adaptation": "Compiled unmodified crc64() from klee_CRC64.c with cc (omitting klee.h) and verified all 5 published KLEE/CBMC witnesses.",
    }


def _run_cracker_knob(code: str, width: int, samples: list[str], must_be: list[int]) -> list[int]:
    """Run CRC_cracker.py with only the commented knob block selected."""
    default_block = (
        'width=32\n'
        'samples=["\\x01", "\\x02"]\n'
        'must_be=[0xA505DF1B, 0x3C0C8EA1]\n'
        'sample_len=1'
    )
    require(default_block in code, "Could not locate default knob block in CRC_cracker.py")
    replacement = (
        f"width={width}\n"
        f"samples={samples!r}\n"
        f"must_be={must_be!r}\n"
        f"sample_len={len(samples[0])}"
    )
    patched = code if (width == 32 and samples == ["\x01", "\x02"] and must_be == [0xA505DF1B, 0x3C0C8EA1]) else code.replace(default_block, replacement, 1)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(patched, "CRC_cracker.py", "exec"), {"__name__": "__main__"})
    out = buf.getvalue()
    polys = [int(m.group(1), 16) for m in re.finditer(r"poly=0x([0-9a-f]+)", out)]
    m_tot = re.search(r"total results (\d+)", out)
    require(m_tot is not None and int(m_tot.group(1)) == len(polys), f"Unexpected CRC_cracker output: {out}")
    return polys


def check_crc_cracker(path: Path) -> dict:
    """Replay CRC_cracker.py across default and printed book knobs, plus reference C/Python CRC64 sources."""
    p_jones = path.parent / "crc64_jones.c"
    p_xz = path.parent / "crc64_xz.c"
    p_iso = path.parent / "recipe-259177-1.py"
    require(all(p.exists() for p in (path, p_jones, p_xz, p_iso)), "Missing CRC/cracker sources")

    code = path.read_text()

    # 1. Default unmodified CRC-32 knob
    p32 = _run_cracker_knob(code, 32, ["\x01", "\x02"], [0xA505DF1B, 0x3C0C8EA1])
    require(p32 == [0xEDB88320], f"Default CRC-32 knob mismatch: {p32}")

    # 2. Printed CRC-16 knob (reproduces 9-solution untied-sample bug on p. 363)
    p16 = _run_cracker_knob(code, 16, ["\x01", "\x02"], [0xC0C1, 0xC181])
    require(len(p16) == 9 and set(p16) == EXPECTED_CRC16_SOURCE_UNTIED_POLYS,
            f"CRC-16 untied knob mismatch: {len(p16)}")

    # 3. Printed CRC-16 Modbus knob
    p16m = _run_cracker_knob(code, 16, ["\x01", "\x02"], [0x807E, 0x813E])
    require(p16m == [0xA001], f"CRC-16 Modbus knob mismatch: {p16m}")

    # 4. Printed CRC-64-ISO 1-sample knob (all 21 solutions on p. 364)
    p64_1 = _run_cracker_knob(code, 64, ["\x01"], [0x01B0000000000000])
    require(len(p64_1) == 21 and set(p64_1) == {row[0] for row in EXPECTED_CRC64_ISO_1SAMPLE},
            f"CRC-64-ISO 1-sample knob mismatch: {len(p64_1)}")

    # 5. Compile and run crc64_jones.c, crc64_xz.c, and recipe-259177-1.py to verify sample vectors
    with tempfile.TemporaryDirectory(prefix="clafer-crc-ref-") as td:
        for label, src_c, expect in (
            ("jones", p_jones, ("7ad870c830358979", "f5b0e190606b12f2")),
            ("xz", p_xz, ("ac83edcd67c06036", "eb299724cc279f02")),
        ):
            exe = Path(td) / label
            subprocess.run(["cc", "-O2", "-o", str(exe), str(src_c)], check=True, capture_output=True)
            res = subprocess.run([str(exe)], check=True, capture_output=True, text=True)
            for token in expect:
                require(token in res.stdout.lower(), f"Expected {token} in {label} output: {res.stdout}")

    iso_buf = io.StringIO()
    with contextlib.redirect_stdout(iso_buf):
        exec(compile(p_iso.read_text(), str(p_iso), "exec"), {"__name__": "__main__"})
    iso_out = iso_buf.getvalue()
    require("01B0000000000000" in iso_out and "0360000000000000" in iso_out,
            f"Unexpected recipe-259177-1.py output: {iso_out}")

    return {
        "case": "crc-cracker",
        "status": "passed",
        "source_sha256": _sha256(path),
        "jones_sha256": _sha256(p_jones),
        "xz_sha256": _sha256(p_xz),
        "iso_sha256": _sha256(p_iso),
        "source_discrepancy": "CRC_cracker.py lines 123 & 136-140 leave init and (XORout, ReflectOut) untied across samples, causing 8 spurious extra CRC-16 solutions out of 9 printed on p. 363.",
        "adaptation": "Executed unchanged CRC_cracker.py for default CRC-32 plus selected commented knobs (CRC-16, Modbus, CRC-64-ISO 1-sample); compiled crc64_jones.c/crc64_xz.c and ran recipe-259177-1.py.",
    }
