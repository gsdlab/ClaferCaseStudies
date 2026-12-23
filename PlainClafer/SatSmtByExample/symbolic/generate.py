"""Generate Clafer models for Chapter 17 (Symbolic Execution)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

LCG_A = 1103515245
LCG_C = 12345
LCG_A_SHIFTS = [k for k in range(31) if (LCG_A >> k) & 1]
CRC32_TAPS = {26, 23, 22, 16, 12, 11, 10, 8, 7, 5, 4, 2, 1}


def _crc32_1byte_sensitivity() -> list[list[bool]]:
    """Exact 32x8 sensitivity matrix matching symbolic/exec/4_CRC/1byte_tbl.txt."""
    def run(byte_val: int) -> list[int]:
        st = [1] * 32
        for n in range(8):
            bit = (byte_val >> n) & 1
            t = bit ^ st[31]
            nxt = [t]
            for i in range(1, 32):
                nxt.append(st[i - 1] ^ t if i in CRC32_TAPS else st[i - 1])
            st = nxt
        return st

    base = run(0)
    cols = [run(1 << b) for b in range(8)]
    # row i corresponds to printed state i = state[31 - i]
    return [[bool(cols[b][31 - i] ^ base[31 - i]) for b in range(8)] for i in range(32)]


# ---------------------------------------------------------------------------
# §17.1.1 XOR swap (static 32-bit + temporal 8-bit)
# ---------------------------------------------------------------------------

def _xor_swap_static(mode: str) -> str:
    decls: list[str] = []
    cons: list[str] = []
    if mode == "alias":
        # Aliased register: a = a ^ a; a = a ^ a; a = a ^ a (always 0!)
        for k in range(32):
            decls += [f"    a{k} ?", f"    t1_{k} ?", f"    t2_{k} ?", f"    o{k} ?"]
            cons += [
                f"    [ t1_{k} <=> (a{k} <=> !a{k}) ]",
                f"    [ t2_{k} <=> (t1_{k} <=> !t1_{k}) ]",
                f"    [ o{k} <=> (t2_{k} <=> !t2_{k}) ]",
            ]
        # Require nonzero initial value AND check whether o == a (must be UNSAT!)
        cons.append("    [ " + " || ".join(f"a{k}" for k in range(32)) + " ]")
        cons.append("    [ " + " && ".join(f"(o{k} <=> a{k})" for k in range(32)) + " ]")
        return "// Ch17 §17.1.1 XOR swap aliasing bug: same-register swap never preserves nonzero a (UNSAT)\nProblem\n" + "\n".join(decls + cons) + "\n"

    for k in range(32):
        decls += [f"    x{k} ?", f"    y{k} ?", f"    t1_{k} ?", f"    ny{k} ?", f"    nx{k} ?"]
        cons += [
            f"    [ t1_{k} <=> (x{k} <=> !y{k}) ]",
            f"    [ ny{k} <=> (y{k} <=> !t1_{k}) ]",
            f"    [ nx{k} <=> (t1_{k} <=> !ny{k}) ]",
        ]
    if mode == "consistency":
        xv, yv = 0x12345678, 0x9ABCDEF0
        for k in range(32):
            cons.append(f"    [ x{k} ]" if ((xv >> k) & 1) else f"    [ !x{k} ]")
            cons.append(f"    [ y{k} ]" if ((yv >> k) & 1) else f"    [ !y{k} ]")
        hdr = "Ch17 §17.1.1 XOR swap consistency on (0x12345678, 0x9ABCDEF0)"
    elif mode == "equiv":
        # Search for any counterexample where (nx, ny) != (y, x)
        diffs = [f"!(nx{k} <=> y{k})" for k in range(32)] + [f"!(ny{k} <=> x{k})" for k in range(32)]
        cons.append("    [ " + " || ".join(diffs) + " ]")
        hdr = "Ch17 §17.1.1 XOR swap full 32-bit equivalence over all 2^64 pairs (UNSAT)"
    else:
        raise ValueError(mode)
    return f"// {hdr}\nProblem\n" + "\n".join(decls + cons) + "\n"


def _xor_swap_temporal(mode: str) -> str:
    lines = [
        f"// Ch17 §17.1.1 Temporal 4-tick XOR swap register machine ({mode})",
        "final Init",
    ]
    for k in range(8):
        lines.append(f"    final x{k} ?")
        lines.append(f"    final y{k} ?")
    if mode == "consistency":
        xv, yv = 0x5A, 0xC3
        for k in range(8):
            lines.append(f"    [ x{k} ]" if ((xv >> k) & 1) else f"    [ !x{k} ]")
            lines.append(f"    [ y{k} ]" if ((yv >> k) & 1) else f"    [ !y{k} ]")
    lines += [
        "xor tick",
        "    initial t0 --> t1",
        "    t1 --> t2",
        "    t2 --> t3",
        "    t3 --> t3",
        "final Reg",
    ]
    for k in range(8):
        lines.append(f"    x{k} ?")
        lines.append(f"    y{k} ?")
    for k in range(8):
        # t0: Reg = Init
        lines.append(f"    [ tick.t0 => ((x{k} <=> Init.x{k}) && (y{k} <=> Init.y{k})) ]")
        # t0 -> t1: X := X ^ Y, Y unchanged
        lines.append(f"    [ tick.t0 => (((X x{k}) <=> (x{k} <=> !y{k})) && ((X y{k}) <=> y{k})) ]")
        # t1 -> t2: Y := Y ^ X, X unchanged
        lines.append(f"    [ tick.t1 => (((X x{k}) <=> x{k}) && ((X y{k}) <=> (y{k} <=> !x{k}))) ]")
        # t2 -> t3: X := X ^ Y, Y unchanged
        lines.append(f"    [ tick.t2 => (((X x{k}) <=> (x{k} <=> !y{k})) && ((X y{k}) <=> y{k})) ]")
        # t3 -> t3: hold
        lines.append(f"    [ tick.t3 => (((X x{k}) <=> x{k}) && ((X y{k}) <=> y{k})) ]")
    if mode == "equiv":
        diffs = [f"!(Reg.x{k} <=> Init.y{k})" for k in range(8)] + [f"!(Reg.y{k} <=> Init.x{k})" for k in range(8)]
        lines.append("[ tick.t3 => (" + " || ".join(diffs) + ") ]")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §17.1.2 Endianness swap (2_assembly/1.py)
# ---------------------------------------------------------------------------

def _endian_swap(mode: str) -> str:
    """Exact 12-instruction x86 endianness swap from symbolic/exec/2_assembly/1.py."""
    decls: list[str] = []
    cons: list[str] = []
    for k in range(32):
        decls.append(f"    in{k} ?")
        decls.append(f"    out{k} ?")
    # Sequence:
    # eax1 = (in & 0x0000FF00) | (in << 16)
    # edx1 = (in & 0x00FF0000) | (in >> 16)
    # out  = (eax1 << 8) | (edx1 >> (7 if mutated else 8))
    shr_amt = 7 if mode == "mutated" else 8

    def bit_or(a: str | None, b: str | None) -> str | None:
        if a is None:
            return b
        if b is None:
            return a
        return f"({a} || {b})"

    eax1: list[str | None] = []
    edx1: list[str | None] = []
    for k in range(32):
        a_and = f"in{k}" if 8 <= k < 16 else None
        a_shl = f"in{k - 16}" if k >= 16 else None
        eax1.append(bit_or(a_and, a_shl))

        d_and = f"in{k}" if 16 <= k < 24 else None
        d_shr = f"in{k + 16}" if k < 16 else None
        edx1.append(bit_or(d_and, d_shr))

    for k in range(32):
        lhs = eax1[k - 8] if k >= 8 else None
        rhs = edx1[k + shr_amt] if k + shr_amt < 32 else None
        expr = bit_or(lhs, rhs)
        if expr is None:
            cons.append(f"    [ !out{k} ]")
        else:
            cons.append(f"    [ out{k} <=> {expr} ]")

    # Spec: bswap32 maps byte b (0..3) to byte (3 - b)
    spec_bit = [f"in{(3 - (k // 8)) * 8 + (k % 8)}" for k in range(32)]
    if mode == "consistency":
        val = 0x12345678
        for k in range(32):
            cons.append(f"    [ in{k} ]" if ((val >> k) & 1) else f"    [ !in{k} ]")
        hdr = "Ch17 §17.1.2 Endianness swap consistency on 0x12345678 -> 0x78563412"
    elif mode in ("equiv", "mutated"):
        diffs = [f"!(out{k} <=> {spec_bit[k]})" for k in range(32)]
        cons.append("    [ " + " || ".join(diffs) + " ]")
        hdr = (
            "Ch17 §17.1.2 Endianness swap full 32-bit equivalence to bswap32 (UNSAT)"
            if mode == "equiv"
            else "Ch17 §17.1.2 Endianness swap mutated (shr edx, 7) counterexample"
        )
    else:
        raise ValueError(mode)
    return f"// {hdr}\nProblem\n" + "\n".join(decls + cons) + "\n"


# ---------------------------------------------------------------------------
# §17.1.3 Fast Fourier Transform (exact real Z3 models: 4-point complex & 8-point real)
# ---------------------------------------------------------------------------

def _fft4_real(mode: str) -> str:
    sign = "+" if mode == "mutated" else "-"
    lines = [
        f"// Ch17 §17.1.3 4-point complex radix-2 Cooley-Tukey FFT vs direct DFT ({mode})",
        "Problem",
    ]
    for j in range(4):
        lines += [f"    xr{j} -> real", f"    xi{j} -> real"]
    if mode == "consistency":
        for j, v in enumerate((1, 2, 3, 4)):
            lines += [f"    [ xr{j} = {v}.0 ]", f"    [ xi{j} = 0.0 ]"]
    # Radix-2 butterfly: E = FFT([x0, x2]), O = FFT([x1, x3]), w = -i (or +i when mutated)
    lines += [
        "    er0 -> real = xr0 + xr2",
        "    ei0 -> real = xi0 + xi2",
        "    er1 -> real = xr0 - xr2",
        "    ei1 -> real = xi0 - xi2",
        "    or0 -> real = xr1 + xr3",
        "    oi0 -> real = xi1 + xi3",
        "    or1 -> real = xr1 - xr3",
        "    oi1 -> real = xi1 - xi3",
        "    // k=0: E0 + O0, k=2: E0 - O0",
        "    fr0 -> real = er0 + or0",
        "    fi0 -> real = ei0 + oi0",
        "    fr2 -> real = er0 - or0",
        "    fi2 -> real = ei0 - oi0",
        "    // k=1: E1 + (-i)*O1 = (er1 + oi1) + i*(ei1 - or1); k=3: E1 - (-i)*O1",
        f"    wr1 -> real = {('(-oi1)' if mode == 'mutated' else 'oi1')}",
        f"    wi1 -> real = {('or1' if mode == 'mutated' else '(-or1)')}",
        "    fr1 -> real = er1 + wr1",
        "    fi1 -> real = ei1 + wi1",
        "    fr3 -> real = er1 - wr1",
        "    fi3 -> real = ei1 - wi1",
        "    // Direct 4-point DFT: X_k = sum_j x_j * (-i)^(j*k)",
        "    dr0 -> real = xr0 + xr1 + xr2 + xr3",
        "    di0 -> real = xi0 + xi1 + xi2 + xi3",
        "    dr1 -> real = xr0 + xi1 - xr2 - xi3",
        "    di1 -> real = xi0 - xr1 - xi2 + xr3",
        "    dr2 -> real = xr0 - xr1 + xr2 - xr3",
        "    di2 -> real = xi0 - xi1 + xi2 - xi3",
        "    dr3 -> real = xr0 - xi1 - xr2 + xi3",
        "    di3 -> real = xi0 + xr1 - xi2 - xr3",
    ]
    if mode in ("equiv", "mutated"):
        diffs = [f"fr{k} != dr{k} || fi{k} != di{k}" for k in range(4)]
        lines.append("    [ " + " || ".join(diffs) + " ]")
    elif mode == "roundtrip":
        # Exact inverse 4-point FFT: x_j_rec = sum_k F_k * (+i)^(j*k) must equal 4 * x_j over all C^4!
        lines += [
            "    rr0 -> real = fr0 + fr1 + fr2 + fr3",
            "    ri0 -> real = fi0 + fi1 + fi2 + fi3",
            "    rr1 -> real = fr0 - fi1 - fr2 + fi3",
            "    ri1 -> real = fi0 + fr1 - fi2 - fr3",
            "    rr2 -> real = fr0 - fr1 + fr2 - fr3",
            "    ri2 -> real = fi0 - fi1 + fi2 - fi3",
            "    rr3 -> real = fr0 + fi1 - fr2 - fi3",
            "    ri3 -> real = fi0 - fr1 - fi2 + fr3",
            "    [ rr0 != 4.0*xr0 || ri0 != 4.0*xi0 || rr1 != 4.0*xr1 || ri1 != 4.0*xi1 || rr2 != 4.0*xr2 || ri2 != 4.0*xi2 || rr3 != 4.0*xr3 || ri3 != 4.0*xi3 ]",
        ]
    elif mode != "consistency":
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def _fft8_real(mode: str) -> str:
    """Exact 8-point real-input radix-2 FFT vs direct DFT matching 3_FFT/FFT.py (n=8)."""
    lines = [
        f"// Ch17 §17.1.3 8-point radix-2 Cooley-Tukey FFT vs direct DFT ({mode})",
        "Problem",
        "    invSqrt2 -> real",
        "    [ invSqrt2 > 0.0 ]",
        "    [ 2.0 * invSqrt2 * invSqrt2 = 1.0 ]",
    ]
    for j in range(8):
        lines.append(f"    x{j} -> real")
    if mode == "consistency":
        # Impulse at index 1 -> X_k = w_8^k
        for j in range(8):
            lines.append(f"    [ x{j} = {1 if j == 1 else 0}.0 ]")
    lines += [
        "    e02p -> real = x0 + x4",
        "    e02m -> real = x0 - x4",
        "    e26p -> real = x2 + x6",
        "    e26m -> real = x2 - x6",
        "    o15p -> real = x1 + x5",
        "    o15m -> real = x1 - x5",
        "    o37p -> real = x3 + x7",
        "    o37m -> real = x3 - x7",
        "    // Butterfly outputs f0..f7 (real and imag parts)",
        "    f0r -> real = (e02p + e26p) + (o15p + o37p)",
        "    f0i -> real = 0.0",
        "    f4r -> real = (e02p + e26p) - (o15p + o37p)",
        "    f4i -> real = 0.0",
        "    t1r -> real = invSqrt2 * (o15m - o37m)",
        "    t1i -> real = -invSqrt2 * (o15m + o37m)",
        "    f1r -> real = e02m + t1r",
        "    f1i -> real = -e26m + t1i",
        "    f5r -> real = e02m - t1r",
        "    f5i -> real = -e26m - t1i",
        "    f2r -> real = e02p - e26p",
        "    f2i -> real = -(o15p - o37p)",
        "    f6r -> real = e02p - e26p",
        "    f6i -> real = o15p - o37p",
        f"    t3r -> real = {'invSqrt2 * (o15m - o37m)' if mode == 'mutated' else 'invSqrt2 * (-o15m + o37m)'}",
        "    t3i -> real = invSqrt2 * (-o15m - o37m)",
        "    f3r -> real = e02m + t3r",
        "    f3i -> real = e26m + t3i",
        "    f7r -> real = e02m - t3r",
        "    f7i -> real = e26m - t3i",
        "    // Direct 8-point DFT over all 8 bins",
        "    d0r -> real = x0 + x1 + x2 + x3 + x4 + x5 + x6 + x7",
        "    d0i -> real = 0.0",
        "    d1r -> real = x0 + invSqrt2 * x1 - invSqrt2 * x3 - x4 - invSqrt2 * x5 + invSqrt2 * x7",
        "    d1i -> real = -invSqrt2 * x1 - x2 - invSqrt2 * x3 + invSqrt2 * x5 + x6 + invSqrt2 * x7",
        "    d2r -> real = x0 - x2 + x4 - x6",
        "    d2i -> real = -x1 + x3 - x5 + x7",
        "    d3r -> real = x0 - invSqrt2 * x1 + invSqrt2 * x3 - x4 + invSqrt2 * x5 - invSqrt2 * x7",
        "    d3i -> real = -invSqrt2 * x1 + x2 - invSqrt2 * x3 + invSqrt2 * x5 - x6 + invSqrt2 * x7",
        "    d4r -> real = x0 - x1 + x2 - x3 + x4 - x5 + x6 - x7",
        "    d4i -> real = 0.0",
        "    d5r -> real = x0 - invSqrt2 * x1 + invSqrt2 * x3 - x4 + invSqrt2 * x5 - invSqrt2 * x7",
        "    d5i -> real = invSqrt2 * x1 - x2 + invSqrt2 * x3 - invSqrt2 * x5 + x6 - invSqrt2 * x7",
        "    d6r -> real = x0 - x2 + x4 - x6",
        "    d6i -> real = x1 - x3 + x5 - x7",
        "    d7r -> real = x0 + invSqrt2 * x1 - invSqrt2 * x3 - x4 - invSqrt2 * x5 + invSqrt2 * x7",
        "    d7i -> real = invSqrt2 * x1 + x2 + invSqrt2 * x3 - invSqrt2 * x5 - x6 - invSqrt2 * x7",
    ]
    if mode in ("equiv", "mutated"):
        diffs = [f"f{k}r != d{k}r || f{k}i != d{k}i" for k in range(8)]
        lines.append("    [ " + " || ".join(diffs) + " ]")
    elif mode != "consistency":
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §17.1.4 CRC-32 bit sensitivity matrix (4_CRC/1.py, 2.py, 1byte_tbl.txt)
# ---------------------------------------------------------------------------

def _crc32_sensitivity(mode: str) -> str:
    """Model 4_CRC/1.py 32-bit shift register and verify all 32x8 entries of 1byte_tbl.txt."""
    decls: list[str] = []
    cons: list[str] = []

    def emit_crc32_chain(pfx: str, in_bits: list[str]) -> list[tuple[str | None, bool]]:
        state: list[tuple[str | None, bool]] = [(None, True)] * 32

        def exor(a: tuple[str | None, bool], b: tuple[str | None, bool], nm: str) -> tuple[str | None, bool]:
            va, ia = a
            vb, ib = b
            if va is None:
                return (vb, ib ^ ia)
            if vb is None:
                return (va, ia ^ ib)
            if va == vb:
                return (None, ia ^ ib)
            decls.append(f"    {nm} ?")
            cons.append(f"    [ {nm} <=> ({va} <=> !{vb}) ]")
            return (nm, ia ^ ib)

        for n in range(8):
            t = exor((in_bits[n], False), state[31], f"{pfx}_t{n}")
            nxt: list[tuple[str | None, bool]] = [t]
            for i in range(1, 32):
                if i in CRC32_TAPS:
                    nxt.append(exor(state[i - 1], t, f"{pfx}_s{n}_{i}"))
                else:
                    nxt.append(state[i - 1])
            state = nxt
        return state

    for b in range(8):
        decls.append(f"    a{b} ?")
    st_a = emit_crc32_chain("a", [f"a{b}" for b in range(8)])

    if mode == "consistency":
        for b in range(8):
            cons.append(f"    [ !a{b} ]")
        # Expose printed state[31 - i] as out{i}
        for i in range(32):
            v, inv = st_a[31 - i]
            decls.append(f"    out{i} ?")
            if v is None:
                cons.append(f"    [ out{i} ]" if inv else f"    [ !out{i} ]")
            else:
                cons.append(f"    [ out{i} <=> !{v} ]" if inv else f"    [ out{i} <=> {v} ]")
        return "// Ch17 §17.1.4 4_CRC/1.py 1-byte consistency on input 0x00\nProblem\n" + "\n".join(decls + cons) + "\n"

    # Differential sensitivity: b = a ^ (1 << flipBit)
    decls.append("    xor flip")
    for b in range(8):
        decls.append(f"        f{b}")
    for b in range(8):
        decls.append(f"    b{b} ?")
        cons.append(f"    [ b{b} <=> (a{b} <=> !flip.f{b}) ]")
    st_b = emit_crc32_chain("b", [f"b{b}" for b in range(8)])

    tbl = _crc32_1byte_sensitivity()
    if mode == "mutated":
        tbl[0][2] = not tbl[0][2]  # flip one cell of 1byte_tbl.txt

    # Difference bit d{i} = st_a[31 - i] XOR st_b[31 - i]
    mismatch_terms: list[str] = []
    for i in range(32):
        va, ia = st_a[31 - i]
        vb, ib = st_b[31 - i]
        decls.append(f"    d{i} ?")
        if va is None and vb is None:
            cons.append(f"    [ d{i} ]" if (ia ^ ib) else f"    [ !d{i} ]")
        elif va is None:
            cons.append(f"    [ d{i} <=> !{vb} ]" if (ia ^ ib) else f"    [ d{i} <=> {vb} ]")
        elif vb is None:
            cons.append(f"    [ d{i} <=> !{va} ]" if (ia ^ ib) else f"    [ d{i} <=> {va} ]")
        elif va == vb:
            cons.append(f"    [ d{i} ]" if (ia ^ ib) else f"    [ !d{i} ]")
        else:
            if ia ^ ib:
                cons.append(f"    [ d{i} <=> ({va} <=> {vb}) ]")
            else:
                cons.append(f"    [ d{i} <=> ({va} <=> !{vb}) ]")

        # Expected diff bit for chosen flip.f{b} from 1byte_tbl.txt
        true_cols = [f"flip.f{b}" for b in range(8) if tbl[i][b]]
        if not true_cols:
            mismatch_terms.append(f"d{i}")
        else:
            spec_expr = "(" + " || ".join(true_cols) + ")"
            mismatch_terms.append(f"!(d{i} <=> {spec_expr})")

    cons.append("    [ " + " || ".join(mismatch_terms) + " ]")
    hdr = (
        "Ch17 §17.1.4 4_CRC/1byte_tbl.txt differential sensitivity proof across all 8x256 inputs (UNSAT)"
        if mode == "equiv"
        else "Ch17 §17.1.4 4_CRC/1byte_tbl.txt mutated sensitivity table counterexample"
    )
    return f"// {hdr}\nProblem\n" + "\n".join(decls + cons) + "\n"


# ---------------------------------------------------------------------------
# §17.1.5 OpenWatcom LCG seed recovery (5_LCG/Z3_solve.py)
# ---------------------------------------------------------------------------

def _lcg_model(mode: str, outputs: list[int] | None = None) -> str:
    decls: list[str] = []
    cons: list[str] = []

    def add_bits(pfx: str, width: int, a_bits: list[str], b_bits: list[str]) -> list[str]:
        out: list[str] = []
        carry = "0"
        for k in range(width):
            a, b = a_bits[k], b_bits[k]
            terms = [t for t in (a, b, carry) if t != "0"]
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

    def lcg_step(pfx: str, width: int, x_bits: list[str]) -> list[str]:
        summands: list[list[str]] = [[("1" if ((LCG_C >> k) & 1) else "0") for k in range(width)]]
        for sh in LCG_A_SHIFTS:
            if sh < width:
                summands.append(["0"] * sh + x_bits[: width - sh])
        lvl = 0
        while len(summands) > 1:
            nxt: list[list[str]] = []
            for j in range(0, len(summands), 2):
                if j + 1 < len(summands):
                    nxt.append(add_bits(f"{pfx}_{lvl}_{j}", width, summands[j], summands[j + 1]))
                else:
                    nxt.append(summands[j])
            summands = nxt
            lvl += 1
        return summands[0]

    if mode == "bit31-invariance":
        # Exact Z3 modular proof over all 2^32 seeds: flipping bit 31 (+ 2^31) never changes (x*a+c) mod 2^31!
        return "\n".join([
            "// Ch17 §17.1.5 OpenWatcom LCG bit-31 unobservability over all 2^32 seeds (UNSAT)",
            "Problem",
            "    x -> integer",
            "    [ x >= 0 && x < 2147483648 ]",
            "    x_hi -> integer = x + 2147483648",
            "    s_lo -> integer = (x * 1103515245 + 12345) % 2147483648",
            "    s_hi -> integer = (x_hi * 1103515245 + 12345) % 2147483648",
            "    [ s_lo != s_hi ]",
        ]) + "\n"

    assert outputs is not None
    for k in range(31):
        decls.append(f"    x{k} ?")
    cur = [f"x{k}" for k in range(31)]
    for si, want in enumerate(outputs):
        cur = lcg_step(f"m{si}", 31, cur)
        for k in range(15):
            cons.append(f"    [ {cur[16 + k]} ]" if ((want >> k) & 1) else f"    [ !{cur[16 + k]} ]")
    hdr = f"Ch17 §17.1.5 OpenWatcom LCG 31-bit seed recovery from {len(outputs)} outputs {outputs}"
    return f"// {hdr}\nProblem\n" + "\n".join(decls + cons) + "\n"


# ---------------------------------------------------------------------------
# §17.1.6 TGIF path constraints (6_TGIF/Z3_solve1.py, Z3_solve2.py, KLEE/CBMC)
# ---------------------------------------------------------------------------

def _tgif1_model(mode: str, fixed_ts: int | None = None) -> str:
    lines = [
        f"// Ch17 §17.1.6 TGIF Example 1 path constraints ({mode})",
        "Problem",
        "    ts -> integer",
        "    dayno -> integer",
        "    wday -> integer",
        "    [ ts >= 0 && ts <= 4294967295 ]",
        "    [ dayno = ts / 86400 ]",
        "    [ wday = (dayno + 4) % 7 ]",
    ]
    if mode == "friday-min":
        lines += ["    [ ts > 0 ]", "    [ wday = 5 ]", "    [ ts <= 86400 ]"]
    elif mode == "friday-below-min":
        lines += ["    [ ts > 0 ]", "    [ wday = 5 ]", "    [ ts < 86400 ]"]
    elif mode == "not-friday":
        lines += ["    [ wday != 5 ]", "    [ ts = 0 ]"]
    elif mode == "witness":
        assert fixed_ts is not None
        lines += [f"    [ ts = {fixed_ts} ]", "    [ wday = 5 ]"]
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def _tgif2_model(mode: str, fixed_ts: int | None = None) -> str:
    lines = [
        f"// Ch17 §17.1.6 TGIF Example 2 lets_party() 3-path constraints ({mode})",
        "Problem",
        "    ts -> integer",
        "    dayno -> integer",
        "    wday -> integer",
        "    hour -> integer",
        "    xor path",
        "        notFriday",
        "        fridayEarly",
        "        partyTime",
        "    [ ts >= 0 && ts <= 4294967295 ]",
        "    [ dayno = ts / 86400 ]",
        "    [ wday = (dayno + 4) % 7 ]",
        "    [ hour = (ts % 86400) / 3600 ]",
        "    [ path.notFriday <=> (wday != 5) ]",
        "    [ path.fridayEarly <=> (wday = 5 && (hour < 18 || hour > 23)) ]",
        "    [ path.partyTime <=> (wday = 5 && hour >= 18 && hour <= 23) ]",
    ]
    if mode == "party-min":
        lines += ["    [ path.partyTime ]", "    [ ts <= 151200 ]"]
    elif mode == "party-below-min":
        lines += ["    [ path.partyTime ]", "    [ ts < 151200 ]"]
    elif mode == "path-notfriday":
        lines += ["    [ path.notFriday ]", "    [ ts = 0 ]"]
    elif mode == "path-fridayearly":
        lines += ["    [ path.fridayEarly ]", "    [ ts = 86400 ]"]
    elif mode == "witness":
        assert fixed_ts is not None
        lines += [f"    [ ts = {fixed_ts} ]", "    [ path.partyTime ]"]
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §17.1.7 Division by zero (7_div/1.py)
# ---------------------------------------------------------------------------

def _div_by_zero(mode: str) -> str:
    lines = [
        "//# OPTIONS --minint=-64 --maxint=63",
        f"// Ch17 §17.1.7 Division-by-zero denominator 2*y + 4*z - 12 = 0 ({mode})",
        "Problem",
        "    y -> integer",
        "    z -> integer",
        "    [ y >= -6 && y <= 10 ]",
        "    [ z >= -2 && z <= 6 ]",
        "    [ y * 2 + z * 4 - 12 = 0 ]",
    ]
    if mode == "odd-y-unsat":
        lines.append("    [ y % 2 != 0 ]")
    elif mode != "bounded":
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §17.1.8 Merge sort symbolic & stability verification (8_sorting/1.py)
# ---------------------------------------------------------------------------

def _merge_sort_6(mode: str) -> str:
    """Exact 6-element recursive stable merge sort matching symbolic/exec/8_sorting/1.py.

    Splits [0..5] into left=[0,1,2] (0 + merge(1,2)) and right=[3,4,5] (3 + merge(4,5)),
    then merges the two sorted 3-element halves with stable <= comparison.
    Tracks both value (v) and original input index (id in 0..5).
    """
    maxint = 31 if mode == "concrete" else 7
    lines = [
        f"//# OPTIONS --minint=0 --maxint={maxint}",
        f"// Ch17 §17.1.8 6-element stable merge sort from 8_sorting/1.py ({mode})",
        "Problem",
    ]
    # Inputs a0..a5
    for i in range(6):
        lines.append(f"    a{i} -> integer")
        if mode == "concrete":
            val = [22, 7, 2, 1, 8, 4][i]
            lines.append(f"    [ a{i} = {val} ]")
        elif mode == "synth-perm":
            lines.append(f"    [ a{i} >= 1 && a{i} <= 6 ]")
        else:
            lines.append(f"    [ a{i} >= 0 && a{i} <= 5 ]")
    if mode == "synth-perm":
        for i in range(6):
            for j in range(i + 1, 6):
                lines.append(f"    [ a{i} != a{j} ]")

    # Helper to emit stable 2-element merge of (v1, id1) and (v2, id2)
    def emit_merge2(pfx: str, v1: str, id1: str, v2: str, id2: str) -> list[tuple[str, str]]:
        lines.extend([
            f"    {pfx}_le ?",
            f"    [ {pfx}_le <=> ({v1} <= {v2}) ]",
            f"    {pfx}_v0 -> integer = if {pfx}_le then {v1} else {v2}",
            f"    {pfx}_i0 -> integer = if {pfx}_le then {id1} else {id2}",
            f"    {pfx}_v1 -> integer = if {pfx}_le then {v2} else {v1}",
            f"    {pfx}_i1 -> integer = if {pfx}_le then {id2} else {id1}",
        ])
        return [(f"{pfx}_v0", f"{pfx}_i0"), (f"{pfx}_v1", f"{pfx}_i1")]

    # Stable merge of 1-element (v0, id0) and sorted 2-element [(u0,j0), (u1,j1)]
    def emit_merge1_2(pfx: str, v0: str, id0: str, u: list[tuple[str, str]]) -> list[tuple[str, str]]:
        u0, j0 = u[0]
        u1, j1 = u[1]
        lines.extend([
            f"    {pfx}_c0 ?",
            f"    [ {pfx}_c0 <=> ({v0} <= {u0}) ]",
            f"    {pfx}_c1 ?",
            f"    [ {pfx}_c1 <=> ({v0} <= {u1}) ]",
            f"    {pfx}_v0 -> integer = if {pfx}_c0 then {v0} else {u0}",
            f"    {pfx}_i0 -> integer = if {pfx}_c0 then {id0} else {j0}",
            f"    {pfx}_v1 -> integer = if {pfx}_c0 then {u0} else (if {pfx}_c1 then {v0} else {u1})",
            f"    {pfx}_i1 -> integer = if {pfx}_c0 then {j0} else (if {pfx}_c1 then {id0} else {j1})",
            f"    {pfx}_v2 -> integer = if {pfx}_c1 then {u1} else {v0}",
            f"    {pfx}_i2 -> integer = if {pfx}_c1 then {j1} else {id0}",
        ])
        return [(f"{pfx}_v{k}", f"{pfx}_i{k}") for k in range(3)]

    # Left half: merge([a0], merge([a1], [a2]))
    l12 = emit_merge2("l12", "a1", "1", "a2", "2")
    L = emit_merge1_2("L", "a0", "0", l12)
    # Right half: merge([a3], merge([a4], [a5]))
    r45 = emit_merge2("r45", "a4", "4", "a5", "5")
    R = emit_merge1_2("R", "a3", "3", r45)

    # Final stable merge of sorted L[0..2] and R[0..2] by explicit step pointers li_t, ri_t (t=0..5)
    # At step t: take L[li] iff ri == 3 || (li < 3 && L[li].v <= R[ri].v)
    lines += [
        "    li0 -> integer = 0",
        "    ri0 -> integer = 0",
    ]
    for t in range(6):
        lines += [
            f"    lv{t} -> integer = if li{t} = 0 then {L[0][0]} else (if li{t} = 1 then {L[1][0]} else {L[2][0]})",
            f"    lid{t} -> integer = if li{t} = 0 then {L[0][1]} else (if li{t} = 1 then {L[1][1]} else {L[2][1]})",
            f"    rv{t} -> integer = if ri{t} = 0 then {R[0][0]} else (if ri{t} = 1 then {R[1][0]} else {R[2][0]})",
            f"    rid{t} -> integer = if ri{t} = 0 then {R[0][1]} else (if ri{t} = 1 then {R[1][1]} else {R[2][1]})",
            f"    takeL{t} ?",
            f"    [ takeL{t} <=> (ri{t} = 3 || (li{t} < 3 && lv{t} <= rv{t})) ]",
            f"    ov{t} -> integer = if takeL{t} then lv{t} else rv{t}",
            f"    oid{t} -> integer = if takeL{t} then lid{t} else rid{t}",
        ]
        if t < 5:
            lines += [
                f"    li{t+1} -> integer = if takeL{t} then li{t} + 1 else li{t}",
                f"    ri{t+1} -> integer = if takeL{t} then ri{t} else ri{t} + 1",
            ]

    if mode == "synth-perm":
        # Target permutation from 8_sorting/result.txt: [input4, input3, input6, input2, input5, input1] -> [3, 2, 5, 1, 4, 0]
        for t, want_id in enumerate((3, 2, 5, 1, 4, 0)):
            lines.append(f"    [ oid{t} = {want_id} ]")
    elif mode == "sorted-equiv":
        # Counterexample search: either unsorted (ov[t] > ov[t+1]) OR unstable tie (ov[t] == ov[t+1] && oid[t] > oid[t+1])
        bad = [f"(ov{t} > ov{t+1} || (ov{t} = ov{t+1} && oid{t} > oid{t+1}))" for t in range(5)]
        lines.append("    [ " + " || ".join(bad) + " ]")
    elif mode != "concrete":
        raise ValueError(mode)

    return "\n".join(lines) + "\n"


def build_all() -> dict[Path, str]:
    files: dict[Path, str] = {}

    def add(rel: str, text: str) -> None:
        files[ROOT / rel] = text

    # §17.1.1 XOR swap
    add("xor-swap/xor-swap-consistency.cfr", _xor_swap_static("consistency"))
    add("xor-swap/xor-swap-equiv.cfr", _xor_swap_static("equiv"))
    add("xor-swap/xor-swap-alias-bug.cfr", _xor_swap_static("alias"))
    add("xor-swap/xor-swap-temporal-consistency.cfr", _xor_swap_temporal("consistency"))
    add("xor-swap/xor-swap-temporal-equiv.cfr", _xor_swap_temporal("equiv"))

    # §17.1.2 Endianness swap
    add("endian-swap/endian-swap-consistency.cfr", _endian_swap("consistency"))
    add("endian-swap/endian-swap-equiv.cfr", _endian_swap("equiv"))
    add("endian-swap/endian-swap-mutated.cfr", _endian_swap("mutated"))

    # §17.1.3 FFT
    add("fft/fft4-consistency.cfr", _fft4_real("consistency"))
    add("fft/fft4-equiv.cfr", _fft4_real("equiv"))
    add("fft/fft4-roundtrip.cfr", _fft4_real("roundtrip"))
    add("fft/fft4-mutated.cfr", _fft4_real("mutated"))
    add("fft/fft8-consistency.cfr", _fft8_real("consistency"))
    add("fft/fft8-equiv.cfr", _fft8_real("equiv"))
    add("fft/fft8-mutated.cfr", _fft8_real("mutated"))

    # §17.1.4 CRC-32 bit sensitivity
    add("crc32-sym/crc32-sym-consistency.cfr", _crc32_sensitivity("consistency"))
    add("crc32-sym/crc32-sym-diff-equiv.cfr", _crc32_sensitivity("equiv"))
    add("crc32-sym/crc32-sym-diff-mutated.cfr", _crc32_sensitivity("mutated"))

    # §17.1.5 LCG seed recovery
    add("lcg/lcg-2outputs.cfr", _lcg_model("recover", [4583, 16304]))
    add("lcg/lcg-3outputs.cfr", _lcg_model("recover", [4583, 16304, 14440]))
    add("lcg/lcg-bit31-invariance.cfr", _lcg_model("bit31-invariance"))

    # §17.1.6 TGIF path constraints
    add("tgif/tgif1-friday-min.cfr", _tgif1_model("friday-min"))
    add("tgif/tgif1-friday-below-min.cfr", _tgif1_model("friday-below-min"))
    add("tgif/tgif1-not-friday.cfr", _tgif1_model("not-friday"))
    add("tgif/tgif1-witness-cbmc.cfr", _tgif1_model("witness", 2977521920))
    add("tgif/tgif1-witness-klee.cfr", _tgif1_model("witness", 3359753856))
    add("tgif/tgif2-party-min.cfr", _tgif2_model("party-min"))
    add("tgif/tgif2-party-below-min.cfr", _tgif2_model("party-below-min"))
    add("tgif/tgif2-path-notfriday.cfr", _tgif2_model("path-notfriday"))
    add("tgif/tgif2-path-fridayearly.cfr", _tgif2_model("path-fridayearly"))
    add("tgif/tgif2-witness-z3.cfr", _tgif2_model("witness", 154799))
    add("tgif/tgif2-witness-klee.cfr", _tgif2_model("witness", 159744))
    add("tgif/tgif2-witness-cbmc.cfr", _tgif2_model("witness", 165600))

    # §17.1.7 Division by zero
    add("div-by-zero/div-by-zero-bounded.cfr", _div_by_zero("bounded"))
    add("div-by-zero/div-by-zero-odd-y-unsat.cfr", _div_by_zero("odd-y-unsat"))

    # §17.1.8 Merge sort
    add("merge-sort/merge-sort-concrete.cfr", _merge_sort_6("concrete"))
    add("merge-sort/merge-sort-synth-perm.cfr", _merge_sort_6("synth-perm"))
    add("merge-sort/merge-sort-sorted-equiv.cfr", _merge_sort_6("sorted-equiv"))

    return files


def main() -> None:
    files = build_all()
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f"Generated {len(files)} Symbolic Execution Clafer models under {ROOT}")


if __name__ == "__main__":
    main()
