#!/usr/bin/env python3
"""Generate Chapter 5 (Verification) Clafer models for SAT/SMT by Example."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1
MOD32 = 1 << 32


# ---------------------------------------------------------------------------
# Bitwise circuit helpers (pure optional-feature Boolean logic)
# ---------------------------------------------------------------------------

def xor2(a: str, b: str) -> str:
    return f"!({a} <=> {b})"


def xor3(a: str, b: str, c: str) -> str:
    return f"(({a} <=> {b}) <=> {c})"


def maj3(a: str, b: str, c: str) -> str:
    return f"(({a} && {b}) || ({c} && ({a} || {b})))"


def bit_add_constraints(
    width: int,
    a_exprs: list[str],
    b_exprs: list[str],
    s_prefix: str,
    c_prefix: str,
    *,
    carry_in: str | None = None,
    keep_carry_out: bool = False,
) -> tuple[list[str], list[str]]:
    """Emit optional-bit declarations and constraints for `s = a + b (+ cin)`."""
    decls: list[str] = []
    cons: list[str] = []
    for i in range(width):
        decls.append(f"  {s_prefix}{i} ?")
        if i < width - 1 or keep_carry_out:
            decls.append(f"  {c_prefix}{i} ?")
    for i in range(width):
        ae = a_exprs[i]
        be = b_exprs[i]
        cin = carry_in if i == 0 else f"{c_prefix}{i - 1}"
        if cin is None:
            if ae == "0" and be == "0":
                cons.append(f"  [ !{s_prefix}{i} ]")
                if i < width - 1 or keep_carry_out:
                    cons.append(f"  [ !{c_prefix}{i} ]")
            elif ae == "0":
                cons.append(f"  [ {s_prefix}{i} <=> {be} ]")
                if i < width - 1 or keep_carry_out:
                    cons.append(f"  [ !{c_prefix}{i} ]")
            elif be == "0":
                cons.append(f"  [ {s_prefix}{i} <=> {ae} ]")
                if i < width - 1 or keep_carry_out:
                    cons.append(f"  [ !{c_prefix}{i} ]")
            else:
                cons.append(f"  [ {s_prefix}{i} <=> {xor2(ae, be)} ]")
                if i < width - 1 or keep_carry_out:
                    cons.append(f"  [ {c_prefix}{i} <=> ({ae} && {be}) ]")
        else:
            if ae == "0" and be == "0":
                cons.append(f"  [ {s_prefix}{i} <=> {cin} ]")
                if i < width - 1 or keep_carry_out:
                    cons.append(f"  [ !{c_prefix}{i} ]")
            elif ae == "0":
                cons.append(f"  [ {s_prefix}{i} <=> {xor2(be, cin)} ]")
                if i < width - 1 or keep_carry_out:
                    cons.append(f"  [ {c_prefix}{i} <=> ({be} && {cin}) ]")
            elif be == "0":
                cons.append(f"  [ {s_prefix}{i} <=> {xor2(ae, cin)} ]")
                if i < width - 1 or keep_carry_out:
                    cons.append(f"  [ {c_prefix}{i} <=> ({ae} && {cin}) ]")
            else:
                cons.append(f"  [ {s_prefix}{i} <=> {xor3(ae, be, cin)} ]")
                if i < width - 1 or keep_carry_out:
                    cons.append(f"  [ {c_prefix}{i} <=> {maj3(ae, be, cin)} ]")
    return decls, cons


def bit_sub_constraints(
    width: int,
    a_exprs: list[str],
    b_exprs: list[str],
    d_prefix: str,
    br_prefix: str,
    *,
    borrow_in: str | None = None,
) -> tuple[list[str], list[str]]:
    """Emit optional-bit declarations and constraints for `d = a - b (- bin)` (mod 2^width)."""
    decls: list[str] = []
    cons: list[str] = []
    for i in range(width):
        decls.append(f"  {d_prefix}{i} ?")
        if i < width - 1:
            decls.append(f"  {br_prefix}{i} ?")
    for i in range(width):
        ae = a_exprs[i]
        be = b_exprs[i]
        bin_e = borrow_in if i == 0 else f"{br_prefix}{i - 1}"
        if bin_e is None:
            if be == "0":
                cons.append(f"  [ {d_prefix}{i} <=> {ae} ]")
                if i < width - 1:
                    cons.append(f"  [ !{br_prefix}{i} ]")
            else:
                cons.append(f"  [ {d_prefix}{i} <=> {xor2(ae, be)} ]")
                if i < width - 1:
                    cons.append(f"  [ {br_prefix}{i} <=> (!{ae} && {be}) ]")
        else:
            if be == "0":
                cons.append(f"  [ {d_prefix}{i} <=> {xor2(ae, bin_e)} ]")
                if i < width - 1:
                    cons.append(f"  [ {br_prefix}{i} <=> (!{ae} && {bin_e}) ]")
            else:
                cons.append(f"  [ {d_prefix}{i} <=> {xor3(ae, be, bin_e)} ]")
                if i < width - 1:
                    cons.append(f"  [ {br_prefix}{i} <=> ((!{ae} && {be}) || ({bin_e} && (!{ae} || {be}))) ]")
    return decls, cons


def mask_bits(width: int, exprs: list[str], mask: int) -> list[str]:
    return [exprs[i] if ((mask >> i) & 1) else "0" for i in range(width)]


def lshr_bits(width: int, exprs: list[str], shift: int) -> list[str]:
    return [exprs[i + shift] if i + shift < width else "0" for i in range(width)]


def shl_bits(width: int, exprs: list[str], shift: int) -> list[str]:
    return ["0"] * shift + exprs[:width - shift]


def ashr_bits(width: int, exprs: list[str], shift: int) -> list[str]:
    return [exprs[i + shift] if i + shift < width else exprs[width - 1] for i in range(width)]


def swar_popcount_a(width: int, bits: list[str], pfx: str, m1_override: int | None = None) -> tuple[list[str], list[str], list[str]]:
    """Build SWAR popcount_a bit circuit for width in {16, 32, 64}."""
    full_masks = [
        (1, 0x5555555555555555),
        (2, 0x3333333333333333),
        (4, 0x0F0F0F0F0F0F0F0F),
        (8, 0x00FF00FF00FF00FF),
        (16, 0x0000FFFF0000FFFF),
        (32, 0x00000000FFFFFFFF),
    ]
    wmask = (1 << width) - 1
    decls: list[str] = []
    cons: list[str] = []
    cur = list(bits)
    stage = 0
    for sh, mask in full_masks:
        if sh >= width:
            break
        stage += 1
        eff = (m1_override if (sh == 1 and m1_override is not None) else mask) & wmask
        sd, sc = bit_add_constraints(
            width,
            mask_bits(width, cur, eff),
            mask_bits(width, lshr_bits(width, cur, sh), eff),
            f"{pfx}s{stage}_",
            f"{pfx}c{stage}_",
        )
        decls += sd
        cons += sc
        cur = [f"{pfx}s{stage}_{i}" for i in range(width)]
    return decls, cons, cur


def swar_popcount_b64(bits: list[str], pfx: str, mutate_m4: bool = False) -> tuple[list[str], list[str], list[str], list[str]]:
    """Build 64-bit popcount64b circuit; returns (decls, cons, x3_masked, x6_final)."""
    w = 64
    m1 = 0x5555555555555555
    m2 = 0x3333333333333333
    m4 = 0x0F0F0F0F0F0F0F0F ^ (1 if mutate_m4 else 0)
    decls: list[str] = []
    cons: list[str] = []
    d1, c1 = bit_sub_constraints(w, bits, mask_bits(w, lshr_bits(w, bits, 1), m1), f"{pfx}1_", f"{pfx}br1_")
    decls += d1; cons += c1; x1 = [f"{pfx}1_{i}" for i in range(w)]
    d2, c2 = bit_add_constraints(w, mask_bits(w, x1, m2), mask_bits(w, lshr_bits(w, x1, 2), m2), f"{pfx}2_", f"{pfx}c2_")
    decls += d2; cons += c2; x2 = [f"{pfx}2_{i}" for i in range(w)]
    d3, c3 = bit_add_constraints(w, x2, lshr_bits(w, x2, 4), f"{pfx}3_", f"{pfx}c3_")
    decls += d3; cons += c3; x3 = mask_bits(w, [f"{pfx}3_{i}" for i in range(w)], m4)
    d4, c4 = bit_add_constraints(w, x3, lshr_bits(w, x3, 8), f"{pfx}4_", f"{pfx}c4_")
    decls += d4; cons += c4; x4 = [f"{pfx}4_{i}" for i in range(w)]
    d5, c5 = bit_add_constraints(w, x4, lshr_bits(w, x4, 16), f"{pfx}5_", f"{pfx}c5_")
    decls += d5; cons += c5; x5 = [f"{pfx}5_{i}" for i in range(w)]
    d6, c6 = bit_add_constraints(w, x5, lshr_bits(w, x5, 32), f"{pfx}6_", f"{pfx}c6_")
    decls += d6; cons += c6; x6 = [f"{pfx}6_{i}" for i in range(w)]
    return decls, cons, x3, x6


def swar_popcount_c64_from_x3(x3: list[str], pfx: str, mutate_h01: bool = False) -> tuple[list[str], list[str], list[str]]:
    """Build (x3 * h01) >> 56 from stage-3 byte-count vector x3 (h01 = 0x0101010101010101)."""
    w = 64
    decls: list[str] = []
    cons: list[str] = []
    acc = list(x3)
    # h01 adds x3 << (8*k) for k in 1..7; mutation omits k=4 (0x0101010001010101)
    shifts = [8 * k for k in range(1, 8) if not (mutate_h01 and k == 4)]
    for idx, sh in enumerate(shifts, start=1):
        sd, sc = bit_add_constraints(w, acc, shl_bits(w, x3, sh), f"{pfx}m{idx}_", f"{pfx}mc{idx}_")
        decls += sd; cons += sc
        acc = [f"{pfx}m{idx}_{i}" for i in range(w)]
    # Return top 8 bits (acc[56..63])
    return decls, cons, acc[56:64]


# ---------------------------------------------------------------------------
# §5.1 Integer Overflow
# ---------------------------------------------------------------------------

def gen_add_overflow(mode: str, *, use_mul: bool = False) -> str:
    """verif/int_over/1.py & main.tex §5.1.1 (Z3 unbounded ints)."""
    wrap_line = (
        f"  [ out32 = out64 - wrap * {MOD32} ]"
        if use_mul
        else f"  [ out32 = (if wrap = 1 then out64 - {MOD32} else (if wrap = -1 then out64 + {MOD32} else out64)) ]"
    )
    lines = [
        f"// Chapter 5.1.1: 32-bit signed addition overflow ({mode}, mul={use_mul})",
        "// Source: verif/int_over/1.py & main.tex (LLVM __addvsi3)",
        "Problem",
        "  a32 -> integer",
        "  b32 -> integer",
        "  out32 -> integer",
        "  out64 -> integer",
        "  wrap -> integer",
        f"  [ a32 >= {INT32_MIN} && a32 <= {INT32_MAX} ]",
        f"  [ b32 >= {INT32_MIN} && b32 <= {INT32_MAX} ]",
        "  [ out64 = a32 + b32 ]",
        "  [ wrap >= -1 && wrap <= 1 ]",
        wrap_line,
        f"  [ out32 >= {INT32_MIN} && out32 <= {INT32_MAX} ]",
        "  overflow ?",
        "  [ overflow <=> (out32 != out64) ]",
        "  llvmAbort ?",
        "  [ llvmAbort <=> ((b32 >= 0 && out32 < a32) || (b32 < 0 && out32 >= a32)) ]",
        "  bookAbort ?",
        "  [ bookAbort <=> ((b32 >= 0 && out32 < a32) || (b32 < 0 && out32 > a32)) ]",
    ]
    if mode == "min-positive":
        lines += [
            "  // Positive overflow minimum matching 1.py unsigned BitVec minimize(a32), minimize(b32)",
            "  [ a32 >= 0 && b32 >= 0 && overflow ]",
            "",
            "<< minimize Problem.a32 >>",
        ]
    elif mode == "llvm-guard-equiv":
        lines += [
            "  [ !(overflow <=> llvmAbort) ]",
        ]
    elif mode == "book-guard-equiv":
        lines += [
            "  [ !(llvmAbort <=> bookAbort) ]",
        ]
    elif mode == "consistency":
        lines += [
            "  [ a32 = 1 && b32 = 2147483647 ]",
        ]
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_mean_overflow(mode: str) -> str:
    """verif/int_over/main.tex §5.1.2: (a+b)/2 signed 32-bit overflow (Z3 unbounded ints)."""
    lines = [
        f"// Chapter 5.1.2: 32-bit signed arithmetic mean (a+b)/2 overflow ({mode})",
        "// Source: verif/int_over/main.tex",
        "Problem",
        "  a32 -> integer",
        "  b32 -> integer",
        "  sum32 -> integer",
        "  sum64 -> integer",
        "  wrap -> integer",
        "  out32 -> integer",
        "  rem32 -> integer",
        "  out64 -> integer",
        "  rem64 -> integer",
        f"  [ a32 >= {INT32_MIN} && a32 <= {INT32_MAX} ]",
        f"  [ b32 >= {INT32_MIN} && b32 <= {INT32_MAX} ]",
        "  [ sum64 = a32 + b32 ]",
        "  [ wrap >= -1 && wrap <= 1 ]",
        f"  [ sum32 = (if wrap = 1 then sum64 - {MOD32} else (if wrap = -1 then sum64 + {MOD32} else sum64)) ]",
        f"  [ sum32 >= {INT32_MIN} && sum32 <= {INT32_MAX} ]",
        "  // C/Z3 signed division truncating toward zero (written without constant multiply for 0.6.2-dev compatibility)",
        "  [ sum32 = out32 + out32 + rem32 ]",
        "  [ (sum32 >= 0 => (rem32 = 0 || rem32 = 1)) && (sum32 < 0 => (rem32 = 0 || rem32 = -1)) ]",
        "  [ sum64 = out64 + out64 + rem64 ]",
        "  [ (sum64 >= 0 => (rem64 = 0 || rem64 = 1)) && (sum64 < 0 => (rem64 = 0 || rem64 = -1)) ]",
    ]
    if mode == "min-positive":
        lines += [
            "  [ a32 >= 0 && b32 >= 0 && out32 != out64 ]",
            "",
            "<< minimize Problem.a32 >>",
        ]
    elif mode == "no-overflow-guard":
        lines += [
            "  [ a32 >= 0 && b32 >= 0 && a32 <= 1073741823 && b32 <= 1073741823 && out32 != out64 ]",
        ]
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_mean_dietz(mode: str) -> str:
    """verif/int_over/main.tex §5.1.2: 32-bit bit-precise Dietz ((a^b)>>1)+(a&b)."""
    w = 32
    a = [f"a{i}" for i in range(w)]
    b = [f"b{i}" for i in range(w)]
    decls = [f"  a{i} ?" for i in range(w)] + [f"  b{i} ?" for i in range(w)]
    cons: list[str] = []

    for i in range(w):
        decls.append(f"  x{i} ?")
        decls.append(f"  y{i} ?")
        cons.append(f"  [ x{i} <=> {xor2(a[i], b[i])} ]")
        cons.append(f"  [ y{i} <=> ({a[i]} && {b[i]}) ]")

    x_ashr1 = ashr_bits(w, [f"x{i}" for i in range(w)], 1)
    y = [f"y{i}" for i in range(w)]
    d_decls, d_cons = bit_add_constraints(w, x_ashr1, y, "d", "dc")
    decls += d_decls; cons += d_cons

    # Exact 33-bit signed sum: sign-extend a and b to 33 bits; floor((a+b)/2) is s1..s32
    s_decls, s_cons = bit_add_constraints(33, a + [a[31]], b + [b[31]], "s", "sc")
    decls += s_decls; cons += s_cons

    # Exact C/Z3 truncating (a+b)/2 = floor((a+b)/2) + (1 if s32 && s0 else 0)
    decls.append("  negOdd ?")
    cons.append("  [ negOdd <=> (s32 && s0) ]")
    t_decls, t_cons = bit_add_constraints(w, [f"s{i + 1}" for i in range(w)], ["0"] * w, "t", "tc", carry_in="negOdd")
    decls += t_decls; cons += t_cons

    lines = [
        f"// Chapter 5.1.2: 32-bit bit-precise Dietz mean ((a^b)>>1)+(a&b) ({mode})",
        "// Source: verif/int_over/main.tex",
        "Problem",
    ] + decls + cons

    if mode == "consistency":
        for i in range(w):
            av = (1 >> i) & 1
            bv = (INT32_MAX >> i) & 1
            lines.append(f"  [ {'a' + str(i) if av else '!a' + str(i)} ]")
            lines.append(f"  [ {'b' + str(i) if bv else '!b' + str(i)} ]")
    elif mode == "equiv-floor":
        lines.append("  [ " + " || ".join(xor2(f"d{i}", f"s{i + 1}") for i in range(w)) + " ]")
    elif mode == "diff-sdiv":
        lines.append("  [ " + " || ".join(xor2(f"d{i}", f"t{i}") for i in range(w)) + " ]")
    elif mode == "equiv-sdiv-nonneg":
        lines.append("  [ !a31 && !b31 ]")
        lines.append("  [ " + " || ".join(xor2(f"d{i}", f"t{i}") for i in range(w)) + " ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_chunks_alloc(mode: str) -> str:
    """verif/int_over/2.py & main.tex §5.1.3: a * 1024 signed 32-bit vs 64-bit (Z3)."""
    lines = [
        f"// Chapter 5.1.3: Chunk allocation a * 1024 overflow ({mode})",
        "// Source: verif/int_over/2.py & main.tex",
        "Problem",
        "  a32 -> integer",
        "  out32 -> integer",
        "  out64 -> integer",
        "  wrap -> integer",
        f"  [ a32 >= {INT32_MIN} && a32 <= {INT32_MAX} ]",
        "  [ out64 = a32 * 1024 ]",
        "  [ wrap >= -512 && wrap <= 512 ]",
        f"  [ out32 = out64 - wrap * {MOD32} ]",
        f"  [ out32 >= {INT32_MIN} && out32 <= {INT32_MAX} ]",
    ]
    if mode == "min-positive":
        lines += [
            "  [ a32 >= 0 && out32 != out64 ]",
            "",
            "<< minimize Problem.a32 >>",
        ]
    elif mode == "upper-only":
        lines += [
            "  [ a32 < 100 && out32 != out64 ]",
        ]
    elif mode == "safe":
        lines += [
            "  [ a32 > 0 && a32 < 100 && out32 != out64 ]",
        ]
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_abs_intmin(mode: str) -> str:
    """verif/int_over/main.tex §5.1.4 & itoa_KR.c: 32-bit signed abs()."""
    if mode in ("z3-counterexample", "z3-guarded"):
        lines = [
            f"// Chapter 5.1.4: 32-bit signed abs() / K&R itoa() ({mode})",
            "// Source: verif/int_over/main.tex & itoa_KR.c",
            "Problem",
            "  a32 -> integer",
            "  out32 -> integer",
            "  out64 -> integer",
            f"  [ a32 >= {INT32_MIN} && a32 <= {INT32_MAX} ]",
            "  [ out64 = (if a32 < 0 then -a32 else a32) ]",
            f"  [ out32 = (if a32 = {INT32_MIN} then {INT32_MIN} else out64) ]",
            "  [ out32 != out64 ]",
        ]
        if mode == "z3-guarded":
            lines.append(f"  [ a32 != {INT32_MIN} ]")
        return "\n".join(lines) + "\n"

    w = 32
    decls = [f"  a{i} ?" for i in range(w)] + ["  bitOne"]
    cons: list[str] = ["  [ bitOne ]"]
    n_decls, n_cons = bit_add_constraints(w, [f"!a{i}" for i in range(w)], ["0"] * w, "n", "nc", carry_in="bitOne")
    decls += n_decls; cons += n_cons
    for i in range(w):
        decls.append(f"  o{i} ?")
        cons.append(f"  [ o{i} <=> ((a31 && n{i}) || (!a31 && a{i})) ]")
    lines = [
        f"// Chapter 5.1.4: 32-bit bit-precise two's complement abs() ({mode})",
        "// Source: verif/int_over/main.tex & itoa_KR.c",
        "Problem",
    ] + decls + cons
    if mode == "bits-counterexample":
        lines.append("  [ o31 ]")
    elif mode == "bits-guarded":
        non_zero_low = " || ".join(f"a{i}" for i in range(31))
        lines.append(f"  [ (!a31 || {non_zero_low}) && o31 ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §5.2 Population Count Formal Verification
# ---------------------------------------------------------------------------

def gen_popcount64_a_vs_b(mode: str) -> str:
    """verif/popcount/files/1.c line 169: full 64-bit popcount64a == popcount64b."""
    w = 64
    bits = [f"b{i}" for i in range(w)]
    decls = [f"  b{i} ?" for i in range(w)]
    cons: list[str] = []
    ad, ac, out_a = swar_popcount_a(w, bits, "a_")
    bd, bc, _, out_b = swar_popcount_b64(bits, "p_", mutate_m4=(mode == "mutated"))
    decls += ad + bd
    cons += ac + bc
    lines = [
        f"// Chapter 5.2: Full 64-bit popcount64a vs popcount64b ({mode})",
        "// Source: verif/popcount/files/1.c (active assert line 169)",
        "Problem",
    ] + decls + cons
    if mode == "consistency":
        val = 0x123456789ABCDEF0
        for i in range(w):
            lines.append(f"  [ {'b' + str(i) if ((val >> i) & 1) else '!b' + str(i)} ]")
    elif mode in ("equiv", "mutated"):
        diff = " || ".join([xor2(out_a[i], out_b[i]) for i in range(7)] + [out_a[i] for i in range(7, w)])
        lines.append(f"  [ {diff} ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_popcount64_b_vs_c(mode: str) -> str:
    """verif/popcount/files/1.c line 170: full 64-bit popcount64b == popcount64c."""
    w = 64
    bits = [f"b{i}" for i in range(w)]
    decls = [f"  b{i} ?" for i in range(w)]
    cons: list[str] = []
    bd, bc, x3, out_b = swar_popcount_b64(bits, "p_")
    cd, cc, out_c = swar_popcount_c64_from_x3(x3, "q_", mutate_h01=(mode == "mutated"))
    decls += bd + cd
    cons += bc + cc
    lines = [
        f"// Chapter 5.2: Full 64-bit popcount64b vs popcount64c ((x*h01)>>56) ({mode})",
        "// Source: verif/popcount/files/1.c (line 170)",
        "Problem",
    ] + decls + cons
    if mode == "consistency":
        val = 0xFEDCBA9876543210
        for i in range(w):
            lines.append(f"  [ {'b' + str(i) if ((val >> i) & 1) else '!b' + str(i)} ]")
    elif mode in ("equiv", "mutated"):
        diff = " || ".join([xor2(out_b[i], out_c[i]) for i in range(7)] + [out_c[7]])
        lines.append(f"  [ {diff} ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_popcount64_a_vs_table(mode: str) -> str:
    """verif/popcount/files/1.c line 173: full 64-bit popcount64a == popcount64_table."""
    w = 64
    bits = [f"b{i}" for i in range(w)]
    decls = [f"  b{i} ?" for i in range(w)]
    cons: list[str] = []
    ad, ac, out_a = swar_popcount_a(w, bits, "a_")
    decls += ad; cons += ac

    # 16 nibbles, each mapped through tbl[16] = {0,1,1,2,1,2,2,3,1,2,2,3,2,3,3,4}
    tbl = [bin(v).count("1") for v in range(16)]
    if mode == "mutated":
        tbl[13] = 2  # Deliberate typo in tbl[13] (should be 3)
    nib_vecs: list[list[str]] = []
    for n in range(16):
        nb = [f"b{4 * n + j}" for j in range(4)]
        for bit_out in range(3):
            decls.append(f"  t{n}_{bit_out} ?")
            minterms = []
            for v in range(16):
                if (tbl[v] >> bit_out) & 1:
                    mt = " && ".join(nb[j] if ((v >> j) & 1) else f"!{nb[j]}" for j in range(4))
                    minterms.append(f"({mt})")
            cons.append(f"  [ t{n}_{bit_out} <=> (" + " || ".join(minterms) + ") ]")
        nib_vecs.append([f"t{n}_{bit_out}" for bit_out in range(3)] + ["0"])

    lvl = nib_vecs
    for r, bw in enumerate([4, 5, 6, 7], start=1):
        nxt: list[list[str]] = []
        for k in range(0, len(lvl), 2):
            lhs = lvl[k] + ["0"] * (bw - len(lvl[k]))
            rhs = lvl[k + 1] + ["0"] * (bw - len(lvl[k + 1]))
            sd, sc = bit_add_constraints(bw, lhs, rhs, f"tr{r}_{k}_", f"tc{r}_{k}_")
            decls += sd; cons += sc
            nxt.append([f"tr{r}_{k}_{i}" for i in range(bw)])
        lvl = nxt
    out_t = lvl[0]

    lines = [
        f"// Chapter 5.2: Full 64-bit popcount64a vs 16-nibble lookup table ({mode})",
        "// Source: verif/popcount/files/1.c (line 173) & 1.smt",
        "Problem",
    ] + decls + cons
    if mode == "consistency":
        val = 0x0123456789ABCDEF
        for i in range(w):
            lines.append(f"  [ {'b' + str(i) if ((val >> i) & 1) else '!b' + str(i)} ]")
    elif mode in ("equiv", "mutated"):
        diff = " || ".join([xor2(out_a[i], out_t[i]) for i in range(7)] + [out_a[i] for i in range(7, w)])
        lines.append(f"  [ {diff} ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_popcount16_a_vs_naive(mode: str) -> str:
    """verif/popcount/files/1.smt: 16-bit SWAR popcount_a vs #Bit cardinality (Choco/Z3/Alloy)."""
    w = 16
    bits = [f"b{i}" for i in range(w)]
    decls = ["  abstract Bit"] + [f"  b{i} : Bit ?" for i in range(w)]
    cons: list[str] = []
    m1_ov = (0x5555 ^ 1) if mode == "mutated" else None
    ad, ac, out_a = swar_popcount_a(w, bits, "a_", m1_override=m1_ov)
    decls += ad; cons += ac
    decls += ["  naive -> integer", "  fast -> integer", "  upperNonZero ?"]
    cons += [
        "  [ naive = #Bit ]",
        "  [ fast = " + " + ".join(f"(if {out_a[i]} then {1 << i} else 0)" for i in range(5)) + " ]",
        "  [ upperNonZero <=> (" + " || ".join(out_a[5:]) + ") ]",
    ]
    lines = [
        "//# OPTIONS --maxint=31",
        f"// Chapter 5.2: 16-bit SWAR popcount_a vs #Bit cardinality ({mode})",
        "// Source: verif/popcount/files/1.c & 1.smt",
        "Problem",
    ] + decls + cons
    if mode == "consistency":
        val = 0xA53C  # popcount 8
        for i in range(w):
            lines.append(f"  [ {'b' + str(i) if ((val >> i) & 1) else '!b' + str(i)} ]")
    elif mode in ("equiv", "mutated"):
        lines.append("  [ fast != naive || upperNonZero ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_popcount_hakmem(mode: str) -> str:
    """verif/popcount/files/1.c: HAKMEM 169 casting out 63.

    Modes:
    - mono12-consistency / mono12-equiv / mono12-mutated: monolithic 12-bit end-to-end (x % 63 == #Bit)
    - comp32-consistency / comp32-bits-equiv / comp32-mod63-lemma: compositional full 32-bit proof of hakmem169_32
    """
    if mode == "comp32-mod63-lemma":
        lines = [
            "// Chapter 5.2: HAKMEM 169 32-bit casting-out-63 arithmetic lemma",
            "// Source: verif/popcount/files/1.c (hakmem169_32)",
            "// Proves (d0 + 64*d1 + 64^2*d2 + 64^3*d3 + 64^4*d4 + 64^5*d5) % 63 == sum(d_k) for 0<=d0..d4<=6, 0<=d5<=2.",
            "Problem",
            "  d0 -> integer",
            "  d1 -> integer",
            "  d2 -> integer",
            "  d3 -> integer",
            "  d4 -> integer",
            "  d5 -> integer",
            "  val -> integer",
            "  q -> integer",
            "  rem -> integer",
            "  s -> integer",
            "  [ d0 >= 0 && d0 <= 6 ]",
            "  [ d1 >= 0 && d1 <= 6 ]",
            "  [ d2 >= 0 && d2 <= 6 ]",
            "  [ d3 >= 0 && d3 <= 6 ]",
            "  [ d4 >= 0 && d4 <= 6 ]",
            "  [ d5 >= 0 && d5 <= 2 ]",
            f"  [ val = d0 + 64 * d1 + {64**2} * d2 + {64**3} * d3 + {64**4} * d4 + {64**5} * d5 ]",
            "  [ q >= 0 && rem >= 0 && rem < 63 ]",
            "  [ val = 63 * q + rem ]",
            "  [ s = d0 + d1 + d2 + d3 + d4 + d5 ]",
            "  [ rem != s ]",
        ]
        return "\n".join(lines) + "\n"

    if mode.startswith("mono12-"):
        w = 12
        m333 = 0o33333333333 & ((1 << w) - 1)
        m111 = 0o11111111111 & ((1 << w) - 1)
        m307 = (0o30707070707 & ((1 << w) - 1)) ^ (1 if mode == "mono12-mutated" else 0)
        decls = ["  abstract Bit"] + [f"  b{i} : Bit ?" for i in range(w)]
        cons: list[str] = []
        x0 = [f"b{i}" for i in range(w)]
        d1, c1 = bit_sub_constraints(w, x0, mask_bits(w, lshr_bits(w, x0, 1), m333), "t1_", "br1_")
        decls += d1; cons += c1; t1 = [f"t1_{i}" for i in range(w)]
        d2, c2 = bit_sub_constraints(w, t1, mask_bits(w, lshr_bits(w, x0, 2), m111), "t2_", "br2_")
        decls += d2; cons += c2; t2 = [f"t2_{i}" for i in range(w)]
        d3, c3 = bit_add_constraints(w, t2, lshr_bits(w, t2, 3), "t3_", "c3_")
        decls += d3; cons += c3; t3 = mask_bits(w, [f"t3_{i}" for i in range(w)], m307)
        val_terms = [f"(if {t3[i]} then {1 << i} else 0)" for i in range(w) if t3[i] != "0"]
        decls += ["  val -> integer", "  q -> integer", "  fast -> integer", "  naive -> integer"]
        cons += [
            "  [ val = " + " + ".join(val_terms) + " ]",
            "  [ q >= 0 && fast >= 0 && fast < 63 ]",
            "  [ val = 63 * q + fast ]",
            "  [ naive = #Bit ]",
        ]
        lines = [
            f"// Chapter 5.2: 12-bit monolithic HAKMEM 169 (% 63 vs #Bit) ({mode})",
            "// Source: verif/popcount/files/1.c (hakmem169_32)",
            "Problem",
        ] + decls + cons
        if mode == "mono12-consistency":
            for i in range(w):
                lines.append(f"  [ b{i} ]")
        else:
            lines.append("  [ fast != naive ]")
        return "\n".join(lines) + "\n"

    if mode in ("comp32-consistency", "comp32-bits-equiv"):
        w = 32
        m333 = 0o33333333333 & 0xFFFFFFFF
        m111 = 0o11111111111 & 0xFFFFFFFF
        m307 = 0o30707070707 & 0xFFFFFFFF
        decls = [f"  b{i} ?" for i in range(w)]
        cons: list[str] = []
        x0 = [f"b{i}" for i in range(w)]
        d1, c1 = bit_sub_constraints(w, x0, mask_bits(w, lshr_bits(w, x0, 1), m333), "t1_", "br1_")
        decls += d1; cons += c1; t1 = [f"t1_{i}" for i in range(w)]
        d2, c2 = bit_sub_constraints(w, t1, mask_bits(w, lshr_bits(w, x0, 2), m111), "t2_", "br2_")
        decls += d2; cons += c2; t2 = [f"t2_{i}" for i in range(w)]
        d3, c3 = bit_add_constraints(w, t2, lshr_bits(w, t2, 3), "t3_", "c3_")
        decls += d3; cons += c3; t3 = mask_bits(w, [f"t3_{i}" for i in range(w)], m307)

        # Reference 32-bit SWAR popcount32a
        ad, ac, out_a = swar_popcount_a(w, x0, "a_")
        decls += ad; cons += ac

        # Extract the 6 base-64 octal lanes d0..d5 (bits 6*k .. 6*k+2, except d5 is bits 30..31)
        # Check lane range invariant: d0..d4 <= 6 (not all 3 bits 1 => !(b2 && b1 && b0)), d5 <= 2 (!(b31 && b30))
        lanes: list[list[str]] = []
        lane_bad: list[str] = []
        for k in range(5):
            lb = [t3[6 * k], t3[6 * k + 1], t3[6 * k + 2]]
            lanes.append(lb + ["0", "0", "0"])
            lane_bad.append(f"({lb[0]} && {lb[1]} && {lb[2]})")
        lanes.append([t3[30], t3[31], "0", "0", "0", "0"])
        lane_bad.append(f"({t3[30]} && {t3[31]})")
        # Sum the 6 6-bit lanes in binary
        acc = lanes[0]
        for k in range(1, 6):
            sd, sc = bit_add_constraints(6, acc, lanes[k], f"hs{k}_", f"hc{k}_")
            decls += sd; cons += sc
            acc = [f"hs{k}_{i}" for i in range(6)]
        lines = [
            f"// Chapter 5.2: Full 32-bit HAKMEM 169 octal-digit extraction vs popcount32a ({mode})",
            "// Source: verif/popcount/files/1.c (hakmem169_32)",
            "Problem",
        ] + decls + cons
        if mode == "comp32-consistency":
            for i in range(w):
                lines.append(f"  [ b{i} ]")
        else:
            diffs = [xor2(acc[i], out_a[i]) for i in range(6)] + out_a[6:] + lane_bad
            lines.append("  [ " + " || ".join(diffs) + " ]")
        return "\n".join(lines) + "\n"

    raise ValueError(mode)


def gen_popcount_kernighan_8(mode: str) -> str:
    """verif/popcount/files/1.c: 8-bit unrolled Kernighan x &= x - 1."""
    w = 8
    steps = 7 if mode == "truncated" else 8
    decls = ["  abstract Bit"] + [f"  x0_{i} : Bit ?" for i in range(w)] + ["  bitOne"]
    cons: list[str] = ["  [ bitOne ]"]

    for st in range(steps):
        cur = [f"x{st}_{i}" for i in range(w)]
        decls.append(f"  nz{st} ?")
        cons.append("  [ nz" + str(st) + " <=> (" + " || ".join(cur) + ") ]")
        dd, dc = bit_sub_constraints(w, cur, ["0"] * w, f"dec{st}_", f"br{st}_", borrow_in="bitOne")
        decls += dd; cons += dc
        for i in range(w):
            decls.append(f"  x{st + 1}_{i} ?")
            cons.append(f"  [ x{st + 1}_{i} <=> (nz{st} && {cur[i]} && dec{st}_{i}) ]")

    final_bits = [f"x{steps}_{i}" for i in range(w)]
    decls += ["  finalNonZero ?", "  naive -> integer", "  fast -> integer"]
    cons += [
        "  [ finalNonZero <=> (" + " || ".join(final_bits) + ") ]",
        "  [ naive = #Bit ]",
        "  [ fast = " + " + ".join(f"(if nz{st} then 1 else 0)" for st in range(steps)) + " ]",
    ]

    lines = [
        "//# OPTIONS --maxint=31",
        f"// Chapter 5.2: 8-bit unrolled Kernighan popcount ({mode}, steps={steps})",
        "// Source: verif/popcount/files/1.c (popcount64d_unrolled)",
        "Problem",
    ] + decls + cons
    if mode == "consistency":
        val = 0b10110101
        for i in range(w):
            lines.append(f"  [ {'x0_' + str(i) if ((val >> i) & 1) else '!x0_' + str(i)} ]")
    elif mode in ("equiv", "truncated"):
        lines.append("  [ finalNonZero || fast != naive ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_popcount_kernighan_temporal(mode: str) -> str:
    """Temporal Clafer lasso (--tl 10) proving Kernighan x' = x & (x - 1) on 8-bit words."""
    w = 8
    lines = [
        "//# OPTIONS --maxint=31",
        f"// Chapter 5.2: Temporal 8-bit Kernighan loop verification ({mode})",
        "// Source: verif/popcount/files/1.c (popcount64d)",
        "final Init",
        "  abstract Bit",
    ]
    for i in range(w):
        lines.append(f"  final b{i} : Bit ?")
    lines += [
        "  final pop -> integer",
        "  [ pop = #Bit ]",
        "",
        "Reg",
        "  abstract RBit",
    ]
    for i in range(w):
        lines.append(f"  b{i} : RBit ?")
        lines.append(f"  [ initially (b{i} <=> Init.b{i}) ]")
    lines.append("  [ X !b0 ]")
    for i in range(1, w):
        lower = " || ".join(f"b{j}" for j in range(i))
        lines.append(f"  [ (b{i} && ({lower})) <=> X b{i} ]")

    lines += [
        "",
        "xor cnt",
        "  initial c0",
    ] + [f"  c{k}" for k in range(1, w + 1)]
    for k in range(w):
        lines.append(f"  [ c{k} -[ some Reg.RBit ]-> c{k + 1} ]")
        lines.append(f"  [ c{k} -[ no Reg.RBit ]-> c{k} ]")
    lines.append(f"  [ c{w} --> c{w} ]")

    match_disj = " || ".join(f"(cnt.c{k} && Init.pop = {k})" for k in range(w + 1))

    if mode == "consistency":
        val = 0b10110101
        for i in range(w):
            lines.append(f"[ {'Init.b' + str(i) if ((val >> i) & 1) else '!Init.b' + str(i)} ]")
        lines.append("[ initially (F (no Reg.RBit && cnt.c5)) ]")
    elif mode == "equiv":
        lines.append(f"[ initially (G (some Reg.RBit) || F (no Reg.RBit && !({match_disj}))) ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §5.3 KMP String Search
# ---------------------------------------------------------------------------

def gen_kmp_ok(mode: str, length: int = 10) -> str:
    """verif/KMP/files_1/ok.c: search_ok_1 (brute) vs search_ok_2 (single-read)."""
    lines = [
        f"//# OPTIONS --maxint={max(31, length + 5)}",
        f"// Chapter 5.3.1: KMP 'ok' verification (LEN={length}, {mode})",
        "// Source: verif/KMP/files_1/ok.c (exact alphabet bisimulation: o, k, other)",
        "Problem",
    ]
    for i in range(length):
        lines += [f"  xor s{i}", "    o", "    k", "    other"]

    for i in range(length - 1):
        lines.append(f"  bm{i} ?")
        lines.append(f"  [ bm{i} <=> (s{i}.o && s{i + 1}.k) ]")
    lines.append("  bruteRet -> integer")
    brute_ite = str(length)
    for i in range(length - 2, -1, -1):
        brute_ite = f"(if bm{i} then {i} else {brute_ite})"
    lines.append(f"  [ bruteRet = {brute_ite} ]")

    lines.append("  seen0 ?")
    lines.append("  [ !seen0 ]")
    for i in range(length):
        lines.append(f"  dm{i} ?")
        lines.append(f"  [ dm{i} <=> (seen{i} && s{i}.k) ]")
        if i + 1 < length:
            lines.append(f"  seen{i + 1} ?")
            lines.append(f"  [ seen{i + 1} <=> s{i}.o ]")
    lines.append("  dfaRet -> integer")
    dfa_ite = str(length)
    for i in range(length - 1, 0, -1):
        dfa_ite = f"(if dm{i} then {i - 1} else {dfa_ite})"
    lines.append(f"  [ dfaRet = {dfa_ite} ]")

    if mode == "consistency":
        sample = "oook" + "_" * (length - 4)
        for i, ch in enumerate(sample):
            nm = ch if ch in ("o", "k") else "other"
            lines.append(f"  [ s{i}.{nm} ]")
    elif mode == "equiv":
        lines.append("  [ bruteRet != dfaRet ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_kmp_eel(variant: str, mode: str, length: int) -> str:
    """verif/KMP/files_1/kmp_eel2.c: search_eel_naive vs search_eel_fixed."""
    lines = [
        f"//# OPTIONS --maxint={max(31, length + 5)}",
        f"// Chapter 5.3.1: KMP 'eel' verification ({variant}, LEN={length}, {mode})",
        "// Source: verif/KMP/files_1/kmp_eel2.c (exact alphabet bisimulation: e, l, other)",
        "Problem",
    ]
    for i in range(length):
        lines += [f"  xor s{i}", "    e", "    l", "    other"]

    for i in range(length - 2):
        lines.append(f"  bm{i} ?")
        lines.append(f"  [ bm{i} <=> (s{i}.e && s{i + 1}.e && s{i + 2}.l) ]")
    lines.append("  bruteRet -> integer")
    brute_ite = str(length)
    for i in range(length - 3, -1, -1):
        brute_ite = f"(if bm{i} then {i} else {brute_ite})"
    lines.append(f"  [ bruteRet = {brute_ite} ]")

    for i in range(length):
        lines += [f"  xor st{i}", "    q0", "    q1", "    q2"]
    lines.append("  [ st0.q0 ]")
    for i in range(length):
        lines.append(f"  dm{i} ?")
        lines.append(f"  [ dm{i} <=> (st{i}.q2 && s{i}.l) ]")
        if i + 1 < length:
            lines.append(f"  [ st{i + 1}.q1 <=> (st{i}.q0 && s{i}.e) ]")
            if variant == "fixed":
                lines.append(f"  [ st{i + 1}.q2 <=> ((st{i}.q1 && s{i}.e) || (st{i}.q2 && s{i}.e)) ]")
            elif variant == "naive":
                lines.append(f"  [ st{i + 1}.q2 <=> (st{i}.q1 && s{i}.e) ]")
            else:
                raise ValueError(variant)
    lines.append("  dfaRet -> integer")
    dfa_ite = str(length)
    for i in range(length - 1, 1, -1):
        dfa_ite = f"(if dm{i} then {i - 2} else {dfa_ite})"
    lines.append(f"  [ dfaRet = {dfa_ite} ]")

    if mode == "consistency":
        sample = "eeel" + "_" * (length - 4)
        for i, ch in enumerate(sample):
            nm = ch if ch in ("e", "l") else "other"
            lines.append(f"  [ s{i}.{nm} ]")
    elif mode == "equiv":
        lines.append("  [ bruteRet != dfaRet ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_kmp_cocos(stage: str, mode: str, length: int) -> str:
    """verif/KMP/files_1/kmp_cocos.c & 1.tex: 4 progressive stages (naive, fix1, fix2, fixed)."""
    lines = [
        f"//# OPTIONS --maxint={max(31, length + 5)}",
        f"// Chapter 5.3.1: KMP 'cocos' verification (stage={stage}, LEN={length}, {mode})",
        "// Source: verif/KMP/files_1/kmp_cocos.c & 1.tex (exact alphabet bisimulation: c, o, s, other)",
        "Problem",
    ]
    for i in range(length):
        lines += [f"  xor s{i}", "    c", "    o", "    s", "    other"]

    for i in range(length - 4):
        lines.append(f"  bm{i} ?")
        lines.append(f"  [ bm{i} <=> (s{i}.c && s{i + 1}.o && s{i + 2}.c && s{i + 3}.o && s{i + 4}.s) ]")
    lines.append("  bruteRet -> integer")
    brute_ite = str(length)
    for i in range(length - 5, -1, -1):
        brute_ite = f"(if bm{i} then {i} else {brute_ite})"
    lines.append(f"  [ bruteRet = {brute_ite} ]")

    for i in range(length):
        lines += [f"  xor st{i}", "    q0", "    q1", "    q2", "    q3", "    q4"]
    lines.append("  [ st0.q0 ]")
    for i in range(length):
        lines.append(f"  dm{i} ?")
        lines.append(f"  [ dm{i} <=> (st{i}.q4 && s{i}.s) ]")
        if i + 1 < length:
            q1_terms = [f"(st{i}.q0 && s{i}.c)"]
            if stage in ("fix1", "fix2", "fixed"):
                q1_terms.append(f"(st{i}.q1 && s{i}.c)")
            if stage == "fixed":
                q1_terms.append(f"(st{i}.q3 && s{i}.c)")
            q3_terms = [f"(st{i}.q2 && s{i}.c)"]
            if stage in ("fix2", "fixed"):
                q3_terms.append(f"(st{i}.q4 && s{i}.c)")
            lines.append("  [ st" + str(i + 1) + ".q1 <=> (" + " || ".join(q1_terms) + ") ]")
            lines.append(f"  [ st{i + 1}.q2 <=> (st{i}.q1 && s{i}.o) ]")
            lines.append("  [ st" + str(i + 1) + ".q3 <=> (" + " || ".join(q3_terms) + ") ]")
            lines.append(f"  [ st{i + 1}.q4 <=> (st{i}.q3 && s{i}.o) ]")
    lines.append("  dfaRet -> integer")
    dfa_ite = str(length)
    for i in range(length - 1, 3, -1):
        dfa_ite = f"(if dm{i} then {i - 4} else {dfa_ite})"
    lines.append(f"  [ dfaRet = {dfa_ite} ]")

    if mode == "consistency":
        sample = "coccocos" + "_" * (length - 8)
        for i, ch in enumerate(sample):
            nm = ch if ch in ("c", "o", "s") else "other"
            lines.append(f"  [ s{i}.{nm} ]")
    elif mode == "equiv":
        lines.append("  [ bruteRet != dfaRet ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_kmp_cocos_temporal(stage: str, mode: str) -> str:
    """Temporal Clafer state-machine verification of streaming 'cocos' KMP DFA."""
    lines = [
        f"// Chapter 5.3.1/5.3.2: Temporal streaming 'cocos' KMP verification (stage={stage}, {mode})",
        "// Source: verif/KMP/files_1/kmp_cocos.c & files_2/kmp.py",
        "xor ch",
        "  c",
        "  o",
        "  s",
        "  other",
        "",
    ]
    for k in range(1, 5):
        lines += [f"xor p{k}", "  initial none", "  c", "  o", "  s", "  other", ""]
    for sym in ("c", "o", "s", "other"):
        lines.append(f"[ ch.{sym} --> p1.{sym} ]")
    for k in range(1, 4):
        for sym in ("none", "c", "o", "s", "other"):
            lines.append(f"[ p{k}.{sym} --> p{k + 1}.{sym} ]")

    win_match = "(p4.c && p3.o && p2.c && p1.o && ch.s)"
    lines += [
        "",
        "xor brute",
        "  initial searching",
        "  found",
        f"  [ searching -[ {win_match} ]-> found ]",
        f"  [ searching -[ !{win_match} ]-> searching ]",
        "  [ found --> found ]",
        "",
        "xor dfa",
        "  initial s0",
        "  s1",
        "  s2",
        "  s3",
        "  s4",
        "  found",
        "  [ s0 -[ ch.c ]-> s1 ]",
        "  [ s0 -[ !ch.c ]-> s0 ]",
    ]
    if stage == "fixed":
        lines += [
            "  [ s1 -[ ch.o ]-> s2 ]",
            "  [ s1 -[ ch.c ]-> s1 ]",
            "  [ s1 -[ !ch.o && !ch.c ]-> s0 ]",
            "  [ s2 -[ ch.c ]-> s3 ]",
            "  [ s2 -[ !ch.c ]-> s0 ]",
            "  [ s3 -[ ch.o ]-> s4 ]",
            "  [ s3 -[ ch.c ]-> s1 ]",
            "  [ s3 -[ !ch.o && !ch.c ]-> s0 ]",
            "  [ s4 -[ ch.s ]-> found ]",
            "  [ s4 -[ ch.c ]-> s3 ]",
            "  [ s4 -[ !ch.s && !ch.c ]-> s0 ]",
        ]
    elif stage == "naive":
        lines += [
            "  [ s1 -[ ch.o ]-> s2 ]",
            "  [ s1 -[ !ch.o ]-> s0 ]",
            "  [ s2 -[ ch.c ]-> s3 ]",
            "  [ s2 -[ !ch.c ]-> s0 ]",
            "  [ s3 -[ ch.o ]-> s4 ]",
            "  [ s3 -[ !ch.o ]-> s0 ]",
            "  [ s4 -[ ch.s ]-> found ]",
            "  [ s4 -[ !ch.s ]-> s0 ]",
        ]
    else:
        raise ValueError(stage)
    lines.append("  [ found --> found ]")
    lines.append("")

    if mode == "consistency":
        seq = ["c", "o", "c", "c", "o", "c", "o", "s"]
        expr = "dfa.found && brute.found"
        for sym in reversed(seq):
            expr = f"(ch.{sym} && X ({expr}))"
        lines.append(f"[ initially ({expr}) ]")
    elif mode == "equiv":
        lines.append("[ initially (F (!(dfa.found <=> brute.found))) ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §5.4 Boyer-Moore String Search
# ---------------------------------------------------------------------------

def gen_bm_cat(version: str, mode: str, length: int = 10) -> str:
    """verif/boyer_moore/files/BM_cat_v1.c & BM_cat_v2.c (LEN=10, matching CBMC --unwind 9)."""
    max_iters = length - 2
    lines = [
        f"//# OPTIONS --maxint={max(63, length * 4)}",
        f"// Chapter 5.4: Boyer-Moore 'cat' verification ({version}, LEN={length}, {mode})",
        "// Source: verif/boyer_moore/files/BM_cat_v1.c & BM_cat_v2.c",
        "Problem",
    ]
    for i in range(length):
        lines += [f"  xor s{i}", "    c", "    a", "    t", "    other"]

    for i in range(max_iters):
        lines.append(f"  bm{i} ?")
        lines.append(f"  [ bm{i} <=> (s{i}.c && s{i + 1}.a && s{i + 2}.t) ]")
        lines.append(f"  brStep{i} -> integer")
        lines.append(f"  [ brStep{i} = (if !s{i}.c then 1 else (if !s{i + 1}.a then 2 else 3)) ]")
    lines.append("  bruteRet -> integer")
    brute_ite = str(length)
    for i in range(max_iters - 1, -1, -1):
        brute_ite = f"(if bm{i} then {i} else {brute_ite})"
    lines.append(f"  [ bruteRet = {brute_ite} ]")

    for i in range(max_iters):
        lines.append(f"  brActive{i} ?")
        if i == 0:
            lines.append("  [ brActive0 ]")
        else:
            prev_no = " && ".join(f"!bm{j}" for j in range(i))
            lines.append(f"  [ brActive{i} <=> ({prev_no}) ]")
    lines.append("  bruteReads -> integer")
    lines.append(
        "  [ bruteReads = "
        + " + ".join(f"(if brActive{i} then brStep{i} else 0)" for i in range(max_iters))
        + " ]"
    )

    for p in range(max_iters):
        c1, c2, c3 = f"s{p}", f"s{p + 1}", f"s{p + 2}"
        lines.append(f"  pSkip{p} -> integer")
        lines.append(f"  pReads{p} -> integer")
        lines.append(f"  [ pReads{p} = (if !{c3}.t then 1 else (if !{c2}.a then 2 else 3)) ]")
        if version == "v1":
            skip_expr = (
                f"(if {c3}.t then "
                f"(if {c2}.a then (if {c1}.other then 3 else 1) "
                f"else (if {c2}.other then 3 else 1)) "
                f"else (if {c3}.other then 3 else 1))"
            )
        elif version == "v2":
            skip_expr = (
                f"(if {c3}.t then "
                f"(if {c2}.a then (if {c1}.other then 3 else 1) "
                f"else (if {c2}.other then 3 else 1)) "
                f"else (if {c3}.other then 3 else (if {c3}.c then 2 else 1)))"
            )
        elif version == "buggy-skip-a":
            skip_expr = (
                f"(if {c3}.t then "
                f"(if {c2}.a then (if {c1}.other then 3 else 1) "
                f"else (if {c2}.other then 3 else 1)) "
                f"else (if {c3}.other then 3 else (if {c3}.c || {c3}.a then 2 else 1)))"
            )
        else:
            raise ValueError(version)
        lines.append(f"  [ pSkip{p} = {skip_expr} ]")

    for k in range(max_iters + 1):
        lines += [
            f"  pos{k} -> integer",
            f"  found{k} ?",
            f"  done{k} ?",
            f"  ret{k} -> integer",
            f"  reads{k} -> integer",
        ]
    lines += [
        "  [ pos0 = 0 ]",
        "  [ !found0 && !done0 ]",
        f"  [ ret0 = {length} ]",
        "  [ reads0 = 0 ]",
    ]
    for k in range(max_iters):
        step_match = " || ".join(f"(pos{k} = {p} && bm{p})" for p in range(max_iters))
        step_skip = "1"
        step_reads = "0"
        for p in range(max_iters - 1, -1, -1):
            step_skip = f"(if pos{k} = {p} then pSkip{p} else {step_skip})"
            step_reads = f"(if pos{k} = {p} then pReads{p} else {step_reads})"
        lines += [
            f"  [ done{k + 1} <=> (done{k} || pos{k} >= {max_iters} || ({step_match})) ]",
            f"  [ found{k + 1} <=> (found{k} || (!done{k} && pos{k} < {max_iters} && ({step_match}))) ]",
            f"  [ ret{k + 1} = (if !done{k} && pos{k} < {max_iters} && ({step_match}) then pos{k} else ret{k}) ]",
            f"  [ pos{k + 1} = (if !done{k} && pos{k} < {max_iters} && !({step_match}) then pos{k} + {step_skip} else pos{k}) ]",
            f"  [ reads{k + 1} = reads{k} + (if !done{k} && pos{k} < {max_iters} then {step_reads} else 0) ]",
        ]

    lines += [
        f"  [ done{max_iters} ]",
        "  bmRet -> integer",
        "  bmReads -> integer",
        f"  [ bmRet = ret{max_iters} ]",
        f"  [ bmReads = reads{max_iters} ]",
    ]

    if mode == "consistency":
        sample = "cacat" + "_" * (length - 5)
        for i, ch in enumerate(sample):
            nm = ch if ch in ("c", "a", "t") else "other"
            lines.append(f"  [ s{i}.{nm} ]")
    elif mode == "equiv":
        lines.append("  [ bruteRet != bmRet ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def build_all() -> dict[Path, str]:
    files: dict[Path, str] = {}

    # §5.1 Integer overflow
    d_io = ROOT / "int-overflow"
    files[d_io / "add-overflow-min.cfr"] = gen_add_overflow("min-positive", use_mul=False)
    files[d_io / "add-overflow-mul-min.cfr"] = gen_add_overflow("min-positive", use_mul=True)
    files[d_io / "add-overflow-consistency.cfr"] = gen_add_overflow("consistency", use_mul=False)
    files[d_io / "add-llvm-guard-equiv.cfr"] = gen_add_overflow("llvm-guard-equiv", use_mul=False)
    files[d_io / "add-book-guard-equiv.cfr"] = gen_add_overflow("book-guard-equiv", use_mul=False)
    files[d_io / "mean-overflow-min.cfr"] = gen_mean_overflow("min-positive")
    files[d_io / "mean-overflow-guarded.cfr"] = gen_mean_overflow("no-overflow-guard")
    files[d_io / "mean-dietz-consistency.cfr"] = gen_mean_dietz("consistency")
    files[d_io / "mean-dietz-equiv-floor.cfr"] = gen_mean_dietz("equiv-floor")
    files[d_io / "mean-dietz-diff-sdiv.cfr"] = gen_mean_dietz("diff-sdiv")
    files[d_io / "mean-dietz-equiv-sdiv-nonneg.cfr"] = gen_mean_dietz("equiv-sdiv-nonneg")
    files[d_io / "chunks-alloc-min.cfr"] = gen_chunks_alloc("min-positive")
    files[d_io / "chunks-alloc-upper-only.cfr"] = gen_chunks_alloc("upper-only")
    files[d_io / "chunks-alloc-safe.cfr"] = gen_chunks_alloc("safe")
    files[d_io / "abs-intmin-z3.cfr"] = gen_abs_intmin("z3-counterexample")
    files[d_io / "abs-intmin-z3-guarded.cfr"] = gen_abs_intmin("z3-guarded")
    files[d_io / "abs-intmin-bits.cfr"] = gen_abs_intmin("bits-counterexample")
    files[d_io / "abs-intmin-bits-guarded.cfr"] = gen_abs_intmin("bits-guarded")

    # §5.2 Popcount
    d_pc = ROOT / "popcount"
    files[d_pc / "popcount64-a-vs-b-consistency.cfr"] = gen_popcount64_a_vs_b("consistency")
    files[d_pc / "popcount64-a-vs-b-equiv.cfr"] = gen_popcount64_a_vs_b("equiv")
    files[d_pc / "popcount64-a-vs-b-mutated.cfr"] = gen_popcount64_a_vs_b("mutated")
    files[d_pc / "popcount64-b-vs-c-consistency.cfr"] = gen_popcount64_b_vs_c("consistency")
    files[d_pc / "popcount64-b-vs-c-equiv.cfr"] = gen_popcount64_b_vs_c("equiv")
    files[d_pc / "popcount64-b-vs-c-mutated.cfr"] = gen_popcount64_b_vs_c("mutated")
    files[d_pc / "popcount64-a-vs-table-consistency.cfr"] = gen_popcount64_a_vs_table("consistency")
    files[d_pc / "popcount64-a-vs-table-equiv.cfr"] = gen_popcount64_a_vs_table("equiv")
    files[d_pc / "popcount64-a-vs-table-mutated.cfr"] = gen_popcount64_a_vs_table("mutated")
    files[d_pc / "popcount16-a-vs-naive-consistency.cfr"] = gen_popcount16_a_vs_naive("consistency")
    files[d_pc / "popcount16-a-vs-naive-equiv.cfr"] = gen_popcount16_a_vs_naive("equiv")
    files[d_pc / "popcount16-a-vs-naive-mutated.cfr"] = gen_popcount16_a_vs_naive("mutated")
    files[d_pc / "popcount12-hakmem-consistency.cfr"] = gen_popcount_hakmem("mono12-consistency")
    files[d_pc / "popcount12-hakmem-equiv.cfr"] = gen_popcount_hakmem("mono12-equiv")
    files[d_pc / "popcount12-hakmem-mutated.cfr"] = gen_popcount_hakmem("mono12-mutated")
    files[d_pc / "popcount32-hakmem-consistency.cfr"] = gen_popcount_hakmem("comp32-consistency")
    files[d_pc / "popcount32-hakmem-bits-equiv.cfr"] = gen_popcount_hakmem("comp32-bits-equiv")
    files[d_pc / "popcount32-hakmem-mod63-lemma.cfr"] = gen_popcount_hakmem("comp32-mod63-lemma")
    files[d_pc / "popcount-kernighan-8-consistency.cfr"] = gen_popcount_kernighan_8("consistency")
    files[d_pc / "popcount-kernighan-8-equiv.cfr"] = gen_popcount_kernighan_8("equiv")
    files[d_pc / "popcount-kernighan-8-truncated.cfr"] = gen_popcount_kernighan_8("truncated")
    files[d_pc / "popcount-kernighan-temporal-consistency.cfr"] = gen_popcount_kernighan_temporal("consistency")
    files[d_pc / "popcount-kernighan-temporal-equiv.cfr"] = gen_popcount_kernighan_temporal("equiv")

    # §5.3 KMP
    d_kmp = ROOT / "kmp"
    files[d_kmp / "kmp-ok-consistency.cfr"] = gen_kmp_ok("consistency", 10)
    files[d_kmp / "kmp-ok-equiv.cfr"] = gen_kmp_ok("equiv", 10)
    files[d_kmp / "kmp-eel-consistency.cfr"] = gen_kmp_eel("fixed", "consistency", 10)
    files[d_kmp / "kmp-eel-naive-len4.cfr"] = gen_kmp_eel("naive", "equiv", 4)
    files[d_kmp / "kmp-eel-fixed-len10.cfr"] = gen_kmp_eel("fixed", "equiv", 10)
    files[d_kmp / "kmp-cocos-consistency.cfr"] = gen_kmp_cocos("fixed", "consistency", 10)
    files[d_kmp / "kmp-cocos-naive-len6.cfr"] = gen_kmp_cocos("naive", "equiv", 6)
    files[d_kmp / "kmp-cocos-fix1-len6.cfr"] = gen_kmp_cocos("fix1", "equiv", 6)
    files[d_kmp / "kmp-cocos-fix1-len7.cfr"] = gen_kmp_cocos("fix1", "equiv", 7)
    files[d_kmp / "kmp-cocos-fix2-len7.cfr"] = gen_kmp_cocos("fix2", "equiv", 7)
    files[d_kmp / "kmp-cocos-fix2-len8.cfr"] = gen_kmp_cocos("fix2", "equiv", 8)
    files[d_kmp / "kmp-cocos-fixed-len10.cfr"] = gen_kmp_cocos("fixed", "equiv", 10)
    files[d_kmp / "kmp-cocos-temporal-consistency.cfr"] = gen_kmp_cocos_temporal("fixed", "consistency")
    files[d_kmp / "kmp-cocos-temporal-equiv.cfr"] = gen_kmp_cocos_temporal("fixed", "equiv")
    files[d_kmp / "kmp-cocos-temporal-naive.cfr"] = gen_kmp_cocos_temporal("naive", "equiv")

    # §5.4 Boyer-Moore
    d_bm = ROOT / "boyer-moore"
    files[d_bm / "bm-cat-v1-consistency.cfr"] = gen_bm_cat("v1", "consistency", 10)
    files[d_bm / "bm-cat-v1-equiv.cfr"] = gen_bm_cat("v1", "equiv", 10)
    files[d_bm / "bm-cat-v2-consistency.cfr"] = gen_bm_cat("v2", "consistency", 10)
    files[d_bm / "bm-cat-v2-equiv.cfr"] = gen_bm_cat("v2", "equiv", 10)
    files[d_bm / "bm-cat-buggy-skip-a.cfr"] = gen_bm_cat("buggy-skip-a", "equiv", 10)

    return files


def main() -> None:
    files = build_all()
    # Clean stale .cfr files in verification subdirectories
    for sub in ("int-overflow", "popcount", "kmp", "boyer-moore"):
        sub_dir = ROOT / sub
        if sub_dir.exists():
            for p in sub_dir.glob("*.cfr"):
                if p not in files:
                    p.unlink()
    for path, content in sorted(files.items()):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f"Generated {len(files)} verification .cfr files.")


if __name__ == "__main__":
    main()
