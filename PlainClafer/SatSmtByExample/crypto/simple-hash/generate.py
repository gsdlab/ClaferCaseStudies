"""Generate 100% pure-Boolean Clafer bit-circuit models for SSBE 19.2.7 (crypto/hash/1.py..5.py).

Models the exact 64-bit hash function from crypto/hash/1.py..5.py:
  i1   = (inp * C1) mod 2^64
  i2   = rotr64(i1, i1 & 0xF)
  i3   = i2 ^ C2
  i4   = rotl64(i3, i3 & 0xF)
  i5   = (i4 + C3) mod 2^64
  outp = rotl64(i5, i5 % 60)

Zero 64-bit LIA variables: uses a balanced shift-and-add tree for constant * C1,
logarithmic barrel shifters for all three variable rotations, ripple-carry + C3,
and a 4-level binary tree of end-around-carry 4-bit mod-15 adders + exact mod-60
LUT for i5 % 60 (using 2^4 == 1 mod 15).
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

C1 = 0x5D7E0D1F2E0F1F84
C2 = 0x388D76AEE8CB1500
C3 = 0xD2E9EE7E83C4285B
TARGET_OUT = 10816636949158156260  # 0x961C69FF0AEFD7E4


def _emit_add64(lines: list[str], a: list[str | None], b: list[str | None], out_name: str, cid: str) -> list[str | None]:
    """Emit 64-bit modular ripple-carry adder for bit-expr lists (None means constant 0)."""
    lines.append(f"  {out_name} : Word64")
    res: list[str | None] = []
    carry: str | None = None
    for j in range(64):
        aj, bj = a[j], b[j]
        oj = f"{out_name}.b{j}"
        if aj is None and bj is None and carry is None:
            lines.append(f"  [ no {oj} ]")
            res.append(None)
            carry = None
        elif aj is None and bj is None:
            lines.append(f"  [ {oj} <=> {carry} ]")
            res.append(oj)
            carry = None
        elif (aj is None) ^ (bj is None):
            x = aj if aj is not None else bj
            if carry is None:
                lines.append(f"  [ {oj} <=> {x} ]")
                res.append(oj)
                carry = None
            else:
                lines.append(f"  [ {oj} <=> ({x} <=> !{carry}) ]")
                res.append(oj)
                if j < 63:
                    cn = f"{cid}_{j}"
                    lines.append(f"  {cn} ?")
                    lines.append(f"  [ {cn} <=> ({x} && {carry}) ]")
                    carry = cn
        else:
            # Both aj and bj are non-None
            if carry is None:
                lines.append(f"  [ {oj} <=> ({aj} <=> !{bj}) ]")
                res.append(oj)
                if j < 63:
                    cn = f"{cid}_{j}"
                    lines.append(f"  {cn} ?")
                    lines.append(f"  [ {cn} <=> ({aj} && {bj}) ]")
                    carry = cn
            else:
                lines.append(f"  [ {oj} <=> (({aj} <=> {bj}) <=> {carry}) ]")
                res.append(oj)
                if j < 63:
                    cn = f"{cid}_{j}"
                    lines.append(f"  {cn} ?")
                    lines.append(f"  [ {cn} <=> (({aj} && {bj}) || ({aj} && {carry}) || ({bj} && {carry})) ]")
                    carry = cn
    return res


def _emit_barrel_rot(lines: list[str], src: str, dst: str, shift_bits: list[str], right: bool) -> None:
    cur = src
    n_stages = len(shift_bits)
    for stage, sbit in enumerate(shift_bits):
        amt = 1 << stage
        nxt = dst if stage == n_stages - 1 else f"{dst}_s{stage}"
        if nxt != dst:
            lines.append(f"  {nxt} : Word64")
        for j in range(64):
            src_j = (j + amt) % 64 if right else (j - amt) % 64
            lines.append(f"  [ {nxt}.b{j} <=> (({sbit} && {cur}.b{src_j}) || (!{sbit} && {cur}.b{j})) ]")
        cur = nxt


def _emit_mod15_add4(lines: list[str], a: list[str], b: list[str], name: str) -> list[str]:
    """Add two 4-bit values mod 15 using end-around carry (0..15 -> 0..15, where 15 == 0 mod 15)."""
    # First 4-bit add: s0..s3 + cout
    for k in range(4):
        lines.append(f"  {name}_s{k} ?")
    for k in range(1, 5):
        lines.append(f"  {name}_c{k} ?")
    # bit 0
    lines.append(f"  [ {name}_s0 <=> ({a[0]} <=> !{b[0]}) ]")
    lines.append(f"  [ {name}_c1 <=> ({a[0]} && {b[0]}) ]")
    for k in range(1, 4):
        lines.append(f"  [ {name}_s{k} <=> (({a[k]} <=> {b[k]}) <=> {name}_c{k}) ]")
        lines.append(
            f"  [ {name}_c{k+1} <=> (({a[k]} && {b[k]}) || ({a[k]} && {name}_c{k}) || ({b[k]} && {name}_c{k})) ]"
        )
    # End-around carry: add c4 (1 bit) to s0..s3; note max sum is 15+15=30 -> s=14, c4=1 -> 14+1=15 (no second carry!).
    out = []
    for k in range(4):
        lines.append(f"  {name}_o{k} ?")
        out.append(f"{name}_o{k}")
    for k in range(1, 4):
        lines.append(f"  {name}_e{k} ?")
    lines.append(f"  [ {name}_o0 <=> ({name}_s0 <=> !{name}_c4) ]")
    lines.append(f"  [ {name}_e1 <=> ({name}_s0 && {name}_c4) ]")
    for k in range(1, 4):
        lines.append(f"  [ {name}_o{k} <=> ({name}_s{k} <=> !{name}_e{k}) ]")
        if k < 3:
            lines.append(f"  [ {name}_e{k+1} <=> ({name}_s{k} && {name}_e{k}) ]")
    return out


def _base_hash_model() -> str:
    lines = [
        "//# OPTIONS --minint=0 --maxint=4",
        "// SSBE 19.2.7 (crypto/hash/1.py..5.py): 100% pure-Boolean 64-bit hash bit-circuit.",
        "// Balanced shift-add tree for *C1, logarithmic barrel rotations, ripple-carry +C3,",
        "// and 4-bit end-around-carry mod-15 tree + CRT LUT for i5 % 60.",
        "",
        "abstract Word64",
    ]
    for b in range(64):
        lines.append(f"  b{b} ?")
    lines += [
        "",
        "hash",
        "  inpW : Word64",
        "  i2W : Word64",
        "  i3W : Word64",
        "  i4W : Word64",
        "  i5W : Word64",
        "  outW : Word64",
        "",
        "  // Step 1: i1W = (inpW * C1) mod 2^64 via balanced binary shift-add tree",
    ]
    # Build shifted operands for each set bit of C1
    shifts = [k for k in range(64) if (C1 >> k) & 1]
    layer: list[list[str | None]] = [
        [None if j < k else f"inpW.b{j - k}" for j in range(64)]
        for k in shifts
    ]
    add_idx = 0
    while len(layer) > 1:
        nxt: list[list[str | None]] = []
        for i in range(0, len(layer), 2):
            if i + 1 < len(layer):
                is_final = (len(layer) == 2)
                wname = "i1W" if is_final else f"m_{add_idx}"
                nxt.append(_emit_add64(lines, layer[i], layer[i + 1], wname, f"mc{add_idx}"))
                add_idx += 1
            else:
                nxt.append(layer[i])
        layer = nxt

    lines += ["", "  // Step 2: i2W = rotr64(i1W, i1W & 0xF)"]
    _emit_barrel_rot(lines, "i1W", "i2W", [f"i1W.b{k}" for k in range(4)], right=True)

    lines += ["", "  // Step 3: i3W = i2W ^ C2"]
    for j in range(64):
        if (C2 >> j) & 1:
            lines.append(f"  [ i3W.b{j} <=> !i2W.b{j} ]")
        else:
            lines.append(f"  [ i3W.b{j} <=> i2W.b{j} ]")

    lines += ["", "  // Step 4: i4W = rotl64(i3W, i3W & 0xF)"]
    _emit_barrel_rot(lines, "i3W", "i4W", [f"i3W.b{k}" for k in range(4)], right=False)

    lines += ["", "  // Step 5: i5W = (i4W + C3) mod 2^64"]
    for j in range(65):
        lines.append(f"  addC{j} ?")
    lines.append("  [ no addC0 ]")
    for j in range(64):
        if ((C3 >> j) & 1) == 0:
            lines.append(f"  [ i5W.b{j} <=> (i4W.b{j} <=> !addC{j}) ]")
            lines.append(f"  [ addC{j+1} <=> (i4W.b{j} && addC{j}) ]")
        else:
            lines.append(f"  [ i5W.b{j} <=> (i4W.b{j} <=> addC{j}) ]")
            lines.append(f"  [ addC{j+1} <=> (i4W.b{j} || addC{j}) ]")

    lines += [
        "",
        "  // Step 6: r5 = i5 % 60 via 4-level end-around-carry mod-15 nibble tree + CRT bit LUT",
    ]
    nibs = [[f"i5W.b{n*4+b}" for b in range(4)] for n in range(16)]
    m_idx = 0
    while len(nibs) > 1:
        nxt_nibs = []
        for i in range(0, len(nibs), 2):
            nxt_nibs.append(_emit_mod15_add4(lines, nibs[i], nibs[i + 1], f"n{m_idx}"))
            m_idx += 1
        nibs = nxt_nibs
    m15 = nibs[0]  # 4 bits representing i5 % 15 (with 15 = 1111 mapped to 0)
    # Normalize 15 (1111) -> 0 (0000): is15 = m15[0] && m15[1] && m15[2] && m15[3]
    lines.append("  m15is15 ?")
    lines.append(f"  [ m15is15 <=> ({m15[0]} && {m15[1]} && {m15[2]} && {m15[3]}) ]")
    for k in range(4):
        lines.append(f"  rem15b{k} ?")
        lines.append(f"  [ rem15b{k} <=> ({m15[k]} && !m15is15) ]")
    # CRT map: 6-bit r5 = (16 * rem15 + 45 * rem4) % 60 directly via 60-entry DNF over (rem15b0..3, i5W.b0..1)!
    # Notice 16*rem15 + 45*rem4 is deterministic for each of the 60 pairs (rem15 in 0..14, rem4 in 0..3).
    for k in range(6):
        lines.append(f"  r5b{k} ?")
    # Notice r5b0 <=> i5W.b0 and r5b1 <=> i5W.b1 ALWAYS (since r5 == i5 mod 4)!
    lines.append("  [ r5b0 <=> i5W.b0 ]")
    lines.append("  [ r5b1 <=> i5W.b1 ]")
    # For r5b2..r5b5, emit exact DNF over (rem15 in 0..14, rem4 in 0..3)
    def match_pair(r15: int, r4: int) -> str:
        t = [f"rem15b{b}" if ((r15 >> b) & 1) else f"!rem15b{b}" for b in range(4)]
        t += [f"i5W.b{b}" if ((r4 >> b) & 1) else f"!i5W.b{b}" for b in range(2)]
        return "(" + " && ".join(t) + ")"

    for bit in range(2, 6):
        true_cases = [
            match_pair(r15, r4)
            for r15 in range(15)
            for r4 in range(4)
            if (((16 * r15 + 45 * r4) % 60) >> bit) & 1
        ]
        lines.append(f"  [ r5b{bit} <=> (" + " || ".join(true_cases) + ") ]")

    lines += ["", "  // outW = rotl64(i5W, r5)"]
    _emit_barrel_rot(lines, "i5W", "outW", [f"r5b{k}" for k in range(6)], right=False)
    return "\n".join(lines) + "\n"


def _fix_word64(prefix: str, val: int) -> str:
    return "\n".join(f"[ {prefix}.b{j} ]" if ((val >> j) & 1) else f"[ no {prefix}.b{j} ]" for j in range(64)) + "\n"


def generated() -> dict[str, str]:
    low32_eq = "\n".join(f"[ hash.outW.b{j} <=> hash.inpW.b{j} ]" for j in range(32)) + "\n"
    low16_1234 = "\n".join(
        f"[ hash.outW.b{j} ]" if ((0x1234 >> j) & 1) else f"[ no hash.outW.b{j} ]"
        for j in range(16)
    ) + "\n"
    return {
        "simple-hash.cfr": _base_hash_model(),
        "hash-preimage-all16.cfr": (
            "//# OPTIONS --import=simple-hash.cfr\n"
            "// crypto/hash/1.py..3.py: Enumerate ALL 16 preimages of 10816636949158156260 (incl. 1234567890).\n"
            + _fix_word64("hash.outW", TARGET_OUT)
        ),
        "hash-low32-fixed.cfr": (
            "//# OPTIONS --import=simple-hash.cfr\n"
            "// crypto/hash/4.py: Find an input/output pair with equal lower 32 bits.\n"
            + low32_eq
        ),
        "hash-low32-1234.cfr": (
            "//# OPTIONS --import=simple-hash.cfr\n"
            "// crypto/hash/5.py: Find an input/output pair with equal lower 32 bits ending in 0x1234.\n"
            + low32_eq
            + low16_1234
        ),
    }


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} pure-Boolean simple-hash files in {ROOT}")
