"""Independent oracles, strict decoders, and workload checker for Chapter 4 (Proofs)."""
from __future__ import annotations

from fractions import Fraction
from pathlib import Path
from harness.common import named, require


# ---------------------------------------------------------------------------
# Independent reference semantics
# ---------------------------------------------------------------------------

def mask64(v: int) -> int:
    return v & 0xFFFFFFFFFFFFFFFF


def mask32(v: int) -> int:
    return v & 0xFFFFFFFF


def bitrev64_ref(x: int) -> int:
    x = mask64(x)
    out = 0
    for i in range(64):
        if (x >> i) & 1:
            out |= 1 << (63 - i)
    return out


def ite_ref(a: bool, b: bool, f: bool, g: bool, h: bool) -> bool:
    if not (a or b):
        return h
    if a != b:
        return f
    return g


def abs32_ref(x: int) -> int:
    x = mask32(x)
    return mask32(-x) if (x & 0x80000000) else x


def haszero32_ref(v: int) -> bool:
    v = mask32(v)
    return any(((v >> (8 * i)) & 0xFF) == 0 for i in range(4))


def bvashr32_ref(x: int, n: int) -> int:
    x = mask32(x)
    s = x - 0x100000000 if (x & 0x80000000) else x
    if n >= 32:
        return 0xFFFFFFFF if s < 0 else 0
    return mask32(s >> n)


# ---------------------------------------------------------------------------
# Strict Decoders
# ---------------------------------------------------------------------------

def _root_elems(inst: dict, name: str = "proof") -> dict:
    roots = named(inst.get("elements", []))
    require(name in roots, f"Missing root clafer {name}")
    return named(roots[name].get("elements", []))


def _plain_bit(elems: dict, name: str) -> bool:
    if name not in elems:
        return False
    node = elems[name]
    require("value" not in node and not node.get("elements"), f"Bit {name} must be plain presence")
    return True


def _word(elems: dict, prefix: str, width: int) -> int:
    return sum((1 << i) for i in range(width) if _plain_bit(elems, f"{prefix}_{i}"))


def _int_val(elems: dict, name: str) -> int:
    require(name in elems, f"Missing integer {name}")
    node = elems[name]
    require(type(node.get("value")) is int and not node.get("elements"), f"Invalid integer {name}")
    return node["value"]


def _real_val(elems: dict, name: str) -> Fraction:
    require(name in elems, f"Missing real {name}")
    node = elems[name]
    val = node.get("value")
    if isinstance(val, int):
        return Fraction(val)
    if isinstance(val, dict) and val.get("type") == "real":
        exact = str(val.get("exact", "")).strip()
        if exact.startswith("(- ") and exact.endswith(")"):
            return -Fraction(exact[3:-1].strip())
        if exact.startswith("(/ ") and exact.endswith(")"):
            parts = exact[3:-1].split()
            require(len(parts) == 2, f"Unexpected real exact form: {exact}")
            return Fraction(int(parts[0]), int(parts[1]))
        return Fraction(exact)
    if isinstance(val, str):
        return Fraction(val)
    require(False, f"Invalid real {name}: {val!r}")
    return Fraction(0)


def decode_ite(inst: dict) -> tuple[bool, bool, bool, bool, bool, bool]:
    elems = _root_elems(inst, "ite")
    a = _plain_bit(elems, "a")
    b = _plain_bit(elems, "b")
    f = _plain_bit(elems, "f")
    g = _plain_bit(elems, "g")
    h = _plain_bit(elems, "h")
    out1 = _plain_bit(elems, "out1")
    out2 = _plain_bit(elems, "out2")
    expected = ite_ref(a, b, f, g, h)
    require(out1 == out2 == expected, f"ITE mismatch on {(a, b, f, g, h)}: {out1}/{out2} vs {expected}")
    return a, b, f, g, h, out1


# ---------------------------------------------------------------------------
# Workload Dispatcher
# ---------------------------------------------------------------------------

