"""Generate Clafer models for SSBE Chapter 4 (Proofs, §§4.1-4.7, 4.9-4.13)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# §4.1 & §4.2: Bizarre XOR alternative
# ---------------------------------------------------------------------------

def _gen_xor_models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. 64-bit SMT-LIB form: (x + y) - ((x & y) << 1) == x ^ y
    out["xor/bizarre-64-consistency.cfr"] = (
        "// SSBE 4.1.1: 64-bit bizarre XOR consistency witness (native bv64).\n"
        "proof\n"
        "  x -> bv64\n"
        "  y -> bv64\n"
        "  lhs -> bv64\n"
        "  rhs -> bv64\n"
        "  [ x = 0x5555555555555555 && y = 0x3333333333333333 ]\n"
        "  [ lhs = (x + y) - ((x & y) << 1) ]\n"
        "  [ rhs = x ^ y ]\n"
        "  [ lhs = rhs ]\n"
    )
    out["xor/bizarre-64-equiv.cfr"] = (
        "// SSBE 4.1.1: 64-bit (x + y) - ((x & y) << 1) != (x ^ y) counterexample search (UNSAT, native bv64).\n"
        "proof\n"
        "  x -> bv64\n"
        "  y -> bv64\n"
        "  [ (x + y) - ((x & y) << 1) != (x ^ y) ]\n"
    )

    # 2. 64-bit XOR_SAT.py::chk2 miter: (-(x & y) << 1) + x + y == x ^ y
    out["xor/bizarre-64-neg-miter.cfr"] = (
        "// SSBE 4.2 (XOR_SAT.py chk2): 64-bit (-(x & y) << 1) + x + y != (x ^ y) miter (UNSAT, native bv64).\n"
        "proof\n"
        "  x -> bv64\n"
        "  y -> bv64\n"
        "  [ ((-(x & y)) << 1) + x + y != (x ^ y) ]\n"
    )

    # 3. 64-bit §4.1 mask32 bug: ((x & y) * 0x00000000FFFFFFFE) + x + y != x ^ y (SAT)
    out["xor/bizarre-64-mask32-bug.cfr"] = (
        "// SSBE 4.1: 64-bit bug using 32-bit 0xFFFFFFFE instead of -2 (SAT counterexample, native bv64).\n"
        "proof\n"
        "  x -> bv64\n"
        "  y -> bv64\n"
        "  lhs -> bv64\n"
        "  rhs -> bv64\n"
        "  [ lhs = ((x & y) * 0x00000000FFFFFFFE) + x + y ]\n"
        "  [ rhs = x ^ y ]\n"
        "  [ lhs != rhs ]\n"
    )

    # 4. §4.2 prose sign-typo bug (XOR_SAT/main_EN.tex): ((x & y) * 2) - (x + y) != x ^ y (SAT)
    out["xor/bizarre-64-prose-sign-bug.cfr"] = (
        "// SSBE 4.2 prose typo: (x & y)*2 - (x + y) is -(x ^ y), not x ^ y (SAT counterexample, native bv64).\n"
        "proof\n"
        "  x -> bv64\n"
        "  y -> bv64\n"
        "  lhs -> bv64\n"
        "  rhs -> bv64\n"
        "  [ lhs = ((x & y) << 1) - (x + y) ]\n"
        "  [ rhs = x ^ y ]\n"
        "  [ lhs != rhs ]\n"
    )

    # 5. 8-bit XOR_SAT.py::chk1 multiplier miter: low8((x & y) * 0xFE) + x + y == x ^ y
    out["xor/mul8-consistency.cfr"] = (
        "// SSBE 4.2 (XOR_SAT.py chk1): 8-bit multiplier XOR consistency witness (native bv8).\n"
        "proof\n"
        "  x -> bv8\n"
        "  y -> bv8\n"
        "  lhs -> bv8\n"
        "  rhs -> bv8\n"
        "  [ x = 0x5A && y = 0x3C ]\n"
        "  [ lhs = ((x & y) * 0xFE) + x + y ]\n"
        "  [ rhs = x ^ y ]\n"
        "  [ lhs = rhs ]\n"
    )
    out["xor/mul8-equiv.cfr"] = (
        "// SSBE 4.2 (XOR_SAT.py chk1): 8-bit multiplier miter != XOR (UNSAT, native bv8).\n"
        "proof\n"
        "  x -> bv8\n"
        "  y -> bv8\n"
        "  [ ((x & y) * 0xFE) + x + y != (x ^ y) ]\n"
    )

    # 6. §4.1.2 Universal quantifier formulation in Clafer (`all x; y : Nibble`, 3-backend portable)
    base_nibbles = [
        "//# OPTIONS --minint=0 --maxint=64",
        "// SSBE 4.1.2: explicit universal quantifier over 4-bit unsigned words.",
        "abstract Nibble",
        "  val -> integer",
        "  b0 -> integer",
        "  b1 -> integer",
        "  b2 -> integer",
        "  b3 -> integer",
    ]
    for v in range(16):
        b0, b1, b2, b3 = (v >> 0) & 1, (v >> 1) & 1, (v >> 2) & 1, (v >> 3) & 1
        base_nibbles.append(f"n{v} : Nibble")
        base_nibbles.append(
            f"  [ val = {v} && b0 = {b0} && b1 = {b1} && b2 = {b2} && b3 = {b3} ]"
        )
    out["xor/quantified-nibbles.cfr"] = "\n".join(base_nibbles) + "\n"

    and_expr = "((a.b0 * b.b0) + 2 * (a.b1 * b.b1) + 4 * (a.b2 * b.b2) + 8 * (a.b3 * b.b3))"
    xor_expr = (
        "((a.b0 + b.b0 - 2 * a.b0 * b.b0) + 2 * (a.b1 + b.b1 - 2 * a.b1 * b.b1)"
        " + 4 * (a.b2 + b.b2 - 2 * a.b2 * b.b2) + 8 * (a.b3 + b.b3 - 2 * a.b3 * b.b3))"
    )
    out["xor/quantified-4bit-valid.cfr"] = (
        "//# OPTIONS --import=quantified-nibbles.cfr\n"
        "// Universal quantifier (forall a, b in 0..15): (a + b - 2*(a & b)) mod 16 = a ^ b (SAT).\n"
        "proved\n"
        "  k -> integer\n"
        "  [ k = 2 ]\n"
        f"  [ all a; b : Nibble | ((a.val + b.val - k * {and_expr}) % 16) = {xor_expr} ]\n"
    )
    out["xor/quantified-4bit-broken.cfr"] = (
        "//# OPTIONS --import=quantified-nibbles.cfr\n"
        "// Falsification check: replacing factor 2 by 1 fails the universal quantifier (UNSAT).\n"
        "proved\n"
        "  k -> integer\n"
        "  [ k = 1 ]\n"
        f"  [ all a; b : Nibble | ((a.val + b.val - k * {and_expr}) % 16) = {xor_expr} ]\n"
    )
    return out


# ---------------------------------------------------------------------------
# §4.3: 64-bit unsigned Dietz's formula
# ---------------------------------------------------------------------------

def _gen_dietz_models() -> dict[str, str]:
    return {
        "dietz/unsigned-64-consistency.cfr": (
            "// SSBE 4.3: 64-bit unsigned Dietz consistency witness on overflow-prone inputs (native bv64).\n"
            "proof\n"
            "  x -> bv64\n"
            "  y -> bv64\n"
            "  exact -> bv64\n"
            "  dietz -> bv64\n"
            "  [ x = 0xFFFFFFFFFFFFFF00 && y = 0xFFFFFFFFFFFFFF80 ]\n"
            "  [ exact = extract((zext(x, 65) + zext(y, 65)) >>> 1, 63, 0) ]\n"
            "  [ dietz = (x & y) + ((x ^ y) >>> 1) ]\n"
            "  [ exact = dietz ]\n"
        ),
        "dietz/unsigned-64-equiv.cfr": (
            "// SSBE 4.3: 64-bit unsigned Dietz formula (x&y) + ((x^y)>>u 1) != ((x+y)>>u 1) (UNSAT, native bv64).\n"
            "proof\n"
            "  x -> bv64\n"
            "  y -> bv64\n"
            "  [ extract((zext(x, 65) + zext(y, 65)) >>> 1, 63, 0) != (x & y) + ((x ^ y) >>> 1) ]\n"
        ),
        "dietz/unsigned-64-aha-shrs-bug.cfr": (
            "// SSBE 4.3 Aha! discrepancy: arithmetic >>s in Dietz formula fails unsigned 64-bit average (SAT, native bv64).\n"
            "proof\n"
            "  x -> bv64\n"
            "  y -> bv64\n"
            "  exact -> bv64\n"
            "  dietz -> bv64\n"
            "  [ exact = extract((zext(x, 65) + zext(y, 65)) >>> 1, 63, 0) ]\n"
            "  [ dietz = (x & y) + ((x ^ y) >> 1) ]\n"
            "  [ exact != dietz ]\n"
        ),
    }


# ---------------------------------------------------------------------------
# §4.4: ADD/SUB swap (32-bit BV + QF_LIA) & xor_swap_Z3_check weak-check bug
# ---------------------------------------------------------------------------

def _gen_swap_models() -> dict[str, str]:
    return {
        "swap/addsub-lia-consistency.cfr": (
            "//# OPTIONS --minint=-100 --maxint=100\n"
            "// SSBE 4.4.1 (XOR_swap3.smt): integer ADD/SUB swap consistency witness.\n"
            "swap\n"
            "  x1 -> integer\n"
            "  y1 -> integer\n"
            "  x2 -> integer\n"
            "  y3 -> integer\n"
            "  x4 -> integer\n"
            "  [ x1 = 17 && y1 = -29 ]\n"
            "  [ x2 = x1 + y1 ]\n"
            "  [ y3 = x2 - y1 ]\n"
            "  [ x4 = x2 - y3 ]\n"
            "  [ x4 = y1 && y3 = x1 ]\n"
        ),
        "swap/addsub-lia-equiv.cfr": (
            "//# OPTIONS --minint=-100 --maxint=100\n"
            "// SSBE 4.4.1 (XOR_swap3.smt): integer ADD/SUB swap counterexample search (UNSAT).\n"
            "swap\n"
            "  x1 -> integer\n"
            "  y1 -> integer\n"
            "  x2 -> integer\n"
            "  y3 -> integer\n"
            "  x4 -> integer\n"
            "  [ x2 = x1 + y1 ]\n"
            "  [ y3 = x2 - y1 ]\n"
            "  [ x4 = x2 - y3 ]\n"
            "  [ x4 != y1 || y3 != x1 ]\n"
        ),
        "swap/addsub-bv32-consistency.cfr": (
            "// SSBE 4.4.1 (XOR_swap2.smt): 32-bit wrapping ADD/SUB swap consistency (native bv32).\n"
            "proof\n"
            "  x1 -> bv32\n"
            "  y1 -> bv32\n"
            "  x4 -> bv32\n"
            "  y3 -> bv32\n"
            "  [ x1 = 0xDEADBEEF && y1 = 0xCAFEBABE ]\n"
            "  [ let x2 = x1 + y1 in y3 = x2 - y1 && x4 = x2 - y3 ]\n"
            "  [ x4 = y1 && y3 = x1 ]\n"
        ),
        "swap/addsub-bv32-equiv.cfr": (
            "// SSBE 4.4.1 (XOR_swap2.smt): 32-bit wrapping ADD/SUB swap counterexample (UNSAT, native bv32).\n"
            "proof\n"
            "  x1 -> bv32\n"
            "  y1 -> bv32\n"
            "  [ let x2 = x1 + y1 in let y3 = x2 - y1 in let x4 = x2 - y3 in (x4 != y1 || y3 != x1) ]\n"
        ),
        "swap/xor-weak-check-bug.cfr": (
            "// SSBE 4.4 discrepancy: xor_swap_Z3_check.py checks only (init_X^init_Y == X^Y),\n"
            "// which a broken no-op swap (xout=x1, yout=y1) passes whenever x1 != y1 (SAT, native bv32).\n"
            "proof\n"
            "  x1 -> bv32\n"
            "  y1 -> bv32\n"
            "  xout -> bv32\n"
            "  yout -> bv32\n"
            "  [ xout = x1 && yout = y1 ]\n"
            "  [ (x1 ^ y1) = (xout ^ yout) ]\n"
            "  [ xout != y1 || yout != x1 ]\n"
        ),
    }


# ---------------------------------------------------------------------------
# §4.5 & §4.6: Expression simplification (simp.py & simplify.py)
# ---------------------------------------------------------------------------

def _gen_simplify_models() -> dict[str, str]:
    return {
        "simplify/z3-linear-consistency.cfr": (
            "//# OPTIONS --minint=-30 --maxint=30\n"
            "// SSBE 4.5 (simp.py): linear simplification consistency witness.\n"
            "check\n"
            "  x -> integer\n"
            "  y -> integer\n"
            "  e1 -> integer\n"
            "  e2 -> integer\n"
            "  [ x = 4 && y = -1 ]\n"
            "  [ e1 = x + y + 2 * x + 3 ]\n"
            "  [ e2 = 3 + 3 * x + y ]\n"
            "  [ e1 = e2 ]\n"
            "  [ (x < y + x + 2) <=> !(y <= -2) ]\n"
        ),
        "simplify/z3-linear-equiv.cfr": (
            "//# OPTIONS --minint=-30 --maxint=30\n"
            "// SSBE 4.5 (simp.py): linear simplifications counterexample search (UNSAT).\n"
            "check\n"
            "  x -> integer\n"
            "  y -> integer\n"
            "  [ (x + y + 2 * x + 3 != 3 + 3 * x + y) || !((x < y + x + 2) <=> !(y <= -2)) ]\n"
        ),
        "simplify/z3-quad-consistency.cfr": (
            "//# OPTIONS --minint=-10 --maxint=10\n"
            "// SSBE 4.5 (simp.py): quadratic simplification consistency witness.\n"
            "check\n"
            "  x -> integer\n"
            "  y -> integer\n"
            "  [ x = 2 && y = 1 ]\n"
            "  [ x + 1 >= 3 && x * x + x * x + y * y + 2 >= 5 ]\n"
            "  [ x >= 2 && 2 * x * x + y * y >= 3 ]\n"
        ),
        "simplify/z3-quad-equiv.cfr": (
            "//# OPTIONS --minint=-10 --maxint=10\n"
            "// SSBE 4.5 (simp.py): quadratic simplification counterexample search (UNSAT).\n"
            "check\n"
            "  x -> integer\n"
            "  y -> integer\n"
            "  [ !((x + 1 >= 3 && x * x + x * x + y * y + 2 >= 5) <=> (x >= 2 && 2 * x * x + y * y >= 3)) ]\n"
        ),
        "simplify/hexrays-int-consistency.cfr": (
            "//# OPTIONS --minint=-10 --maxint=20\n"
            "// SSBE 4.6 (simplify.py): Hex-Rays expression consistency witness (x=5, y=0).\n"
            "check\n"
            "  x -> integer\n"
            "  y -> integer\n"
            "  [ x = 5 && y = 0 ]\n"
            "  [ (x != 7 || y != 0) && (x < 6 || x > 7) ]\n"
            "  [ x != 6 && x != 7 ]\n"
        ),
        "simplify/hexrays-int-equiv.cfr": (
            "//# OPTIONS --minint=-10 --maxint=20\n"
            "// SSBE 4.6 (simplify.py): Hex-Rays integer equivalence counterexample search (UNSAT).\n"
            "check\n"
            "  x -> integer\n"
            "  y -> integer\n"
            "  [ !(((x != 7 || y != 0) && (x < 6 || x > 7)) <=> (x != 6 && x != 7)) ]\n"
        ),
        "simplify/hexrays-real-counterexample.cfr": (
            "// SSBE 4.6 domain subtlety: over real numbers, x in (6, 7) breaks the rewrite (SAT on Z3).\n"
            "check\n"
            "  x -> real\n"
            "  y -> real\n"
            "  [ !(((x != 7.0 || y != 0.0) && (x < 6.0 || x > 7.0)) <=> (x != 6.0 && x != 7.0)) ]\n"
        ),
    }


# ---------------------------------------------------------------------------
# §4.7: 64-bit bit reverse (bitrev_Z3.py & bitrev_MK85.py)
# ---------------------------------------------------------------------------

def _cado_bitrev64_expr(var: str, out_var: str) -> str:
    return (
        f"let a1 = ({var} >>> 32) ^ ({var} << 32) in "
        "let a2 = ((a1 >>> 16) & 0x0000FFFF0000FFFF) ^ ((a1 << 16) & 0xFFFF0000FFFF0000) in "
        "let a3 = ((a2 >>> 8) & 0x00FF00FF00FF00FF) ^ ((a2 << 8) & 0xFF00FF00FF00FF00) in "
        "let a4 = ((a3 >>> 4) & 0x0F0F0F0F0F0F0F0F) ^ ((a3 << 4) & 0xF0F0F0F0F0F0F0F0) in "
        "let a5 = ((a4 >>> 2) & 0x3333333333333333) ^ ((a4 << 2) & 0xCCCCCCCCCCCCCCCC) in "
        f"{out_var} = ((a5 >>> 1) & 0x5555555555555555) ^ ((a5 << 1) & 0xAAAAAAAAAAAAAAAA)"
    )


def _unopt_bitrev64_lines() -> list[str]:
    return [
        "  b[8] -> bv8",
        "  for i in 0..7",
        "    [ let t0 = extract(x, 8 * i + 7, 8 * i) in"
        " let t1 = (t0 >>> 4) | (t0 << 4) in"
        " let t2 = ((t1 & 0xCC) >>> 2) | ((t1 & 0x33) << 2) in"
        " b[i] = ((t2 & 0xAA) >>> 1) | ((t2 & 0x55) << 1) ]",
        "  unopt -> bv64",
        "  [ unopt = bvconcat(b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[7]) ]",
    ]


def _gen_bitrev_models() -> dict[str, str]:
    return {
        "bitrev/bitrev64-consistency.cfr": (
            "// SSBE 4.7: 64-bit CADO-NFS bitrev64 consistency witness (native bv64).\n"
            "proof\n"
            "  x -> bv64\n"
            "  rev -> bv64\n"
            "  [ x = 0x0123456789ABCDEF ]\n"
            f"  [ {_cado_bitrev64_expr('x', 'rev')} ]\n"
        ),
        "bitrev/bitrev64-spec-equiv.cfr": (
            "// SSBE 4.7: bitrev64(x) != direct bit reversal rev(x) (UNSAT, native bv64).\n"
            "proof\n"
            "  x -> bv64\n"
            "  cado -> bv64\n"
            "  spec -> bv64\n"
            f"  [ {_cado_bitrev64_expr('x', 'cado')} ]\n"
            "  for i in 0..63\n"
            "    [ extract(spec, i, i) = extract(x, 63 - i, 63 - i) ]\n"
            "  [ cado != spec ]\n"
        ),
        "bitrev/bitrev64-russian-doll-equiv.cfr": "\n".join([
            "// SSBE 4.7: bitrev64(x) != bitrev64_unoptimized(x) (UNSAT, native bv64).",
            "proof",
            "  x -> bv64",
            "  cado -> bv64",
            f"  [ {_cado_bitrev64_expr('x', 'cado')} ]",
            *_unopt_bitrev64_lines(),
            "  [ cado != unopt ]",
        ]) + "\n",
        "bitrev/bitrev64-involutory.cfr": "\n".join([
            "// SSBE 4.7 (bitrev_Z3.py): bitrev64(bitrev64_unoptimized(x)) != x (UNSAT, native bv64).",
            "proof",
            "  x -> bv64",
            *_unopt_bitrev64_lines(),
            "  roundtrip -> bv64",
            f"  [ {_cado_bitrev64_expr('unopt', 'roundtrip')} ]",
            "  [ roundtrip != x ]",
        ]) + "\n",
    }


# ---------------------------------------------------------------------------
# §4.9: Kroening & Strichman Problem 2.3 ITE equivalence
# ---------------------------------------------------------------------------

def _gen_ite_models() -> dict[str, str]:
    common = (
        "opt ite\n"
        "  a\n"
        "  b\n"
        "  f\n"
        "  g\n"
        "  h\n"
        "  out1\n"
        "  out2\n"
        "  // !(a || b) ? h : !(a == b) ? f : g\n"
        "  [ out1 <=> ((!(a || b) && h) || ((a || b) && ((!(a <=> b) && f) || ((a <=> b) && g)))) ]\n"
        "  // !(!a || !b) ? g : (!a && !b) ? h : f\n"
        "  [ out2 <=> ((!(!a || !b) && g) || ((!a || !b) && (((!a && !b) && h) || (!(!a && !b) && f)))) ]\n"
    )
    mux_equiv = (
        "//# OPTIONS --import=../../lib/bits.cfr\n"
        "// SSBE 4.9 (ITE_equiv.smt) modular companion: nested Mux2 equivalence (UNSAT).\n"
        "opt inputs\n"
        "  a\n"
        "  b\n"
        "  f\n"
        "  g\n"
        "  h\n"
        "m1Inner : Mux2\n"
        "  [ sel <=> !(inputs.a <=> inputs.b) ]\n"
        "  [ d1 <=> inputs.f ]\n"
        "  [ d0 <=> inputs.g ]\n"
        "m1Outer : Mux2\n"
        "  [ sel <=> !(inputs.a || inputs.b) ]\n"
        "  [ d1 <=> inputs.h ]\n"
        "  [ d0 <=> m1Inner.out ]\n"
        "m2Inner : Mux2\n"
        "  [ sel <=> (!inputs.a && !inputs.b) ]\n"
        "  [ d1 <=> inputs.h ]\n"
        "  [ d0 <=> inputs.f ]\n"
        "m2Outer : Mux2\n"
        "  [ sel <=> !(!inputs.a || !inputs.b) ]\n"
        "  [ d1 <=> inputs.g ]\n"
        "  [ d0 <=> m2Inner.out ]\n"
        "[ m1Outer.out xor m2Outer.out ]\n"
    )
    return {
        "ite/ite-consistency.cfr": "// SSBE 4.9 (ITE_equiv.smt): enumerate all 32 truth-table assignments.\n"
        + common
        + "  [ out1 <=> out2 ]\n",
        "ite/ite-equiv.cfr": "// SSBE 4.9 (ITE_equiv.smt): counterexample search out1 != out2 (UNSAT).\n"
        + common
        + "  [ out1 xor out2 ]\n",
        "ite/ite-mux-equiv.cfr": mux_equiv,
    }


# ---------------------------------------------------------------------------
# §4.10: Branchless abs() (32-bit)
# ---------------------------------------------------------------------------

def _gen_abs_models() -> dict[str, str]:
    out: dict[str, str] = {}
    for variant, fixed_hex in (
        ("consistency-neg42", "0xFFFFFFD6"),
        ("consistency-intmin", "0x80000000"),
        ("equiv", None),
    ):
        lines = [
            f"// SSBE 4.10 (abs.smt): 32-bit branchless abs ({variant}, native bv32).",
            "proof",
            "  x -> bv32",
            "  r1 -> bv32",
            "  r2 -> bv32",
            "  [ r1 = (if bvslt(x, 0) then -x else x) ]",
            "  [ let y = x >> 31 in r2 = (x ^ y) - y ]",
        ]
        if fixed_hex is not None:
            lines.append(f"  [ x = {fixed_hex} && r1 = r2 ]")
        else:
            lines.append("  [ r1 != r2 ]")
        out[f"abs/abs32-{variant}.cfr"] = "\n".join(lines) + "\n"
    return out


# ---------------------------------------------------------------------------
# §4.11: Branchless min/max (32-bit unsigned & signed)
# ---------------------------------------------------------------------------

def _gen_minmax_models() -> dict[str, str]:
    out: dict[str, str] = {}
    for signed in (False, True):
        tag = "signed" if signed else "unsigned"
        cmp = "bvslt(x, y)" if signed else "x < y"
        for variant in ("consistency", "equiv"):
            lines = [
                f"// SSBE 4.11 ({tag}): 32-bit branchless min/max ({variant}, native bv32).",
                "proof",
                "  x -> bv32",
                "  y -> bv32",
                "  min1 -> bv32",
                "  max1 -> bv32",
                "  min2 -> bv32",
                "  max2 -> bv32",
                f"  [ min1 = (if {cmp} then x else y) && max1 = (if {cmp} then y else x) ]",
                f"  [ let mask = -(if {cmp} then bv32(1) else bv32(0)) in min2 = y ^ ((x ^ y) & mask) && max2 = x ^ ((x ^ y) & mask) ]",
            ]
            if variant == "consistency":
                lines.append("  [ x = 0xFFFFFFFF && y = 0x00000001 && min1 = min2 && max1 = max2 ]")
            else:
                lines.append("  [ min1 != min2 || max1 != max2 ]")
            out[f"minmax/minmax32-{tag}-{variant}.cfr"] = "\n".join(lines) + "\n"
    return out


# ---------------------------------------------------------------------------
# §4.12: Determine if 32-bit word has a zero byte (nozerobytes.smt)
# ---------------------------------------------------------------------------

def _gen_haszero_models() -> dict[str, str]:
    def render(header: str, *, drop_notv: bool = False, extra: list[str]) -> str:
        expr = "(v - 0x01010101) & 0x80808080" if drop_notv else "((v - 0x01010101) & ~v) & 0x80808080"
        lines = [
            f"// {header}",
            "proof",
            "  v -> bv32",
            "  hasZero ?",
            "  outNonZero ?",
            "  [ hasZero <=> (extract(v, 7, 0) = 0 || extract(v, 15, 8) = 0 || extract(v, 23, 16) = 0 || extract(v, 31, 24) = 0) ]",
            f"  [ outNonZero <=> (({expr}) != 0) ]",
            *extra,
        ]
        return "\n".join(lines) + "\n"

    return {
        "haszero/haszero32-consistency-zero.cfr": render(
            "SSBE 4.12: haszero consistency witness (zero, v=0x12003456, native bv32).",
            extra=["  [ v = 0x12003456 && hasZero && outNonZero ]"],
        ),
        "haszero/haszero32-consistency-nonzero.cfr": render(
            "SSBE 4.12: haszero consistency witness (nonzero, v=0x12345678, native bv32).",
            extra=["  [ v = 0x12345678 && !hasZero && !outNonZero ]"],
        ),
        "haszero/haszero32-source-dir.cfr": render(
            "SSBE 4.12 (nozerobytes.smt): HasZeroByte && (out == 0) counterexample (UNSAT, native bv32).",
            extra=["  [ hasZero && !outNonZero ]"],
        ),
        "haszero/haszero32-converse-dir.cfr": render(
            "SSBE 4.12 converse (omitted by nozerobytes.smt): !HasZeroByte && (out != 0) (UNSAT, native bv32).",
            extra=["  [ !hasZero && outNonZero ]"],
        ),
        "haszero/haszero32-drop-notv-source.cfr": render(
            "SSBE 4.12 mutation (dropping ~v): still passes nozerobytes.smt's one-way check (UNSAT, native bv32).",
            drop_notv=True,
            extra=["  [ hasZero && !outNonZero ]"],
        ),
        "haszero/haszero32-drop-notv-converse.cfr": render(
            "SSBE 4.12 mutation (dropping ~v): caught by converse check with false positive (SAT, native bv32).",
            drop_notv=True,
            extra=["  [ !hasZero && outNonZero ]"],
        ),
    }


# ---------------------------------------------------------------------------
# §4.13: Arithmetical shift right bit-twiddling hack (bvashr.smt & bvashr_part.c)
# ---------------------------------------------------------------------------

def _gen_bvashr_models() -> dict[str, str]:
    return {
        "bvashr/bvashr32-consistency.cfr": (
            "// SSBE 4.13 (bvashr.smt): consistency at x=0x80000010, n=4 -> 0xF8000001 (native bv32).\n"
            "proof\n"
            "  x -> bv32\n"
            "  n -> bv32\n"
            "  r1 -> bv32\n"
            "  r2 -> bv32\n"
            "  [ x = 0x80000010 && n = 4 ]\n"
            "  [ r1 = (x >> n) ]\n"
            "  [ r2 = ((x + 0x80000000) >>> n) - (bv32(0x80000000) >>> n) ]\n"
            "  [ r1 = r2 ]\n"
        ),
        "bvashr/bvashr32-equiv.cfr": (
            "// SSBE 4.13 (bvashr.smt): bvashr != unsigned-shift hack for n in 0..31 (UNSAT, native bv32).\n"
            "proof\n"
            "  x -> bv32\n"
            "  n -> bv32\n"
            "  [ n <= 31 ]\n"
            "  [ (x >> n) != (((x + 0x80000000) >>> n) - (bv32(0x80000000) >>> n)) ]\n"
        ),
        "bvashr/bvashr32-shift32-bug.cfr": (
            "// SSBE 4.13 guard necessity: relaxing bvule n 31 to 6-bit n in 0..63 breaks the hack\n"
            "// whenever n >= 32 and x < 0 (SAT counterexample, native bv32/bv6).\n"
            "proof\n"
            "  x -> bv32\n"
            "  n -> bv6\n"
            "  r1 -> bv32\n"
            "  r2 -> bv32\n"
            "  [ let n32 = zext(n, 32) in r1 = (x >> n32) && r2 = (((x + 0x80000000) >>> n32) - (bv32(0x80000000) >>> n32)) ]\n"
            "  [ r1 != r2 ]\n"
        ),
    }


def models() -> dict[str, str]:
    all_models: dict[str, str] = {}
    for gen in (
        _gen_xor_models,
        _gen_dietz_models,
        _gen_swap_models,
        _gen_simplify_models,
        _gen_bitrev_models,
        _gen_ite_models,
        _gen_abs_models,
        _gen_minmax_models,
        _gen_haszero_models,
        _gen_bvashr_models,
    ):
        all_models.update(gen())
    return all_models


def main() -> None:
    generated = models()
    for rel, content in generated.items():
        target = ROOT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    print(f"Generated {len(generated)} Chapter 4 Proofs Clafer files.")


if __name__ == "__main__":
    main()
