"""Generate Chapter 15.2.4 (TAOCP 7.1.3 Ex 203, MMIX MOR hex converter & sketching) Clafer models."""
from __future__ import annotations

from pathlib import Path

KNUTH = (0x0008000400020001, 0x0F0F0F0F0F0F0F0F, 0x0606060606060606, 0x0000002700000000, 0x2A2A2A2A2A2A2A2A)
CHECK_C_ALT = (0x0008000400020001, 0x0F0F0F0F0F0F0F0F, 0x56D656D616969616, 0x0000411A00000000, 0xBF3FBF3FFF7F8000)


def _bit(val: int, pos: int) -> bool:
    return bool((val >> pos) & 1)


def _emit_add64(lines: list[str], a_bits: list[str | bool], b_bits: list[str | bool], prefix: str) -> list[str]:
    out = []
    carry: str | bool = False
    for i in range(64):
        s_name = f"{prefix}_s{i}"
        lines.append(f"    {s_name} ?")
        out.append(s_name)
        a, b = a_bits[i], b_bits[i]

        def fmt(v: str | bool) -> str:
            return ("1 = 1" if v else "1 = 0") if isinstance(v, bool) else v

        def xor2(u: str | bool, v: str | bool) -> str | bool:
            if isinstance(u, bool) and isinstance(v, bool):
                return u ^ v
            if isinstance(u, bool):
                return f"!({v})" if u else v
            if isinstance(v, bool):
                return f"!({u})" if v else u
            return f"(({u}) <=> !({v}))"

        def and2(u: str | bool, v: str | bool) -> str | bool:
            if u is False or v is False:
                return False
            if u is True:
                return v
            if v is True:
                return u
            return f"({u} && {v})"

        ab_xor = xor2(a, b)
        sum_expr = xor2(ab_xor, carry)
        if isinstance(sum_expr, bool):
            lines.append(f"    [ {s_name} ]" if sum_expr else f"    [ !{s_name} ]")
        else:
            lines.append(f"    [ {s_name} <=> ({sum_expr}) ]")

        if i < 63:
            c1 = and2(a, b)
            c2 = and2(carry, ab_xor)
            if c1 is True or c2 is True:
                carry = True
            elif c1 is False and c2 is False:
                carry = False
            elif c1 is False:
                c_name = f"{prefix}_c{i}"
                lines.append(f"    {c_name} ?")
                lines.append(f"    [ {c_name} <=> ({c2}) ]")
                carry = c_name
            elif c2 is False:
                c_name = f"{prefix}_c{i}"
                lines.append(f"    {c_name} ?")
                lines.append(f"    [ {c_name} <=> ({c1}) ]")
                carry = c_name
            else:
                c_name = f"{prefix}_c{i}"
                lines.append(f"    {c_name} ?")
                lines.append(f"    [ {c_name} <=> (({c1}) || ({c2})) ]")
                carry = c_name
    return out


def _mor_const_rhs(x_bits: list[str | bool], z_const: int) -> list[str | bool]:
    # MOR(x, z_const): byte i, bit j = OR_k (x[k*8 + j] & z[i*8 + k])
    res: list[str | bool] = []
    for byte in range(8):
        for bit in range(8):
            terms = []
            always_true = False
            for k in range(8):
                if _bit(z_const, byte * 8 + k):
                    xb = x_bits[k * 8 + bit]
                    if xb is True:
                        always_true = True
                        break
                    if xb is not False:
                        terms.append(xb)
            if always_true:
                res.append(True)
            elif not terms:
                res.append(False)
            elif len(terms) == 1:
                res.append(terms[0])
            else:
                res.append("(" + " || ".join(terms) + ")")
    return res


