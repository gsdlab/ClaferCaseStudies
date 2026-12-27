#!/usr/bin/env python3
"""Generate Chapter 5 (Verification) Clafer models for SAT/SMT by Example."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1
MOD32 = 1 << 32


# ---------------------------------------------------------------------------
# Bitvector expression helpers
# ---------------------------------------------------------------------------

def _bitsum_expr(var: str, width: int) -> str:
    return " + ".join(f"zext(extract({var}, {i}, {i}), {width})" for i in range(width))


def _swar_popcount_a_expr(var: str, width: int, out_var: str, m1_override: int | None = None) -> str:
    full_masks = [
        (1, 0x5555555555555555),
        (2, 0x3333333333333333),
        (4, 0x0F0F0F0F0F0F0F0F),
        (8, 0x00FF00FF00FF00FF),
        (16, 0x0000FFFF0000FFFF),
        (32, 0x00000000FFFFFFFF),
    ]
    wmask = (1 << width) - 1
    hex_w = width // 4
    stages = [(sh, (m1_override if sh == 1 and m1_override is not None else m) & wmask)
              for sh, m in full_masks if sh < width]
    parts = []
    cur = var
    for idx, (sh, mask) in enumerate(stages, start=1):
        mhex = f"0x{mask:0{hex_w}X}"
        step = f"({cur} & {mhex}) + (({cur} >>> {sh}) & {mhex})"
        if idx < len(stages):
            nxt = f"a{idx}"
            parts.append(f"let {nxt} = {step} in")
            cur = nxt
        else:
            parts.append(f"{out_var} = {step}")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# §5.1 Integer Overflow
# ---------------------------------------------------------------------------

def gen_add_overflow(mode: str, *, use_mul: bool = False) -> str:
    """verif/int_over/1.py & main.tex §5.1.1 (native bv32/bv64, plus integer wrap*2^32 regression check)."""
    if use_mul:
        # Keep the unbounded-integer wrap * 2^32 regression check for Z3 large-constant multiplication (#185).
        lines = [
            f"// Chapter 5.1.1: 32-bit signed addition overflow ({mode}, unbounded-int wrap*2^32 regression)",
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
            f"  [ out32 = out64 - wrap * {MOD32} ]",
            f"  [ out32 >= {INT32_MIN} && out32 <= {INT32_MAX} ]",
            "  overflow ?",
            "  [ overflow <=> (out32 != out64) ]",
            "  [ a32 >= 0 && b32 >= 0 && overflow ]",
            "",
            "<< minimize Problem.a32 >>",
        ]
        return "\n".join(lines) + "\n"

    lines = [
        f"// Chapter 5.1.1: 32-bit signed addition overflow ({mode}, native bv32/bv64)",
        "// Source: verif/int_over/1.py & main.tex (LLVM __addvsi3)",
        "Problem",
        "  a32 -> bv32",
        "  b32 -> bv32",
        "  out32 -> bv32",
        "  out64 -> bv64",
        "  [ out32 = a32 + b32 ]",
        "  [ out64 = sext(a32, 64) + sext(b32, 64) ]",
        "  overflow ?",
        "  [ overflow <=> (sext(out32, 64) != out64) ]",
        "  llvmAbort ?",
        "  [ llvmAbort <=> ((bvsge(b32, 0) && bvslt(out32, a32)) || (bvslt(b32, 0) && bvsge(out32, a32))) ]",
        "  bookAbort ?",
        "  [ bookAbort <=> ((bvsge(b32, 0) && bvslt(out32, a32)) || (bvslt(b32, 0) && bvsgt(out32, a32))) ]",
    ]
    if mode == "min-positive":
        lines += [
            "  // Positive overflow minimum matching 1.py BitVec minimize(a32)",
            "  [ bvsge(a32, 0) && bvsge(b32, 0) && overflow ]",
            "",
            "<< minimize Problem.a32 >>",
        ]
    elif mode == "llvm-guard-equiv":
        lines.append("  [ !(overflow <=> llvmAbort) ]")
    elif mode == "book-guard-equiv":
        lines.append("  [ !(llvmAbort <=> bookAbort) ]")
    elif mode == "consistency":
        lines.append("  [ a32 = 1 && b32 = 0x7FFFFFFF ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_mean_overflow(mode: str) -> str:
    """verif/int_over/main.tex §5.1.2: (a+b)/2 signed 32-bit overflow (native bv32/bv64)."""
    lines = [
        f"// Chapter 5.1.2: 32-bit signed arithmetic mean (a+b)/2 overflow ({mode}, native bv32/bv64)",
        "// Source: verif/int_over/main.tex",
        "Problem",
        "  a32 -> bv32",
        "  b32 -> bv32",
        "  out32 -> bv32",
        "  out64 -> bv64",
        "  [ out32 = bvsdiv(a32 + b32, 2) ]",
        "  [ out64 = bvsdiv(sext(a32, 64) + sext(b32, 64), 2) ]",
    ]
    if mode == "min-positive":
        lines += [
            "  [ bvsge(a32, 0) && bvsge(b32, 0) && sext(out32, 64) != out64 ]",
            "",
            "<< minimize Problem.a32 >>",
        ]
    elif mode == "no-overflow-guard":
        lines.append(
            "  [ bvsge(a32, 0) && bvsge(b32, 0) && bvsle(a32, 1073741823) && bvsle(b32, 1073741823) && sext(out32, 64) != out64 ]"
        )
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_mean_dietz(mode: str) -> str:
    """verif/int_over/main.tex §5.1.2: 32-bit bit-precise Dietz ((a^b)>>1)+(a&b) (native bv32/bv33)."""
    lines = [
        f"// Chapter 5.1.2: 32-bit bit-precise Dietz mean ((a^b)>>1)+(a&b) ({mode}, native bv32/bv33)",
        "// Source: verif/int_over/main.tex",
        "Problem",
        "  a -> bv32",
        "  b -> bv32",
        "  d -> bv32",
        "  fl -> bv32",
        "  tr -> bv32",
        "  [ d = ((a ^ b) >> 1) + (a & b) ]",
        "  [ fl = extract((sext(a, 33) + sext(b, 33)) >> 1, 31, 0) ]",
        "  [ tr = extract(bvsdiv(sext(a, 33) + sext(b, 33), 2), 31, 0) ]",
    ]
    if mode == "consistency":
        lines.append("  [ a = 1 && b = 0x7FFFFFFF ]")
    elif mode == "equiv-floor":
        lines.append("  [ d != fl ]")
    elif mode == "diff-sdiv":
        lines.append("  [ d != tr ]")
    elif mode == "equiv-sdiv-nonneg":
        lines.append("  [ bvsge(a, 0) && bvsge(b, 0) && d != tr ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_chunks_alloc(mode: str) -> str:
    """verif/int_over/2.py & main.tex §5.1.3: a * 1024 signed 32-bit vs 64-bit (native bv32/bv64)."""
    lines = [
        f"// Chapter 5.1.3: Chunk allocation a * 1024 overflow ({mode}, native bv32/bv64)",
        "// Source: verif/int_over/2.py & main.tex",
        "Problem",
        "  a32 -> bv32",
        "  out32 -> bv32",
        "  out64 -> bv64",
        "  [ out32 = a32 * 1024 ]",
        "  [ out64 = sext(a32, 64) * 1024 ]",
    ]
    if mode == "min-positive":
        lines += [
            "  [ bvsge(a32, 0) && sext(out32, 64) != out64 ]",
            "",
            "<< minimize Problem.a32 >>",
        ]
    elif mode == "upper-only":
        lines.append("  [ bvslt(a32, 100) && sext(out32, 64) != out64 ]")
    elif mode == "safe":
        lines.append("  [ bvsgt(a32, 0) && bvslt(a32, 100) && sext(out32, 64) != out64 ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_abs_intmin(mode: str) -> str:
    """verif/int_over/main.tex §5.1.4 & itoa_KR.c: 32-bit signed abs() (native bv32/bv64)."""
    if mode in ("z3-counterexample", "z3-guarded"):
        lines = [
            f"// Chapter 5.1.4: 32-bit signed abs() / K&R itoa() ({mode}, native bv32/bv64)",
            "// Source: verif/int_over/main.tex & itoa_KR.c",
            "Problem",
            "  a32 -> bv32",
            "  out32 -> bv32",
            "  out64 -> bv64",
            "  [ out32 = (if bvslt(a32, 0) then -a32 else a32) ]",
            "  [ let a64 = sext(a32, 64) in out64 = (if bvslt(a64, 0) then -a64 else a64) ]",
            "  [ sext(out32, 64) != out64 ]",
        ]
        if mode == "z3-guarded":
            lines.append("  [ a32 != 0x80000000 ]")
        return "\n".join(lines) + "\n"

    lines = [
        f"// Chapter 5.1.4: 32-bit two's complement abs() sign check ({mode}, native bv32)",
        "// Source: verif/int_over/main.tex & itoa_KR.c",
        "Problem",
        "  a -> bv32",
        "  o -> bv32",
        "  [ o = (if bvslt(a, 0) then -a else a) ]",
    ]
    if mode == "bits-counterexample":
        lines.append("  [ bvslt(o, 0) ]")
    elif mode == "bits-guarded":
        lines.append("  [ a != 0x80000000 && bvslt(o, 0) ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §5.2 Population Count Formal Verification (native bv<N>)
# ---------------------------------------------------------------------------

def _popcount64b_expr(var: str, out_var: str, mutate_m4: bool = False) -> str:
    m4 = 0x0F0F0F0F0F0F0F0F ^ (1 if mutate_m4 else 0)
    return (
        f"let b1 = {var} - (({var} >>> 1) & 0x5555555555555555) in "
        "let b2 = (b1 & 0x3333333333333333) + ((b1 >>> 2) & 0x3333333333333333) in "
        f"let b3 = (b2 + (b2 >>> 4)) & 0x{m4:016X} in "
        "let b4 = b3 + (b3 >>> 8) in "
        "let b5 = b4 + (b4 >>> 16) in "
        f"{out_var} = (b5 + (b5 >>> 32)) & 0x7F"
    )


def gen_popcount64_a_vs_b(mode: str) -> str:
    """verif/popcount/files/1.c line 169: full 64-bit popcount64a == popcount64b (native bv64)."""
    lines = [
        f"// Chapter 5.2: Full 64-bit popcount64a vs popcount64b ({mode}, native bv64)",
        "// Source: verif/popcount/files/1.c (active assert line 169)",
        "Problem",
        "  x -> bv64",
        "  outA -> bv64",
        "  outB -> bv64",
        f"  [ {_swar_popcount_a_expr('x', 64, 'outA')} ]",
        f"  [ {_popcount64b_expr('x', 'outB', mutate_m4=(mode == 'mutated'))} ]",
    ]
    if mode == "consistency":
        lines.append("  [ x = 0x123456789ABCDEF0 && outA = outB ]")
    elif mode in ("equiv", "mutated"):
        lines.append("  [ outA != outB ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_popcount64_b_vs_c(mode: str) -> str:
    """verif/popcount/files/1.c line 170: full 64-bit popcount64b == popcount64c (native bv64)."""
    h01 = 0x0101010001010101 if mode == "mutated" else 0x0101010101010101
    lines = [
        f"// Chapter 5.2: Full 64-bit popcount64b vs popcount64c ((x*h01)>>56) ({mode}, native bv64)",
        "// Source: verif/popcount/files/1.c (line 170)",
        "Problem",
        "  x -> bv64",
        "  outB -> bv64",
        "  outC -> bv64",
        "  [ let b1 = x - ((x >>> 1) & 0x5555555555555555) in"
        " let b2 = (b1 & 0x3333333333333333) + ((b1 >>> 2) & 0x3333333333333333) in"
        " let b3 = (b2 + (b2 >>> 4)) & 0x0F0F0F0F0F0F0F0F in"
        " let b4 = b3 + (b3 >>> 8) in"
        " let b5 = b4 + (b4 >>> 16) in"
        f" outB = ((b5 + (b5 >>> 32)) & 0x7F) && outC = ((b3 * 0x{h01:016X}) >>> 56) ]",
    ]
    if mode == "consistency":
        lines.append("  [ x = 0xFEDCBA9876543210 && outB = outC ]")
    elif mode in ("equiv", "mutated"):
        lines.append("  [ outB != outC ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_popcount64_a_vs_table(mode: str) -> str:
    """verif/popcount/files/1.c line 173: full 64-bit popcount64a == popcount64_table (native bv64)."""
    # tbl[13] = 2 (deliberate typo; true popcount is 3) in mutated mode
    three_cond = "n = 7 || n = 11 || n = 14" if mode == "mutated" else "n = 7 || n = 11 || n = 13 || n = 14"
    sum_nibs = " + ".join(f"nib[{i}]" for i in range(16))
    lines = [
        f"// Chapter 5.2: Full 64-bit popcount64a vs 16-nibble lookup table ({mode}, native bv64)",
        "// Source: verif/popcount/files/1.c (line 173) & 1.smt",
        "Problem",
        "  x -> bv64",
        "  outA -> bv64",
        "  outT -> bv64",
        f"  [ {_swar_popcount_a_expr('x', 64, 'outA')} ]",
        "  nib[16] -> bv64",
        "  for i in 0..15",
        f"    [ let n = extract(x, 4 * i + 3, 4 * i) in"
        f" nib[i] = (if n = 0 then bv64(0)"
        f" else (if n = 1 || n = 2 || n = 4 || n = 8 then bv64(1)"
        f" else (if n = 15 then bv64(4)"
        f" else (if {three_cond} then bv64(3) else bv64(2))))) ]",
        f"  [ outT = {sum_nibs} ]",
    ]
    if mode == "consistency":
        lines.append("  [ x = 0x0123456789ABCDEF && outA = outT ]")
    elif mode in ("equiv", "mutated"):
        lines.append("  [ outA != outT ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_popcount16_a_vs_naive(mode: str) -> str:
    """verif/popcount/files/1.smt: 16-bit SWAR popcount_a vs exact bit sum (native bv16)."""
    m1_ov = (0x5555 ^ 1) if mode == "mutated" else None
    lines = [
        f"// Chapter 5.2: 16-bit SWAR popcount_a vs exact bit sum ({mode}, native bv16)",
        "// Source: verif/popcount/files/1.c & 1.smt",
        "Problem",
        "  x -> bv16",
        "  naive -> bv16",
        "  fast -> bv16",
        f"  [ naive = {_bitsum_expr('x', 16)} ]",
        f"  [ {_swar_popcount_a_expr('x', 16, 'fast', m1_override=m1_ov)} ]",
    ]
    if mode == "consistency":
        lines.append("  [ x = 0xA53C && fast = naive ]")
    elif mode in ("equiv", "mutated"):
        lines.append("  [ fast != naive ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_popcount_hakmem(mode: str) -> str:
    """verif/popcount/files/1.c: HAKMEM 169 casting out 63 (direct end-to-end native bv12 and bv32)."""
    if mode.startswith("mono12-"):
        w = 12
        m333 = 0o33333333333 & ((1 << w) - 1)
        m111 = 0o11111111111 & ((1 << w) - 1)
        m307 = (0o30707070707 & ((1 << w) - 1)) ^ (1 if mode == "mono12-mutated" else 0)
        lines = [
            f"// Chapter 5.2: 12-bit monolithic HAKMEM 169 (% 63 vs bit sum) ({mode}, native bv12)",
            "// Source: verif/popcount/files/1.c (hakmem169_32)",
            "Problem",
            "  x -> bv12",
            "  fast -> bv12",
            "  naive -> bv12",
            f"  [ let t1 = x - ((x >>> 1) & 0x{m333:03X}) - ((x >>> 2) & 0x{m111:03X}) in"
            f" fast = ((t1 + (t1 >>> 3)) & 0x{m307:03X}) % 63 ]",
            f"  [ naive = {_bitsum_expr('x', 12)} ]",
        ]
        if mode == "mono12-consistency":
            lines.append("  [ x = 0xFFF && fast = naive ]")
        else:
            lines.append("  [ fast != naive ]")
        return "\n".join(lines) + "\n"

    if mode in ("comp32-consistency", "comp32-equiv", "comp32-mutated"):
        w = 32
        m333 = 0o33333333333 & 0xFFFFFFFF
        m111 = 0o11111111111 & 0xFFFFFFFF
        m307 = (0o30707070707 & 0xFFFFFFFF) ^ (1 if mode == "comp32-mutated" else 0)
        lines = [
            f"// Chapter 5.2: Full 32-bit end-to-end HAKMEM 169 (% 63 vs popcount32a) ({mode}, native bv32)",
            "// Source: verif/popcount/files/1.c (hakmem169_32)",
            "Problem",
            "  x -> bv32",
            "  fast -> bv32",
            "  swar -> bv32",
            f"  [ let t1 = x - ((x >>> 1) & 0x{m333:08X}) - ((x >>> 2) & 0x{m111:08X}) in"
            f" fast = ((t1 + (t1 >>> 3)) & 0x{m307:08X}) % 63 ]",
            f"  [ {_swar_popcount_a_expr('x', 32, 'swar')} ]",
        ]
        if mode == "comp32-consistency":
            lines.append("  [ x = 0xFFFFFFFF && fast = swar ]")
        else:
            lines.append("  [ fast != swar ]")
        return "\n".join(lines) + "\n"

    raise ValueError(mode)


def gen_popcount_kernighan_8(mode: str) -> str:
    """verif/popcount/files/1.c: 8-bit unrolled Kernighan x &= x - 1 (native bv8)."""
    steps = 7 if mode == "truncated" else 8
    lines = [
        f"// Chapter 5.2: 8-bit unrolled Kernighan popcount ({mode}, steps={steps}, native bv8)",
        "// Source: verif/popcount/files/1.c (popcount64d_unrolled)",
        "Problem",
        f"  x[{steps + 1}] -> bv8",
        f"  cnt[{steps + 1}] -> bv8",
        "  [ cnt[0] = 0 ]",
        f"  for st in 0..{steps - 1}",
        "    [ x[st + 1] = x[st] & (x[st] - 1) ]",
        "    [ cnt[st + 1] = cnt[st] + (if x[st] != 0 then bv8(1) else bv8(0)) ]",
        "  finalNonZero ?",
        f"  [ finalNonZero <=> (x[{steps}] != 0) ]",
        "  naive -> bv8",
        "  fast -> bv8",
        f"  [ naive = {_bitsum_expr('x[0]', 8)} ]",
        f"  [ fast = cnt[{steps}] ]",
    ]
    if mode == "consistency":
        lines.append("  [ x[0] = 0xB5 && !finalNonZero && fast = naive ]")
    elif mode in ("equiv", "truncated"):
        lines.append("  [ finalNonZero || fast != naive ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def gen_popcount_kernighan_temporal(mode: str) -> str:
    """Temporal Clafer lasso (--tl 10) proving Kernighan x' = x & (x - 1) on 8-bit words (native bv8)."""
    lines = [
        f"// Chapter 5.2: Temporal 8-bit Kernighan loop verification ({mode}, native bv8)",
        "// Source: verif/popcount/files/1.c (popcount64d)",
        "final Init",
        "  final x0 -> bv8",
        "  final pop -> bv8",
        f"  [ pop = {_bitsum_expr('x0', 8)} ]",
        "",
        "Reg",
        "  x -> bv8",
        "  c -> bv8",
        "  [ initially (x = Init.x0 && c = 0) ]",
        "  [ let cur = x.dref in let cc = c.dref in X (x = (cur & (cur - 1)) && c = (if cur != 0 then cc + 1 else cc)) ]",
    ]
    if mode == "consistency":
        lines += [
            "[ Init.x0 = 0xB5 ]",
            "[ initially (F (Reg.x = 0 && Reg.c = 5)) ]",
        ]
    elif mode == "equiv":
        lines.append("[ initially (G (Reg.x != 0) || F (Reg.x = 0 && Reg.c != Init.pop)) ]")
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
    files[d_pc / "popcount32-hakmem-equiv.cfr"] = gen_popcount_hakmem("comp32-equiv")
    files[d_pc / "popcount32-hakmem-mutated.cfr"] = gen_popcount_hakmem("comp32-mutated")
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
    for path, content in sorted(files.items()):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f"Generated {len(files)} verification .cfr files.")


if __name__ == "__main__":
    main()
