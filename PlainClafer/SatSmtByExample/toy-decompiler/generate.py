"""Generate Clafer models for Chapter 16 (Toy Decompiler)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# Bitwise helper builders (pure Boolean optional features)
# ---------------------------------------------------------------------------

def _emit_add(
    decls: list[str],
    cons: list[str],
    pfx: str,
    a: list[str],
    b: list[str],
    cin: str = "0",
) -> list[str]:
    width = len(a)
    out: list[str] = []
    carry = cin
    for k in range(width):
        terms = [t for t in (a[k], b[k], carry) if t != "0"]
        ones = sum(1 for t in terms if t == "1")
        vs = [t for t in terms if t != "1"]
        if len(vs) == 0:
            out.append("1" if (ones & 1) else "0")
            carry = "1" if (ones >= 2) else "0"
        elif len(vs) == 1:
            v = vs[0]
            if ones == 0:
                out.append(v)
                carry = "0"
            elif ones == 1:
                s = f"{pfx}_s{k}"
                decls.append(f"    {s} ?")
                cons.append(f"    [ {s} <=> !{v} ]")
                out.append(s)
                carry = v
            else:
                out.append(v)
                carry = "1"
        elif len(vs) == 2:
            u, v = vs
            s = f"{pfx}_s{k}"
            decls.append(f"    {s} ?")
            if ones == 0:
                cons.append(f"    [ {s} <=> ({u} <=> !{v}) ]")
                if k < width - 1:
                    c = f"{pfx}_c{k}"
                    decls.append(f"    {c} ?")
                    cons.append(f"    [ {c} <=> ({u} && {v}) ]")
                    carry = c
            else:
                cons.append(f"    [ {s} <=> ({u} <=> {v}) ]")
                if k < width - 1:
                    c = f"{pfx}_c{k}"
                    decls.append(f"    {c} ?")
                    cons.append(f"    [ {c} <=> ({u} || {v}) ]")
                    carry = c
            out.append(s)
        else:
            u, v, w = vs
            s = f"{pfx}_s{k}"
            decls.append(f"    {s} ?")
            cons.append(f"    [ {s} <=> ({u} <=> ({v} <=> {w})) ]")
            if k < width - 1:
                c = f"{pfx}_c{k}"
                decls.append(f"    {c} ?")
                cons.append(f"    [ {c} <=> (({u} && {v}) || ({u} && {w}) || ({v} && {w})) ]")
                carry = c
            out.append(s)
    return out


def _emit_not(decls: list[str], cons: list[str], pfx: str, a: list[str]) -> list[str]:
    out: list[str] = []
    for k, bit in enumerate(a):
        if bit == "0":
            out.append("1")
        elif bit == "1":
            out.append("0")
        else:
            nm = f"{pfx}_{k}"
            decls.append(f"    {nm} ?")
            cons.append(f"    [ {nm} <=> !{bit} ]")
            out.append(nm)
    return out


def _emit_neg(decls: list[str], cons: list[str], pfx: str, a: list[str]) -> list[str]:
    inv = _emit_not(decls, cons, f"{pfx}_n", a)
    return _emit_add(decls, cons, f"{pfx}_a", inv, ["0"] * len(a), cin="1")


def _emit_sub(decls: list[str], cons: list[str], pfx: str, a: list[str], b: list[str]) -> list[str]:
    nb = _emit_not(decls, cons, f"{pfx}_nb", b)
    return _emit_add(decls, cons, f"{pfx}_s", a, nb, cin="1")


def _const_bits(val: int, width: int) -> list[str]:
    return ["1" if ((val >> k) & 1) else "0" for k in range(width)]


def _emit_xor_const(decls: list[str], cons: list[str], pfx: str, a: list[str], c: int) -> list[str]:
    out: list[str] = []
    for k, bit in enumerate(a):
        if (c >> k) & 1:
            if bit == "0":
                out.append("1")
            elif bit == "1":
                out.append("0")
            else:
                nm = f"{pfx}_{k}"
                decls.append(f"    {nm} ?")
                cons.append(f"    [ {nm} <=> !{bit} ]")
                out.append(nm)
        else:
            out.append(bit)
    return out


def _emit_bin(decls: list[str], cons: list[str], pfx: str, op: str, a: list[str], b: list[str]) -> list[str]:
    out: list[str] = []
    for k, (x, y) in enumerate(zip(a, b)):
        nm = f"{pfx}_{k}"
        decls.append(f"    {nm} ?")
        if op == "&":
            if x == "0" or y == "0":
                cons.append(f"    [ !{nm} ]")
            elif x == "1":
                cons.append(f"    [ {nm} <=> {y} ]")
            elif y == "1":
                cons.append(f"    [ {nm} <=> {x} ]")
            else:
                cons.append(f"    [ {nm} <=> ({x} && {y}) ]")
        elif op == "|":
            if x == "1" or y == "1":
                cons.append(f"    [ {nm} ]")
            elif x == "0":
                cons.append(f"    [ {nm} <=> {y} ]")
            elif y == "0":
                cons.append(f"    [ {nm} <=> {x} ]")
            else:
                cons.append(f"    [ {nm} <=> ({x} || {y}) ]")
        else:
            raise ValueError(op)
        out.append(nm)
    return out


def _neq_expr(a: list[str], b: list[str]) -> str:
    terms = []
    for x, y in zip(a, b):
        if x == y:
            continue
        if x in ("0", "1") and y in ("0", "1"):
            return "1 = 1"
        if x == "0":
            terms.append(y)
        elif x == "1":
            terms.append(f"!{y}")
        elif y == "0":
            terms.append(x)
        elif y == "1":
            terms.append(f"!{x}")
        else:
            terms.append(f"!({x} <=> {y})")
    return " || ".join(terms) if terms else "1 = 0"


def _bind_output(decls: list[str], cons: list[str], pfx: str, bits: list[str]) -> None:
    for k, b in enumerate(bits):
        decls.append(f"    {pfx}{k} ?")
        if b == "0":
            cons.append(f"    [ !{pfx}{k} ]")
        elif b == "1":
            cons.append(f"    [ {pfx}{k} ]")
        else:
            cons.append(f"    [ {pfx}{k} <=> {b} ]")


# ---------------------------------------------------------------------------
# §16.3 Simple examples: fahr_to_celsius & align2grain
# ---------------------------------------------------------------------------

def _fahr_celsius(mode: str) -> str:
    lines = [
        "//# OPTIONS --minint=-1024 --maxint=1023",
        f"// Ch16 §16.3 fahr_to_celsius.s ({mode}): rax = ((arg1 - 32) * 5) / 9, rdx = ((arg1 - 32) * 5) % 9",
        "Problem",
        "    arg1 -> integer",
        "    [ arg1 >= 0 && arg1 <= 220 ]",
        "    t1 -> integer = arg1 - 32",
        "    t2 -> integer = t1 * 5",
        "    rax -> integer = t2 / 9",
        "    rdx -> integer = t2 % 9",
    ]
    if mode == "boiling":
        lines.append("    [ arg1 = 212 ]")
    elif mode == "body":
        lines.append("    [ arg1 = 98 ]")
    elif mode == "inverse-100":
        lines.append("    [ rax = 100 ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def _align2grain(mode: str) -> str:
    """16-bit bitwise model of align2grain(i, grain) = ((i + grain - 1) & ~(grain - 1)) for grain = 2^k (k=0..7)."""
    decls: list[str] = []
    cons: list[str] = []
    for k in range(16):
        decls.append(f"    i{k} ?")
    decls.append("    xor shift")
    for s in range(8):
        decls.append(f"        k{s}")

    # grain = 1 << k; mask = grain - 1 (bits 0..k-1 are 1)
    grain_bits: list[str] = []
    mask_bits: list[str] = []
    for b in range(16):
        gb = f"g{b}"
        decls.append(f"    {gb} ?")
        if b < 8:
            cons.append(f"    [ {gb} <=> shift.k{b} ]")
        else:
            cons.append(f"    [ !{gb} ]")
        grain_bits.append(gb)

        mb = f"m{b}"
        decls.append(f"    {mb} ?")
        if b < 7:
            higher = " || ".join(f"shift.k{s}" for s in range(b + 1, 8))
            cons.append(f"    [ {mb} <=> ({higher}) ]")
        else:
            cons.append(f"    [ !{mb} ]")
        mask_bits.append(mb)

    # No-overflow precondition: i <= 65535 - 128 = 65407 (at least one of bits 7..15 is 0)
    cons.append("    [ !(" + " && ".join(f"i{b}" for b in range(7, 16)) + ") ]")

    i_bits = [f"i{b}" for b in range(16)]
    addend = grain_bits if mode == "mutated" else mask_bits
    sum_bits = _emit_add(decls, cons, "sm", i_bits, addend)
    nmask = _emit_not(decls, cons, "nm", mask_bits)
    res_bits = _emit_bin(decls, cons, "rs", "&", sum_bits, nmask)
    _bind_output(decls, cons, "res", res_bits)

    if mode == "consistency":
        # i = 100, grain = 16 (k4) -> res = 112
        for b in range(16):
            cons.append(f"    [ i{b} ]" if ((100 >> b) & 1) else f"    [ !i{b} ]")
        cons.append("    [ shift.k4 ]")
        hdr = "Ch16 §16.3 align2grain consistency: align2grain(100, 16) = 112"
    elif mode in ("equiv", "mutated"):
        # Spec: (res & mask) == 0 && res >= i && res < i + grain (equivalently: (res - i) < grain, i.e., no high bit >= k set!)
        # Compute diff = res - i; if res < i then underflow (borrow), else diff < grain iff (diff & ~mask) == 0!
        # Let's compute 17-bit diff = res - i so bit 16 = 1 iff res < i!
        diff17 = _emit_sub(decls, cons, "df", res_bits + ["0"], i_bits + ["0"])
        # Violation: any(res & mask) || diff17[16] (res < i) || any(diff17[b] && !mask[b] for b in 0..15)
        bad_terms = [f"({res_bits[b]} && {mask_bits[b]})" for b in range(7)]
        bad_terms.append(diff17[16])
        for b in range(16):
            if b < 7:
                bad_terms.append(f"({diff17[b]} && !{mask_bits[b]})")
            else:
                bad_terms.append(diff17[b])
        cons.append("    [ " + " || ".join(bad_terms) + " ]")
        hdr = (
            "Ch16 §16.3 align2grain 16-bit equivalence over all power-of-2 grains (UNSAT)"
            if mode == "equiv"
            else "Ch16 §16.3 align2grain mutated ((i + grain) & ~(grain - 1)) counterexample"
        )
    else:
        raise ValueError(mode)
    return f"// {hdr}\nProblem\n" + "\n".join(decls + cons) + "\n"


# ---------------------------------------------------------------------------
# §16.4 Compiler optimizations (32-bit bitwise)
# ---------------------------------------------------------------------------

def _opt_add2_mul8() -> str:
    decls, cons = [], []
    for k in range(32):
        decls.append(f"    x{k} ?")
    x = [f"x{k}" for k in range(32)]
    s1 = _emit_add(decls, cons, "a1", x, x)
    s2 = _emit_add(decls, cons, "a2", s1, s1)
    s3 = _emit_add(decls, cons, "a3", s2, s2)
    spec = ["0", "0", "0"] + x[:29]
    cons.append("    [ " + _neq_expr(s3, spec) + " ]")
    return "// Ch16 §16.4 add2.s: (((x+x)+(x+x))+((x+x)+(x+x))) == x * 8 mod 2^32 (UNSAT)\nProblem\n" + "\n".join(decls + cons) + "\n"


def _opt_mul31(mutated: bool = False) -> str:
    decls, cons = [], []
    for k in range(32):
        decls.append(f"    x{k} ?")
    x = [f"x{k}" for k in range(32)]
    sh5 = ["0"] * 5 + x[:27]
    lhs = _emit_sub(decls, cons, "lhs", sh5, x)
    # rhs = x * 31 = x*(16+8+4+2+1) (or x*30 when mutated)
    t16 = ["0"] * 4 + x[:28]
    t8 = ["0"] * 3 + x[:29]
    t4 = ["0"] * 2 + x[:30]
    t2 = ["0"] + x[:31]
    r1 = _emit_add(decls, cons, "r1", t16, t8)
    r2 = _emit_add(decls, cons, "r2", t4, t2)
    r3 = _emit_add(decls, cons, "r3", r1, r2)
    rhs = r3 if mutated else _emit_add(decls, cons, "r4", r3, x)
    _bind_output(decls, cons, "lhs", lhs)
    _bind_output(decls, cons, "rhs", rhs)
    cons.append("    [ " + _neq_expr(lhs, rhs) + " ]")
    hdr = "Ch16 §16.4 mul31_GCC.s mutated ((x<<5)-x != x*30)" if mutated else "Ch16 §16.4 mul31_GCC.s: (x<<5)-x == x*31 mod 2^32 (UNSAT)"
    return f"// {hdr}\nProblem\n" + "\n".join(decls + cons) + "\n"


def _opt_and_by_shifts(mutated: bool = False) -> str:
    decls, cons = [], []
    for k in range(32):
        decls.append(f"    x{k} ?")
    x = [f"x{k}" for k in range(32)]
    # (x >> 4) << 4
    lhs = ["0"] * 4 + x[4:]
    mask = 0xFFFFFFF8 if mutated else 0xFFFFFFF0
    rhs = _emit_bin(decls, cons, "m", "&", x, _const_bits(mask, 32))
    _bind_output(decls, cons, "lhs", lhs)
    _bind_output(decls, cons, "rhs", rhs)
    cons.append("    [ " + _neq_expr(lhs, rhs) + " ]")
    hdr = "Ch16 §16.4 AND_by_shifts2.s mutated mask 0xFFFFFFF8" if mutated else "Ch16 §16.4 AND_by_shifts2.s: (x>>4)<<4 == x & 0xFFFFFFF0 (UNSAT)"
    return f"// {hdr}\nProblem\n" + "\n".join(decls + cons) + "\n"


def _opt_demorgan_xor() -> str:
    decls, cons = [], []
    for k in range(32):
        decls += [f"    a{k} ?", f"    b{k} ?"]
    a = [f"a{k}" for k in range(32)]
    b = [f"b{k}" for k in range(32)]
    na = _emit_not(decls, cons, "na", a)
    nb = _emit_not(decls, cons, "nb", b)
    dm1_l = _emit_bin(decls, cons, "dm1l", "|", na, nb)
    dm1_r = _emit_not(decls, cons, "dm1r", _emit_bin(decls, cons, "ab", "&", a, b))
    dm2_l = _emit_bin(decls, cons, "dm2l", "&", na, nb)
    dm2_r = _emit_not(decls, cons, "dm2r", _emit_bin(decls, cons, "aob", "|", a, b))
    xor1 = _emit_xor_const(decls, cons, "x1", a, 0xFFFFFFFF)
    cons.append("    [ " + " || ".join([_neq_expr(dm1_l, dm1_r), _neq_expr(dm2_l, dm2_r), _neq_expr(xor1, na)]) + " ]")
    return "// Ch16 §16.4 De_Morgan1/2.s & XOR1.s 32-bit equivalence (UNSAT)\nProblem\n" + "\n".join(decls + cons) + "\n"


# ---------------------------------------------------------------------------
# §16.4.1 & §16.6.2 Full 64-bit unsigned division-by-multiplication (Z3 LIA!)
# ---------------------------------------------------------------------------

def _div_by_mult_64(divisor: int, magic: int, shift: int, mode: str) -> str:
    """Exact unbounded-integer proof over ALL 0 <= x < 2^64 (solves Z3 #514 in ~0.5s!)."""
    m_use = magic - 1 if mode == "mutated" else magic
    c0 = m_use & ((1 << 30) - 1)
    c1 = (m_use >> 30) & ((1 << 30) - 1)
    c2 = m_use >> 60
    sh_mult = 1 << (shift - 60)
    lines = [
        f"// Ch16 §16.4.1/§16.6.2 64-bit unsigned div-by-mult (d={divisor}, magic={hex(m_use)}, shift={shift}, {mode})",
        "Problem",
        "    p30 -> integer = 1073741824",
        "    p60 -> integer = p30 * p30",
        "    p64 -> integer = 16 * p60",
        f"    magic -> integer = {c2} * p60 + {c1} * p30 + {c0}",
        f"    denom -> integer = {sh_mult} * p60",
        "    x -> integer",
        "    [ x >= 0 && x < p64 ]",
        f"    q_div -> integer = x / {divisor}",
        "    q_mul -> integer",
        "    r_mul -> integer",
        "    [ r_mul >= 0 && r_mul < denom ]",
        "    [ x * magic = q_mul * denom + r_mul ]",
    ]
    if mode == "consistency":
        lines.append(f"    [ x = {divisor * 10} ]")
    elif mode in ("equiv", "mutated"):
        lines.append("    [ q_div != q_mul ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def _div_mult_source_smt_bug() -> str:
    """Illustrates div_by_mult10_unsigned.s.smt bug by encoding the shifted-by-64 truncated q_trunc = 0 at x = 10."""
    return "\n".join([
        "// Ch16 §16.4.1 source SMT bug illustration: hardcodes the shifted-by-64 truncated result q_trunc = 0",
        "// at x = 10 to witness 10 / 10 != 0 (does not compute 64-bit (x * magic) >>> 64 inside the model).",
        "Problem",
        "    x -> integer",
        "    [ x >= 0 && x <= 100 ]",
        "    q_div -> integer = x / 10",
        "    q_trunc -> integer = 0",
        "    [ q_div != q_trunc ]",
        "    [ x = 10 ]",
    ]) + "\n"


# ---------------------------------------------------------------------------
# §16.5 Obfuscation / deobfuscation (32-bit bitwise + temporal rewrite trace)
# ---------------------------------------------------------------------------

def _deobf_xor_chains() -> str:
    decls, cons = [], []
    for k in range(32):
        decls.append(f"    x{k} ?")
    x = [f"x{k}" for k in range(32)]
    # t9_obf: ((((x ^ 0x12345678) ^ 0xdeadbeef) ^ 0x12345678) ^ 0xdeadbeef) == x
    t9_1 = _emit_xor_const(decls, cons, "t9_1", x, 0x12345678)
    t9_2 = _emit_xor_const(decls, cons, "t9_2", t9_1, 0xDEADBEEF)
    t9_3 = _emit_xor_const(decls, cons, "t9_3", t9_2, 0x12345678)
    t9_4 = _emit_xor_const(decls, cons, "t9_4", t9_3, 0xDEADBEEF)
    # t7_obf: ((x ^ 0x12345678) ^ 0x12345679) == (x ^ 1)
    t7_1 = _emit_xor_const(decls, cons, "t7_1", x, 0x12345678)
    t7_2 = _emit_xor_const(decls, cons, "t7_2", t7_1, 0x12345679)
    t7_s = _emit_xor_const(decls, cons, "t7_s", x, 1)
    cons.append("    [ " + " || ".join([_neq_expr(t9_4, x), _neq_expr(t7_2, t7_s)]) + " ]")
    return "// Ch16 §16.5 t9_obf.s & t7_obf.s XOR chain deobfuscation (UNSAT)\nProblem\n" + "\n".join(decls + cons) + "\n"


def _deobf_aha_nop_and_add2() -> str:
    decls, cons = [], []
    for k in range(32):
        decls.append(f"    x{k} ?")
    x = [f"x{k}" for k in range(32)]
    # t11_obf: (x & x) | (x & x) == x
    xx = _emit_bin(decls, cons, "xx", "&", x, x)
    t11 = _emit_bin(decls, cons, "t11", "|", xx, xx)
    # t10_obf: (-(-x)) & (x | 2) == x
    nx = _emit_neg(decls, cons, "neg1", x)
    nnx = _emit_neg(decls, cons, "neg2", nx)
    xor2 = _emit_bin(decls, cons, "or2", "|", x, _const_bits(2, 32))
    t10 = _emit_bin(decls, cons, "t10", "&", nnx, xor2)
    # add_by_not_neg: -~(-~x) == x + 2
    s1 = _emit_neg(decls, cons, "nn1", _emit_not(decls, cons, "nt1", x))
    s2 = _emit_neg(decls, cons, "nn2", _emit_not(decls, cons, "nt2", s1))
    xp2 = _emit_add(decls, cons, "xp2", x, _const_bits(2, 32))
    cons.append("    [ " + " || ".join([_neq_expr(t11, x), _neq_expr(t10, x), _neq_expr(s2, xp2)]) + " ]")
    return "// Ch16 §16.5 aha! t11_obf, t10_obf, and add_by_not_neg 32-bit equivalence (UNSAT)\nProblem\n" + "\n".join(decls + cons) + "\n"


def _deobf_fahr_absorption(mutated: bool = False) -> str:
    decls, cons = [], []
    for k in range(32):
        decls += [f"    y{k} ?", f"    g{k} ?"]
    y = [f"y{k}" for k in range(32)]
    g = [f"g{k}" for k in range(32)]
    yg = _emit_bin(decls, cons, "yg", "|", y, g)
    lhs = _emit_bin(decls, cons, "abs", "&", y, yg)
    spec = g if mutated else y
    cons.append("    [ " + _neq_expr(lhs, spec) + " ]")
    hdr = "Ch16 §16.5 fahr_to_celsius_obf2 absorption mutated (y&(y|g) != g)" if mutated else "Ch16 §16.5 fahr_to_celsius_obf2: y & (y | g) == y (UNSAT)"
    return f"// {hdr}\nProblem\n" + "\n".join(decls + cons) + "\n"


def _rewrite_temporal(mode: str) -> str:
    """4-tick temporal Clafer rewrite trace for add_by_not_neg.s: -~(-~x) -> -~(x+1) -> (x+1)+1 -> x+2 (8-bit mod 256)."""
    lines = [
        "//# OPTIONS --minint=0 --maxint=511",
        f"// Ch16 §16.5 Temporal 4-step rewrite trace for add_by_not_neg.s ({mode})",
        "final x -> integer",
        "[ x >= 0 && x <= 255 ]",
    ]
    if mode == "consistency":
        lines.append("[ x = 255 ]")  # wrap-around boundary: 255 + 2 = 1 (mod 256)
    lines += [
        "xor stage",
        "    initial raw --> step1",
        "    step1 --> step2",
        "    step2 --> reduced",
        "    reduced --> reduced",
        "val -> integer",
        "// Two's complement 8-bit identity: (~a) = 255 - a; (-a) = (256 - a) % 256",
        "// raw:     -~(-~x)  evaluated step-by-step via modular negation/complement",
        "// step1:   -~((x + 1) % 256)",
        "// step2:   (((x + 1) % 256) + 1) % 256",
        "// reduced: (x + 2) % 256",
        "[ stage.raw => val = (256 - (255 - ((256 - (255 - x)) % 256))) % 256 ]",
        "[ stage.step1 => val = (256 - (255 - ((x + 1) % 256))) % 256 ]",
        "[ stage.step2 => val = (((x + 1) % 256) + 1) % 256 ]",
        "[ stage.reduced => val = (x + 2) % 256 ]",
    ]
    if mode == "equiv":
        # Search for any trace where val ever changes between consecutive rewrite steps!
        lines.append("[ sometime (let v = val.dref in X (val != v)) ]")
    elif mode != "consistency":
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §16.6.2 t5_obf.s: (((-x - 3) - (-x)) - (-x - 3)) == x
# ---------------------------------------------------------------------------

def _t5_obf(mode: str) -> str:
    if mode in ("int-consistency", "int-equiv", "int-mutated"):
        sub_c = 4 if mode == "int-mutated" else 3
        lines = [
            "//# OPTIONS --minint=-256 --maxint=255",
            f"// Ch16 §16.6.2 t5_obf.s integer verification ({mode})",
            "Problem",
            "    x -> integer",
            "    [ x >= -64 && x <= 63 ]",
            "    rbx -> integer = 0 - x",
            f"    rcx -> integer = rbx - {sub_c}",
            "    t1 -> integer = rcx - rbx",
            "    rax -> integer = t1 - (rbx - 3)",
        ]
        if mode == "int-consistency":
            lines.append("    [ x = 17 ]")
        else:
            lines.append("    [ rax != x ]")
        return "\n".join(lines) + "\n"

    # 32-bit wrapping two's-complement bitvector version
    decls, cons = [], []
    for k in range(32):
        decls.append(f"    x{k} ?")
    x = [f"x{k}" for k in range(32)]
    rbx = _emit_neg(decls, cons, "rbx", x)
    rcx = _emit_sub(decls, cons, "rcx", rbx, _const_bits(3, 32))
    t1 = _emit_sub(decls, cons, "t1", rcx, rbx)
    rax = _emit_sub(decls, cons, "rax", t1, rcx)
    cons.append("    [ " + _neq_expr(rax, x) + " ]")
    return "// Ch16 §16.6.2 t5_obf.s full 32-bit wrapping two's-complement equivalence (UNSAT)\nProblem\n" + "\n".join(decls + cons) + "\n"


# ---------------------------------------------------------------------------
# §16.6.1 Boundary-value counterexample (aha! testing lesson)
# ---------------------------------------------------------------------------

def _aha_boundary_neg() -> str:
    """16-bit two's complement: (-x == x) holds ONLY at boundary values 0x0000 (0) and 0x8000 (INT16_MIN)."""
    decls, cons = [], []
    for k in range(16):
        decls.append(f"    x{k} ?")
    x = [f"x{k}" for k in range(16)]
    nx = _emit_neg(decls, cons, "nx", x)
    for k in range(16):
        cons.append(f"    [ {nx[k]} <=> {x[k]} ]")
    return "// Ch16 §16.6.1 aha! boundary inputs: 16-bit (-x == x) holds uniquely at 0 and INT16_MIN (0x8000)\nProblem\n" + "\n".join(decls + cons) + "\n"


def build_all() -> dict[Path, str]:
    files: dict[Path, str] = {}

    def add(rel: str, text: str) -> None:
        files[ROOT / rel] = text

    # §16.3 Simple examples
    add("simple/fahr-boiling.cfr", _fahr_celsius("boiling"))
    add("simple/fahr-body.cfr", _fahr_celsius("body"))
    add("simple/fahr-inverse-100.cfr", _fahr_celsius("inverse-100"))
    add("simple/align2grain-consistency.cfr", _align2grain("consistency"))
    add("simple/align2grain-equiv.cfr", _align2grain("equiv"))
    add("simple/align2grain-mutated.cfr", _align2grain("mutated"))

    # §16.4 Compiler optimizations
    add("opts/opt-add2-mul8.cfr", _opt_add2_mul8())
    add("opts/opt-mul31-gcc.cfr", _opt_mul31(mutated=False))
    add("opts/opt-mul31-mutated.cfr", _opt_mul31(mutated=True))
    add("opts/opt-and-by-shifts.cfr", _opt_and_by_shifts(mutated=False))
    add("opts/opt-and-by-shifts-mutated.cfr", _opt_and_by_shifts(mutated=True))
    add("opts/opt-demorgan-xor.cfr", _opt_demorgan_xor())

    # §16.4.1 & §16.6.2 64-bit unsigned div-by-mult
    for d, magic, sh in (
        (10, 0xCCCCCCCCCCCCCCCD, 67),
        (17, 0xF0F0F0F0F0F0F0F1, 68),
        (1234, 0x6A37991A23AEAD6F, 73),
    ):
        add(f"div-mult/div-mult-{d}-consistency.cfr", _div_by_mult_64(d, magic, sh, "consistency"))
        add(f"div-mult/div-mult-{d}-equiv.cfr", _div_by_mult_64(d, magic, sh, "equiv"))
        add(f"div-mult/div-mult-{d}-mutated.cfr", _div_by_mult_64(d, magic, sh, "mutated"))
    add("div-mult/div-mult-10-source-smt-bug.cfr", _div_mult_source_smt_bug())

    # §16.5 Deobfuscation
    add("deobf/deobf-xor-chains.cfr", _deobf_xor_chains())
    add("deobf/deobf-aha-nop-and-add2.cfr", _deobf_aha_nop_and_add2())
    add("deobf/deobf-fahr-absorption.cfr", _deobf_fahr_absorption(mutated=False))
    add("deobf/deobf-fahr-absorption-mutated.cfr", _deobf_fahr_absorption(mutated=True))
    add("deobf/rewrite-temporal-consistency.cfr", _rewrite_temporal("consistency"))
    add("deobf/rewrite-temporal-equiv.cfr", _rewrite_temporal("equiv"))

    # §16.6 Tests (t5_obf + aha boundary values)
    add("tests-equiv/t5-obf-int-consistency.cfr", _t5_obf("int-consistency"))
    add("tests-equiv/t5-obf-int-equiv.cfr", _t5_obf("int-equiv"))
    add("tests-equiv/t5-obf-int-mutated.cfr", _t5_obf("int-mutated"))
    add("tests-equiv/t5-obf-bits32-equiv.cfr", _t5_obf("bits32-equiv"))
    add("tests-equiv/aha-boundary-neg16.cfr", _aha_boundary_neg())

    return files


def main() -> None:
    files = build_all()
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f"Generated {len(files)} Toy Decompiler Clafer models under {ROOT}")


if __name__ == "__main__":
    main()