def _mor_const_lhs(y_const: int, z_bits: list[str | bool]) -> list[str | bool]:
    # MOR(y_const, z): byte i, bit j = OR_k (y[k*8 + j] & z[i*8 + k])
    res: list[str | bool] = []
    for byte in range(8):
        for bit in range(8):
            terms = []
            always_true = False
            for k in range(8):
                if _bit(y_const, k * 8 + bit):
                    zb = z_bits[byte * 8 + k]
                    if zb is True:
                        always_true = True
                        break
                    if zb is not False:
                        terms.append(zb)
            if always_true:
                res.append(True)
            elif not terms:
                res.append(False)
            elif len(terms) == 1:
                res.append(terms[0])
            else:
                res.append("(" + " || ".join(terms) + ")")
    return res


def render_mor_64bit(consts: tuple[int, int, int, int, int], fix_x: int | None, comment: str) -> str:
    a, b, c, d, e = consts
    lines = [
        f"// {comment}",
        "Mor64",
    ]
    for i in range(32):
        lines.append(f"    x_{i} ?")
    if fix_x is not None:
        for i in range(32):
            lines.append(f"    [ x_{i} ]" if _bit(fix_x, i) else f"    [ !x_{i} ]")

    x64: list[str | bool] = [f"x_{i}" for i in range(32)] + [False] * 32
    # t1 = MOR(x, a)
    t1 = _mor_const_rhs(x64, a)
    # s1 = t1 << 4
    s1: list[str | bool] = [False] * 4 + t1[:60]
    # t2 = (s1 ^ t1) & b
    t2: list[str | bool] = []
    for i in range(64):
        if not _bit(b, i):
            t2.append(False)
            continue
        u, v = s1[i], t1[i]
        if isinstance(u, bool) and isinstance(v, bool):
            t2.append(u ^ v)
        elif isinstance(u, bool):
            t2.append(f"!({v})" if u else v)
        elif isinstance(v, bool):
            t2.append(f"!({u})" if v else u)
        else:
            nm = f"t2_{i}"
            lines.append(f"    {nm} ?")
            lines.append(f"    [ {nm} <=> (({u}) <=> !({v})) ]")
            t2.append(nm)
    # t3 = t2 + c
    t3 = _emit_add64(lines, t2, [_bit(c, i) for i in range(64)], "a1")
    # s2 = MOR(d, t3)
    s2_raw = _mor_const_lhs(d, t3)
    s2: list[str | bool] = []
    for i, expr in enumerate(s2_raw):
        if isinstance(expr, bool):
            s2.append(expr)
        else:
            nm = f"s2_{i}"
            lines.append(f"    {nm} ?")
            lines.append(f"    [ {nm} <=> ({expr}) ]")
            s2.append(nm)
    # t4 = t3 + e
    t4 = _emit_add64(lines, t3, [_bit(e, i) for i in range(64)], "a2")
    # y = t4 + s2
    y = _emit_add64(lines, t4, s2, "y")

    # Reference method2(x): byte k = ASCII(nibble k) where 0..9 -> 0x30+n, 10..15 -> 0x61+n-10
    diffs = []
    for nib in range(8):
        b0, b1, b2, b3 = f"x_{nib*4}", f"x_{nib*4+1}", f"x_{nib*4+2}", f"x_{nib*4+3}"
        # gt9 <=> b3 && (b2 || b1)
        gt = f"gt_{nib}"
        lines.append(f"    {gt} ?")
        lines.append(f"    [ {gt} <=> ({b3} && ({b2} || {b1})) ]")
        # Exact boolean truth table for each of the 8 ASCII output bits of nibble -> '0'..'9','a'..'f'
        for bit in range(8):
            ref_nm = f"ref_{nib}_{bit}"
            lines.append(f"    {ref_nm} ?")
            # Build exact minterm disjunction over 16 nibbles
            on = []
            for v in range(16):
                asc = (0x30 + v) if v <= 9 else (0x61 + v - 10)
                if (asc >> bit) & 1:
                    lits = [
                        b0 if (v & 1) else f"!{b0}",
                        b1 if (v & 2) else f"!{b1}",
                        b2 if (v & 4) else f"!{b2}",
                        b3 if (v & 8) else f"!{b3}",
                    ]
                    on.append("(" + " && ".join(lits) + ")")
            if not on:
                lines.append(f"    [ !{ref_nm} ]")
            elif len(on) == 16:
                lines.append(f"    [ {ref_nm} ]")
            else:
                lines.append(f"    [ {ref_nm} <=> ({' || '.join(on)}) ]")
            diffs.append(f"({y[nib*8 + bit]} <=> !{ref_nm})")

    if fix_x is not None:
        # Consistency: assert y == ref on concrete x
        for nib in range(8):
            for bit in range(8):
                lines.append(f"    [ {y[nib*8 + bit]} <=> ref_{nib}_{bit} ]")
    else:
        # Equivalence check across ALL 2^32 inputs: search for any differing output bit -> UNSAT!
        lines.append(f"    [ {' || '.join(diffs)} ]")
    return "\n".join(lines) + "\n"