def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["proof_case"]
    pdir = root / "proofs"

    if case == "proof-xor-bizarre-64":
        c = run(pdir / "xor/bizarre-64-consistency.cfr", "consistency", 1, False)
        require(len(c) == 1, "Expected 64-bit bizarre XOR consistency witness")
        e = _root_elems(c[0])
        x, y = _word(e, "x", 64), _word(e, "y", 64)
        lhs, rhs = _word(e, "lhs", 64), _word(e, "rhs", 64)
        require(x == 0x5555555555555555 and y == 0x3333333333333333 and lhs == rhs == (x ^ y),
                f"64-bit XOR witness mismatch: {hex(lhs)} vs {hex(rhs)}")
        require(run(pdir / "xor/bizarre-64-equiv.cfr", "equiv", 1, True) == [],
                "64-bit (x+y)-((x&y)<<1) != x^y found counterexample!")
        require(run(pdir / "xor/bizarre-64-neg-miter.cfr", "neg-miter", 1, True) == [],
                "64-bit XOR_SAT chk2 miter found counterexample!")
        b32 = run(pdir / "xor/bizarre-64-mask32-bug.cfr", "mask32-bug", 1, False)
        require(len(b32) == 1, "Expected 64-bit 0xFFFFFFFE bug counterexample")
        eb = _root_elems(b32[0])
        bx, by = _word(eb, "x", 64), _word(eb, "y", 64)
        blhs, brhs = _word(eb, "lhs", 64), _word(eb, "rhs", 64)
        require(blhs == mask64(((bx & by) * 0xFFFFFFFE) + bx + by) and brhs == (bx ^ by) and blhs != brhs,
                f"Invalid mask32 counterexample: x={hex(bx)} y={hex(by)}")
        bp = run(pdir / "xor/bizarre-64-prose-sign-bug.cfr", "prose-sign-bug", 1, False)
        require(len(bp) == 1, "Expected §4.2 prose sign-typo counterexample")
        ep = _root_elems(bp[0])
        px, py = _word(ep, "x", 64), _word(ep, "y", 64)
        plhs, prhs = _word(ep, "lhs", 64), _word(ep, "rhs", 64)
        require(plhs == mask64(((px & py) << 1) - (px + py)) and prhs == (px ^ py) and plhs != prhs,
                f"Invalid prose sign-typo counterexample: x={hex(px)} y={hex(py)}")

    elif case == "proof-xor-bizarre-mul8":
        c = run(pdir / "xor/mul8-consistency.cfr", "consistency", 1, False)
        require(len(c) == 1, "Expected 8-bit multiplier XOR consistency witness")
        e = _root_elems(c[0])
        x, y = _word(e, "x", 8), _word(e, "y", 8)
        lhs, rhs = _word(e, "lhs", 8), _word(e, "rhs", 8)
        require(x == 0x5A and y == 0x3C and lhs == rhs == (x ^ y) == 0x66,
                f"8-bit XOR mul witness mismatch: {hex(lhs)} vs {hex(rhs)}")
        require(run(pdir / "xor/mul8-equiv.cfr", "equiv", 1, True) == [],
                "8-bit XOR_SAT chk1 multiplier miter found counterexample!")

    elif case == "proof-xor-quantified":
        v = run(pdir / "xor/quantified-4bit-valid.cfr", "valid", 1, False)
        require(len(v) == 1 and _int_val(_root_elems(v[0], "proved"), "k") == 2,
                "4-bit universally quantified XOR proof should be SAT")
        require(run(pdir / "xor/quantified-4bit-broken.cfr", "broken", 1, True) == [],
                "Corrupted k=1 universally quantified XOR claim must be UNSAT")

    elif case == "proof-dietz-unsigned-64":
        c = run(pdir / "dietz/unsigned-64-consistency.cfr", "consistency", 1, False)
        require(len(c) == 1, "Expected 64-bit unsigned Dietz consistency witness")
        e = _root_elems(c[0])
        x, y = _word(e, "x", 64), _word(e, "y", 64)
        exact, dietz = _word(e, "exact", 64), _word(e, "dietz", 64)
        require(exact == dietz == ((x + y) >> 1) == 0xFFFFFFFFFFFFFF40,
                f"64-bit unsigned Dietz witness mismatch: {hex(exact)} vs {hex(dietz)}")
        require(run(pdir / "dietz/unsigned-64-equiv.cfr", "equiv", 1, True) == [],
                "64-bit unsigned Dietz equivalence found counterexample!")
        bug = run(pdir / "dietz/unsigned-64-aha-shrs-bug.cfr", "aha-shrs-bug", 1, False)
        require(len(bug) == 1, "Expected Aha! >>s unsigned Dietz counterexample")
        eb = _root_elems(bug[0])
        bx, by = _word(eb, "x", 64), _word(eb, "y", 64)
        bex, bdi = _word(eb, "exact", 64), _word(eb, "dietz", 64)
        xor_xy = bx ^ by
        ashr1 = (xor_xy >> 1) | (0x8000000000000000 if (xor_xy & 0x8000000000000000) else 0)
        require(bex == ((bx + by) >> 1) and bdi == mask64((bx & by) + ashr1) and bex != bdi,
                f"Invalid Aha! >>s counterexample: x={hex(bx)} y={hex(by)}")

    elif case == "proof-swap-addsub":
        c1 = run(pdir / "swap/addsub-lia-consistency.cfr", "lia-consistency", 1, False)
        require(len(c1) == 1, "Expected LIA ADD/SUB swap consistency witness")
        e1 = _root_elems(c1[0], "swap")
        require((_int_val(e1, "x4"), _int_val(e1, "y3")) == (-29, 17), "LIA swap witness mismatch")
        require(run(pdir / "swap/addsub-lia-equiv.cfr", "lia-equiv", 1, True) == [],
                "LIA ADD/SUB swap found counterexample!")
        c2 = run(pdir / "swap/addsub-bv32-consistency.cfr", "bv32-consistency", 1, False)
        require(len(c2) == 1, "Expected 32-bit ADD/SUB swap consistency witness")
        e2 = _root_elems(c2[0])
        require((_word(e2, "x4", 32), _word(e2, "y3", 32)) == (0xCAFEBABE, 0xDEADBEEF),
                "32-bit ADD/SUB swap witness mismatch")
        require(run(pdir / "swap/addsub-bv32-equiv.cfr", "bv32-equiv", 1, True) == [],
                "32-bit wrapping ADD/SUB swap found counterexample!")
        wb = run(pdir / "swap/xor-weak-check-bug.cfr", "weak-check-bug", 1, False)
        require(len(wb) == 1, "Expected xor_swap_Z3_check weak-invariant counterexample")
        ew = _root_elems(wb[0])
        x1, y1 = _word(ew, "x1", 32), _word(ew, "y1", 32)
        xo, yo = _word(ew, "xout", 32), _word(ew, "yout", 32)
        require(xo == x1 and yo == y1 and (xo ^ yo) == (x1 ^ y1) and (xo, yo) != (y1, x1),
                "Weak-check counterexample must be a non-swapping no-op with x1 != y1")

    elif case == "proof-simplify-z3":
        c1 = run(pdir / "simplify/z3-linear-consistency.cfr", "lin-cons", 1, False)
        require(len(c1) == 1 and _int_val(_root_elems(c1[0], "check"), "e1") == 14,
                "simp.py linear witness mismatch")
        require(run(pdir / "simplify/z3-linear-equiv.cfr", "lin-equiv", 1, True) == [],
                "simp.py linear equivalence failed!")
        c2 = run(pdir / "simplify/z3-quad-consistency.cfr", "quad-cons", 1, False)
        require(len(c2) == 1, "simp.py quadratic witness missing")
        require(run(pdir / "simplify/z3-quad-equiv.cfr", "quad-equiv", 1, True) == [],
                "simp.py quadratic equivalence failed!")

    elif case == "proof-simplify-hexrays":
        c1 = run(pdir / "simplify/hexrays-int-consistency.cfr", "int-cons", 1, False)
        require(len(c1) == 1, "Hex-Rays integer consistency witness missing")
        require(run(pdir / "simplify/hexrays-int-equiv.cfr", "int-equiv", 1, True) == [],
                "Hex-Rays integer equivalence failed!")

    elif case == "proof-simplify-hexrays-real":
        cex = run(pdir / "simplify/hexrays-real-counterexample.cfr", "real-cex", 1, False)
        require(len(cex) == 1, "Expected real-domain Hex-Rays counterexample")
        e = _root_elems(cex[0], "check")
        rx = _real_val(e, "x")
        ry = _real_val(e, "y")
        lhs = ((rx != 7) or (ry != 0)) and ((rx < 6) or (rx > 7))
        rhs = (rx != 6) and (rx != 7)
        require(6 < rx < 7 and lhs != rhs, f"Invalid real Hex-Rays counterexample: x={rx}, y={ry}")

    elif case == "proof-bitrev-64":
        c = run(pdir / "bitrev/bitrev64-consistency.cfr", "consistency", 1, False)
        require(len(c) == 1, "Expected 64-bit bitrev consistency witness")
        e = _root_elems(c[0])
        x, rev = _word(e, "x", 64), _word(e, "rev", 64)
        require(x == 0x0123456789ABCDEF and rev == bitrev64_ref(x) == 0xF7B3D591E6A2C480,
                f"bitrev64 witness mismatch: {hex(rev)}")
        require(run(pdir / "bitrev/bitrev64-spec-equiv.cfr", "spec-equiv", 1, True) == [],
                "bitrev64 != rev64 found counterexample!")
        require(run(pdir / "bitrev/bitrev64-russian-doll-equiv.cfr", "russian-doll", 1, True) == [],
                "bitrev64 != bitrev64_unoptimized found counterexample!")
        require(run(pdir / "bitrev/bitrev64-involutory.cfr", "involutory", 1, True) == [],
                "bitrev64(bitrev64_unoptimized(x)) != x found counterexample!")

    elif case == "proof-ite-equiv":
        sols = run(pdir / "ite/ite-consistency.cfr", "consistency", 40, True)
        got = {decode_ite(s) for s in sols}
        require(len(sols) == 32 and len(got) == 32, f"ITE consistency expected 32 rows, got {len(sols)}")
        require(run(pdir / "ite/ite-equiv.cfr", "equiv", 1, True) == [],
                "ITE equivalence found counterexample!")
        require(run(pdir / "ite/ite-mux-equiv.cfr", "mux-equiv", 1, True) == [],
                "ITE Mux2 equivalence found counterexample!")

    elif case == "proof-branchless-abs-32":
        c1 = run(pdir / "abs/abs32-consistency-neg42.cfr", "cons-neg42", 1, False)
        require(len(c1) == 1, "Expected abs(-42) witness")
        e1 = _root_elems(c1[0])
        require(_word(e1, "r1", 32) == _word(e1, "r2", 32) == 42, "abs(-42) != 42")
        c2 = run(pdir / "abs/abs32-consistency-intmin.cfr", "cons-intmin", 1, False)
        require(len(c2) == 1, "Expected abs(INT_MIN) witness")
        e2 = _root_elems(c2[0])
        require(_word(e2, "r1", 32) == _word(e2, "r2", 32) == 0x80000000, "abs(INT_MIN) != 0x80000000")
        require(run(pdir / "abs/abs32-equiv.cfr", "equiv", 1, True) == [],
                "32-bit branchless abs() found counterexample!")

    elif case == "proof-branchless-minmax-32":
        cu = run(pdir / "minmax/minmax32-unsigned-consistency.cfr", "u-cons", 1, False)
        require(len(cu) == 1, "Expected unsigned min/max witness")
        eu = _root_elems(cu[0])
        require((_word(eu, "min1", 32), _word(eu, "max1", 32)) == (1, 0xFFFFFFFF),
                "Unsigned min/max witness mismatch")
        require(run(pdir / "minmax/minmax32-unsigned-equiv.cfr", "u-equiv", 1, True) == [],
                "32-bit unsigned branchless min/max found counterexample!")
        cs = run(pdir / "minmax/minmax32-signed-consistency.cfr", "s-cons", 1, False)
        require(len(cs) == 1, "Expected signed min/max witness")
        es = _root_elems(cs[0])
        require((_word(es, "min1", 32), _word(es, "max1", 32)) == (0xFFFFFFFF, 1),
                "Signed min/max witness mismatch")
        require(run(pdir / "minmax/minmax32-signed-equiv.cfr", "s-equiv", 1, True) == [],
                "32-bit signed branchless min/max found counterexample!")

    elif case == "proof-haszero-32":
        cz = run(pdir / "haszero/haszero32-consistency-zero.cfr", "cons-zero", 1, False)
        require(len(cz) == 1, "Expected haszero positive witness")
        cnz = run(pdir / "haszero/haszero32-consistency-nonzero.cfr", "cons-nonzero", 1, False)
        require(len(cnz) == 1, "Expected haszero negative witness")
        require(run(pdir / "haszero/haszero32-source-dir.cfr", "source-dir", 1, True) == [],
                "haszero forward direction failed!")
        require(run(pdir / "haszero/haszero32-converse-dir.cfr", "converse-dir", 1, True) == [],
                "haszero converse direction failed!")
        require(run(pdir / "haszero/haszero32-drop-notv-source.cfr", "drop-notv-src", 1, True) == [],
                "Dropping ~v should still pass source one-way check")
        fp = run(pdir / "haszero/haszero32-drop-notv-converse.cfr", "drop-notv-conv", 1, False)
        require(len(fp) == 1, "Expected false-positive witness when ~v is dropped")
        v_fp = _word(_root_elems(fp[0]), "v", 32)
        broken_out = mask32(v_fp - 0x01010101) & 0x80808080
        require((not haszero32_ref(v_fp)) and broken_out != 0,
                f"Invalid dropped-~v false positive: v={hex(v_fp)}")

    elif case == "proof-bvashr-32":
        c = run(pdir / "bvashr/bvashr32-consistency.cfr", "consistency", 1, False)
        require(len(c) == 1, "Expected bvashr consistency witness")
        e = _root_elems(c[0])
        require(_word(e, "r1", 32) == _word(e, "r2", 32) == bvashr32_ref(0x80000010, 4) == 0xF8000001,
                "bvashr(0x80000010, 4) mismatch")
        require(run(pdir / "bvashr/bvashr32-equiv.cfr", "equiv", 1, True) == [],
                "32-bit bvashr hack found counterexample for n in 0..31!")
        b32 = run(pdir / "bvashr/bvashr32-shift32-bug.cfr", "shift32-bug", 1, False)
        require(len(b32) == 1, "Expected n >= 32 guard-necessity counterexample")
        eb = _root_elems(b32[0])
        bx, bn = _word(eb, "x", 32), _word(eb, "n", 6)
        r1, r2 = _word(eb, "r1", 32), _word(eb, "r2", 32)
        require(bn >= 32 and (bx & 0x80000000) != 0 and r1 == 0xFFFFFFFF and r2 == 0,
                f"Invalid n>=32 counterexample: x={hex(bx)} n={bn} r1={hex(r1)} r2={hex(r2)}")

    else:
        raise AssertionError(f"Unknown proofs case: {case}")