def render_mor_sketch_byte() -> str:
    # Program synthesis by sketching (SSBE 15.2.4 v2.py):
    # With a = 0x0008000400020001 and b = 0x0f0f... (each byte holds nibble n in 0..15),
    # synthesize byte-uniform constants (c_byte, d_row4, e_byte) in 0..255 such that
    # for EVERY nibble n in 0..15 (no inter-byte carry, i.e., n + c_byte < 256 and
    # (n + c_byte) + e_byte + (d_row4 if bit4(n + c_byte) else 0) == ascii(n) mod 256):
    # Notice Knuth's (c=0x06, d_row4=0x27, e=0x2a) is a solution!
    lines = [
        "//# OPTIONS --minint=0 --maxint=512",
        "// SSBE 15.2.4 (TAOCP 7.1.3 Ex 203 sketching): synthesize byte-uniform (c, d_row4, e) over all 16 nibbles.",
        "MorSketch",
        "    cByte -> integer",
        "        [ this >= 0 && this <= 255 ]",
        "    dRow4 -> integer",
        "        [ this >= 0 && this <= 255 ]",
        "    eByte -> integer",
        "        [ this >= 0 && this <= 255 ]",
    ]
    for n in range(16):
        asc = (0x30 + n) if n <= 9 else (0x61 + n - 10)
        # Decompose t = n + cByte (require < 256 so no carry into next byte!) into 16*hi + lo,
        # bit4 = (hi % 2) == 1 (modeled cleanly via hi = 2*q + bit4!).
        lines.extend([
            f"    t_{n} -> integer",
            f"        [ this = {n} + cByte && this <= 255 ]",
            f"    q_{n} -> integer",
            "        [ this >= 0 && this <= 7 ]",
            f"    lo_{n} -> integer",
            "        [ this >= 0 && this <= 15 ]",
            f"    bit4_{n} ?",
            f"    [ t_{n} = 32 * q_{n} + (if bit4_{n} then 16 else 0) + lo_{n} ]",
            # Total ASCII output with no carry out of byte (exact match without cross-byte carry):
            f"    [ t_{n} + eByte + (if bit4_{n} then dRow4 else 0) = {asc} ]",
        ])
    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "mor-knuth-consistency.cfr": render_mor_64bit(
            KNUTH, 0xDEADBEEF,
            "SSBE 15.2.4 consistency: Knuth 64-bit MOR hex converter on x=0xdeadbeef -> 'deadbeef'.",
        ),
        "mor-knuth-64bit-equiv.cfr": render_mor_64bit(
            KNUTH, None,
            "SSBE 15.2.4 (check.c Knuth constants): full 64-bit MOR equivalence over all 2^32 inputs (UNSAT).",
        ),
        "mor-alt-64bit-equiv.cfr": render_mor_64bit(
            CHECK_C_ALT, None,
            "SSBE 15.2.4 (check.c Z3-synthesized alternative constants): full 64-bit equivalence over all 2^32 inputs (UNSAT).",
        ),
        "mor-sketch-byte.cfr": render_mor_sketch_byte(),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
