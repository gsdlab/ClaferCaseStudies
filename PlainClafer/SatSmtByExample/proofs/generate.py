"""Generate Clafer models for SSBE Chapter 4 (Proofs, §§4.1-4.7, 4.9-4.13)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class BitCircuit:
    """Compact Boolean circuit builder using Clafer optional features.

    A signal is either a constant ('0' or '1') or a tuple (name, inverted).
    Tracking negation polarity avoids creating redundant inverter clafers.
    """

    def __init__(self, prefix: str = "t"):
        self.prefix = prefix
        self.decls: list[str] = []
        self.constraints: list[str] = []
        self._counter = 0

    def new_bit(self, name: str | None = None):
        if name is None:
            self._counter += 1
            name = f"{self.prefix}{self._counter}"
        self.decls.append(name)
        return (name, False)

    def new_word(self, width: int, prefix: str):
        return [self.new_bit(f"{prefix}_{i}") for i in range(width)]

    @staticmethod
    def const_word(value: int, width: int):
        return ["1" if (value >> i) & 1 else "0" for i in range(width)]

    @staticmethod
    def neg(sig):
        if sig == "0":
            return "1"
        if sig == "1":
            return "0"
        return (sig[0], not sig[1])

    @staticmethod
    def expr(sig) -> str:
        if sig == "0":
            return "0 = 1"
        if sig == "1":
            return "0 = 0"
        return f"!{sig[0]}" if sig[1] else sig[0]

    def b_and(self, a, b):
        if a == "0" or b == "0":
            return "0"
        if a == "1":
            return b
        if b == "1":
            return a
        if a == b:
            return a
        if a == self.neg(b):
            return "0"
        out = self.new_bit()
        self.constraints.append(f"{out[0]} <=> ({self.expr(a)} && {self.expr(b)})")
        return out

    def b_or(self, a, b):
        if a == "1" or b == "1":
            return "1"
        if a == "0":
            return b
        if b == "0":
            return a
        if a == b:
            return a
        if a == self.neg(b):
            return "1"
        out = self.new_bit()
        self.constraints.append(f"{out[0]} <=> ({self.expr(a)} || {self.expr(b)})")
        return out

    def b_xor(self, a, b):
        if a == "0":
            return b
        if b == "0":
            return a
        if a == "1":
            return self.neg(b)
        if b == "1":
            return self.neg(a)
        if a == b:
            return "0"
        if a == self.neg(b):
            return "1"
        out = self.new_bit()
        self.constraints.append(f"{out[0]} <=> ({self.expr(a)} xor {self.expr(b)})")
        return out

    def b_ite(self, sel, t_val, f_val):
        if sel == "1":
            return t_val
        if sel == "0":
            return f_val
        if t_val == f_val:
            return t_val
        if t_val == "1" and f_val == "0":
            return sel
        if t_val == "0" and f_val == "1":
            return self.neg(sel)
        if t_val == "1":
            return self.b_or(sel, f_val)
        if t_val == "0":
            return self.b_and(self.neg(sel), f_val)
        if f_val == "1":
            return self.b_or(self.neg(sel), t_val)
        if f_val == "0":
            return self.b_and(sel, t_val)
        out = self.new_bit()
        se, te, fe = self.expr(sel), self.expr(t_val), self.expr(f_val)
        self.constraints.append(f"{out[0]} <=> (({se} && {te}) || (!({se}) && {fe}))")
        return out

    def bv_and(self, a, b):
        return [self.b_and(x, y) for x, y in zip(a, b)]

    def bv_or(self, a, b):
        return [self.b_or(x, y) for x, y in zip(a, b)]

    def bv_xor(self, a, b):
        return [self.b_xor(x, y) for x, y in zip(a, b)]

    def bv_not(self, a):
        return [self.neg(x) for x in a]

    def bv_ite(self, sel, a, b):
        return [self.b_ite(sel, x, y) for x, y in zip(a, b)]

    def bv_shl_const(self, a, k: int):
        w = len(a)
        if k >= w:
            return ["0"] * w
        return ["0"] * k + a[: w - k]

    def bv_lshr_const(self, a, k: int):
        w = len(a)
        if k >= w:
            return ["0"] * w
        return a[k:] + ["0"] * k

    def bv_ashr_const(self, a, k: int):
        w = len(a)
        msb = a[-1]
        if k >= w:
            return [msb] * w
        return a[k:] + [msb] * k

    def bv_add(self, a, b, cin="0"):
        """Ripple-carry adder returning (sum_bits, cout)."""
        carry = cin
        out = []
        for ai, bi in zip(a, b):
            if ai == "0" and bi == "0":
                out.append(carry)
                carry = "0"
            elif ai == "1" and bi == "1":
                out.append(self.neg(carry))
                carry = "1"
            elif carry == "0":
                out.append(self.b_xor(ai, bi))
                carry = self.b_and(ai, bi)
            elif carry == "1":
                out.append(self.neg(self.b_xor(ai, bi)))
                carry = self.b_or(ai, bi)
            else:
                axb = self.b_xor(ai, bi)
                out.append(self.b_xor(axb, carry))
                c1 = self.b_and(ai, bi)
                c2 = self.b_and(axb, carry)
                carry = self.b_or(c1, c2)
        return out, carry

    def bv_neg(self, a):
        return self.bv_add(self.bv_not(a), ["0"] * len(a), cin="1")[0]

    def bv_sub(self, a, b):
        """Two's complement subtraction a - b = a + (~b) + 1."""
        return self.bv_add(a, self.bv_not(b), cin="1")

    def bv_mul_const(self, a, const_val: int):
        """Low-w bits of a * const_val via shift-add tree."""
        w = len(a)
        acc = ["0"] * w
        for k in range(w):
            if (const_val >> k) & 1:
                acc, _ = self.bv_add(acc, self.bv_shl_const(a, k))
        return acc

    def bv_ult(self, a, b):
        """Unsigned a < b via borrow out of a - b (cout == 0 iff a < b)."""
        _, cout = self.bv_sub(a, b)
        return self.neg(cout)

    def bv_slt(self, a, b):
        """Signed a <s b by flipping sign bits then unsigned compare."""
        sa = a[:-1] + [self.neg(a[-1])]
        sb = b[:-1] + [self.neg(b[-1])]
        return self.bv_ult(sa, sb)

    def bv_barrel_shr(self, a, cnt_bits, arith: bool):
        """Logarithmic barrel right shifter (MK85 bvashr_part.c structure)."""
        cur = list(a)
        for i, cb in enumerate(cnt_bits):
            shift = 1 << i
            shifted = self.bv_ashr_const(cur, shift) if arith else self.bv_lshr_const(cur, shift)
            cur = self.bv_ite(cb, shifted, cur)
        return cur

    def fix_word(self, bits, value: int):
        for i, b in enumerate(bits):
            bit = (value >> i) & 1
            if b in ("0", "1"):
                assert int(b) == bit
            else:
                want_pos = (bit == 1) ^ b[1]
                self.constraints.append(b[0] if want_pos else f"!{b[0]}")

    def assert_eq_words(self, a, b):
        for ai, bi in zip(a, b):
            if ai == bi:
                continue
            if ai == "0":
                self.constraints.append(self.expr(self.neg(bi)))
            elif ai == "1":
                self.constraints.append(self.expr(bi))
            elif bi == "0":
                self.constraints.append(self.expr(self.neg(ai)))
            elif bi == "1":
                self.constraints.append(self.expr(ai))
            else:
                self.constraints.append(f"{self.expr(ai)} <=> {self.expr(bi)}")

    def assert_neq_words(self, a, b):
        diffs = []
        for ai, bi in zip(a, b):
            if ai == bi:
                continue
            if ai == "0":
                diffs.append(self.expr(bi))
            elif ai == "1":
                diffs.append(self.expr(self.neg(bi)))
            elif bi == "0":
                diffs.append(self.expr(ai))
            elif bi == "1":
                diffs.append(self.expr(self.neg(ai)))
            else:
                diffs.append(f"({self.expr(ai)} xor {self.expr(bi)})")
        if not diffs:
            self.constraints.append("0 = 1")
        else:
            self.constraints.append(" || ".join(diffs))

    def render(self, header: str, root_name: str = "proof") -> str:
        lines = [header, f"opt {root_name}"]
        lines.extend(f"  {d}" for d in self.decls)
        lines.extend(f"  [ {c} ]" for c in self.constraints)
        return "\n".join(lines) + "\n"


def _named_word(bc: BitCircuit, bits, prefix: str):
    """Expose a derived word as named optional features for decoding."""
    named = bc.new_word(len(bits), prefix)
    bc.assert_eq_words(named, bits)
    return named


# ---------------------------------------------------------------------------
# §4.1 & §4.2: Bizarre XOR alternative
# ---------------------------------------------------------------------------

def _gen_xor_models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. 64-bit SMT-LIB form: (x + y) - ((x & y) << 1) == x ^ y
    for variant in ("consistency", "equiv"):
        bc = BitCircuit()
        x = bc.new_word(64, "x")
        y = bc.new_word(64, "y")
        sum_xy, _ = bc.bv_add(x, y)
        and_xy = bc.bv_and(x, y)
        carry2 = bc.bv_shl_const(and_xy, 1)
        lhs, _ = bc.bv_sub(sum_xy, carry2)
        rhs = bc.bv_xor(x, y)
        if variant == "consistency":
            bc.fix_word(x, 0x5555555555555555)
            bc.fix_word(y, 0x3333333333333333)
            _named_word(bc, lhs, "lhs")
            _named_word(bc, rhs, "rhs")
            bc.assert_eq_words(lhs, rhs)
            hdr = "// SSBE 4.1.1: 64-bit bizarre XOR consistency witness."
        else:
            bc.assert_neq_words(lhs, rhs)
            hdr = "// SSBE 4.1.1: 64-bit (x + y) - ((x & y) << 1) != (x ^ y) counterexample search (UNSAT)."
        out[f"xor/bizarre-64-{variant}.cfr"] = bc.render(hdr)

    # 2. 64-bit XOR_SAT.py::chk2 miter: (-(x & y) << 1) + x + y == x ^ y
    bc = BitCircuit()
    x = bc.new_word(64, "x")
    y = bc.new_word(64, "y")
    step1 = bc.bv_and(x, y)
    step2 = bc.bv_shl_const(bc.bv_neg(step1), 1)
    s1, _ = bc.bv_add(step2, x)
    res1, _ = bc.bv_add(s1, y)
    res2 = bc.bv_xor(x, y)
    bc.assert_neq_words(res1, res2)
    out["xor/bizarre-64-neg-miter.cfr"] = bc.render(
        "// SSBE 4.2 (XOR_SAT.py chk2): 64-bit (-(x & y) << 1) + x + y != (x ^ y) miter (UNSAT)."
    )

    # 3. 64-bit §4.1 mask32 bug: ((x & y) * 0x00000000FFFFFFFE) + x + y != x ^ y (SAT)
    # Note: 0x00000000FFFFFFFE = 2^32 - 2 mod 2^64, so t * 0xFFFFFFFE = (t << 32) - (t << 1).
    bc = BitCircuit()
    x = bc.new_word(64, "x")
    y = bc.new_word(64, "y")
    t = bc.bv_and(x, y)
    prod, _ = bc.bv_sub(bc.bv_shl_const(t, 32), bc.bv_shl_const(t, 1))
    s1, _ = bc.bv_add(prod, x)
    lhs, _ = bc.bv_add(s1, y)
    rhs = bc.bv_xor(x, y)
    _named_word(bc, lhs, "lhs")
    _named_word(bc, rhs, "rhs")
    bc.assert_neq_words(lhs, rhs)
    out["xor/bizarre-64-mask32-bug.cfr"] = bc.render(
        "// SSBE 4.1: 64-bit bug using 32-bit 0xFFFFFFFE instead of -2 (SAT counterexample)."
    )

    # 4. §4.2 prose sign-typo bug (XOR_SAT/main_EN.tex): ((x & y) * 2) - (x + y) != x ^ y (SAT)
    bc = BitCircuit()
    x = bc.new_word(64, "x")
    y = bc.new_word(64, "y")
    sum_xy, _ = bc.bv_add(x, y)
    carry2 = bc.bv_shl_const(bc.bv_and(x, y), 1)
    lhs, _ = bc.bv_sub(carry2, sum_xy)
    rhs = bc.bv_xor(x, y)
    _named_word(bc, lhs, "lhs")
    _named_word(bc, rhs, "rhs")
    bc.assert_neq_words(lhs, rhs)
    out["xor/bizarre-64-prose-sign-bug.cfr"] = bc.render(
        "// SSBE 4.2 prose typo: (x & y)*2 - (x + y) is -(x ^ y), not x ^ y (SAT counterexample)."
    )

    # 5. 8-bit XOR_SAT.py::chk1 multiplier miter: low8((x & y) * 0xFE) + x + y == x ^ y
    for variant in ("consistency", "equiv"):
        bc = BitCircuit()
        x = bc.new_word(8, "x")
        y = bc.new_word(8, "y")
        step1 = bc.bv_and(x, y)
        prod = bc.bv_mul_const(step1, 0xFE)
        s1, _ = bc.bv_add(prod, x)
        res1, _ = bc.bv_add(s1, y)
        res2 = bc.bv_xor(x, y)
        if variant == "consistency":
            bc.fix_word(x, 0x5A)
            bc.fix_word(y, 0x3C)
            _named_word(bc, res1, "lhs")
            _named_word(bc, res2, "rhs")
            bc.assert_eq_words(res1, res2)
            hdr = "// SSBE 4.2 (XOR_SAT.py chk1): 8-bit multiplier XOR consistency witness."
        else:
            bc.assert_neq_words(res1, res2)
            hdr = "// SSBE 4.2 (XOR_SAT.py chk1): 8-bit multiplier miter != XOR (UNSAT)."
        out[f"xor/mul8-{variant}.cfr"] = bc.render(hdr)

    # 6. §4.1.2 Universal quantifier formulation in Clafer (`all x; y : Nibble`)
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

    # Helper expressions for 4-bit bitwise AND and XOR on Nibble a, b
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
    out: dict[str, str] = {}
    for variant in ("consistency", "equiv", "aha-shrs-bug"):
        bc = BitCircuit()
        x = bc.new_word(64, "x")
        y = bc.new_word(64, "y")
        # Exact 65-bit unsigned floor average: ((0::x) + (0::y)) >>u 1
        sum65, _ = bc.bv_add(x + ["0"], y + ["0"])
        exact_avg = sum65[1:]  # 64-bit result of 65-bit logical right shift by 1
        x_and_y = bc.bv_and(x, y)
        x_xor_y = bc.bv_xor(x, y)
        if variant == "aha-shrs-bug":
            shifted = bc.bv_ashr_const(x_xor_y, 1)
            hdr = "// SSBE 4.3 Aha! discrepancy: arithmetic >>s in Dietz formula fails unsigned 64-bit average (SAT)."
        else:
            shifted = bc.bv_lshr_const(x_xor_y, 1)
            hdr = (
                "// SSBE 4.3: 64-bit unsigned Dietz consistency witness on overflow-prone inputs."
                if variant == "consistency"
                else "// SSBE 4.3: 64-bit unsigned Dietz formula (x&y) + ((x^y)>>u 1) != ((x+y)>>u 1) (UNSAT)."
            )
        dietz, _ = bc.bv_add(x_and_y, shifted)
        if variant == "consistency":
            bc.fix_word(x, 0xFFFFFFFFFFFFFF00)
            bc.fix_word(y, 0xFFFFFFFFFFFFFF80)
            _named_word(bc, exact_avg, "exact")
            _named_word(bc, dietz, "dietz")
            bc.assert_eq_words(exact_avg, dietz)
        elif variant == "equiv":
            bc.assert_neq_words(exact_avg, dietz)
        else:
            _named_word(bc, exact_avg, "exact")
            _named_word(bc, dietz, "dietz")
            bc.assert_neq_words(exact_avg, dietz)
        out[f"dietz/unsigned-64-{variant}.cfr"] = bc.render(hdr)
    return out


# ---------------------------------------------------------------------------
# §4.4: ADD/SUB swap (32-bit BV + QF_LIA) & xor_swap_Z3_check weak-check bug
# ---------------------------------------------------------------------------

def _gen_swap_models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. QF_LIA (XOR_swap3.smt): unbounded integer ADD/SUB swap
    out["swap/addsub-lia-consistency.cfr"] = (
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
    )
    out["swap/addsub-lia-equiv.cfr"] = (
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
    )

    # 2. 32-bit BV (XOR_swap2.smt): wrapping modular ADD/SUB swap
    for variant in ("consistency", "equiv"):
        bc = BitCircuit()
        x1 = bc.new_word(32, "x1")
        y1 = bc.new_word(32, "y1")
        x2, _ = bc.bv_add(x1, y1)
        y3, _ = bc.bv_sub(x2, y1)
        x4, _ = bc.bv_sub(x2, y3)
        if variant == "consistency":
            bc.fix_word(x1, 0xDEADBEEF)
            bc.fix_word(y1, 0xCAFEBABE)
            _named_word(bc, x4, "x4")
            _named_word(bc, y3, "y3")
            bc.assert_eq_words(x4, y1)
            bc.assert_eq_words(y3, x1)
            hdr = "// SSBE 4.4.1 (XOR_swap2.smt): 32-bit wrapping ADD/SUB swap consistency."
        else:
            bc.assert_neq_words(x4 + y3, y1 + x1)
            hdr = "// SSBE 4.4.1 (XOR_swap2.smt): 32-bit wrapping ADD/SUB swap counterexample (UNSAT)."
        out[f"swap/addsub-bv32-{variant}.cfr"] = bc.render(hdr)

    # 3. Source discrepancy in xor_swap_Z3_check.py: checking (init_X ^ init_Y == X ^ Y)
    # does NOT distinguish swapping from a broken no-op!
    bc = BitCircuit()
    x1 = bc.new_word(32, "x1")
    y1 = bc.new_word(32, "y1")
    # Broken no-op "swap": x_out = x1, y_out = y1
    x_out = _named_word(bc, x1, "xout")
    y_out = _named_word(bc, y1, "yout")
    bc.assert_eq_words(bc.bv_xor(x1, y1), bc.bv_xor(x_out, y_out))
    bc.assert_neq_words(x_out + y_out, y1 + x1)
    out["swap/xor-weak-check-bug.cfr"] = bc.render(
        "// SSBE 4.4 discrepancy: xor_swap_Z3_check.py checks only (init_X^init_Y == X^Y),\n"
        "// which a broken no-op swap (xout=x1, yout=y1) passes whenever x1 != y1 (SAT)."
    )
    return out


# ---------------------------------------------------------------------------
# §4.5 & §4.6: Expression simplification (simp.py & simplify.py)
# ---------------------------------------------------------------------------

def _gen_simplify_models() -> dict[str, str]:
    out: dict[str, str] = {}

    # §4.5 simp.py linear pair 1 & 2
    out["simplify/z3-linear-consistency.cfr"] = (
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
    )
    out["simplify/z3-linear-equiv.cfr"] = (
        "//# OPTIONS --minint=-30 --maxint=30\n"
        "// SSBE 4.5 (simp.py): linear simplifications counterexample search (UNSAT).\n"
        "check\n"
        "  x -> integer\n"
        "  y -> integer\n"
        "  [ (x + y + 2 * x + 3 != 3 + 3 * x + y) || !((x < y + x + 2) <=> !(y <= -2)) ]\n"
    )

    # §4.5 simp.py quadratic pair 3
    out["simplify/z3-quad-consistency.cfr"] = (
        "//# OPTIONS --minint=-10 --maxint=10\n"
        "// SSBE 4.5 (simp.py): quadratic simplification consistency witness.\n"
        "check\n"
        "  x -> integer\n"
        "  y -> integer\n"
        "  [ x = 2 && y = 1 ]\n"
        "  [ x + 1 >= 3 && x * x + x * x + y * y + 2 >= 5 ]\n"
        "  [ x >= 2 && 2 * x * x + y * y >= 3 ]\n"
    )
    out["simplify/z3-quad-equiv.cfr"] = (
        "//# OPTIONS --minint=-10 --maxint=10\n"
        "// SSBE 4.5 (simp.py): quadratic simplification counterexample search (UNSAT).\n"
        "check\n"
        "  x -> integer\n"
        "  y -> integer\n"
        "  [ !((x + 1 >= 3 && x * x + x * x + y * y + 2 >= 5) <=> (x >= 2 && 2 * x * x + y * y >= 3)) ]\n"
    )

    # §4.6 simplify.py Hex-Rays condition over integers (UNSAT) and reals (SAT!)
    out["simplify/hexrays-int-consistency.cfr"] = (
        "//# OPTIONS --minint=-10 --maxint=20\n"
        "// SSBE 4.6 (simplify.py): Hex-Rays expression consistency witness (x=5, y=0).\n"
        "check\n"
        "  x -> integer\n"
        "  y -> integer\n"
        "  [ x = 5 && y = 0 ]\n"
        "  [ (x != 7 || y != 0) && (x < 6 || x > 7) ]\n"
        "  [ x != 6 && x != 7 ]\n"
    )
    out["simplify/hexrays-int-equiv.cfr"] = (
        "//# OPTIONS --minint=-10 --maxint=20\n"
        "// SSBE 4.6 (simplify.py): Hex-Rays integer equivalence counterexample search (UNSAT).\n"
        "check\n"
        "  x -> integer\n"
        "  y -> integer\n"
        "  [ !(((x != 7 || y != 0) && (x < 6 || x > 7)) <=> (x != 6 && x != 7)) ]\n"
    )
    out["simplify/hexrays-real-counterexample.cfr"] = (
        "// SSBE 4.6 domain subtlety: over real numbers, x in (6, 7) breaks the rewrite (SAT on Z3).\n"
        "check\n"
        "  x -> real\n"
        "  y -> real\n"
        "  [ !(((x != 7.0 || y != 0.0) && (x < 6.0 || x > 7.0)) <=> (x != 6.0 && x != 7.0)) ]\n"
    )
    return out


# ---------------------------------------------------------------------------
# §4.7: 64-bit bit reverse (bitrev_Z3.py & bitrev_MK85.py)
# ---------------------------------------------------------------------------

def _bitrev8(bc: BitCircuit, x):
    x = bc.bv_or(bc.bv_lshr_const(x, 4), bc.bv_shl_const(x, 4))
    x = bc.bv_or(
        bc.bv_lshr_const(bc.bv_and(x, bc.const_word(0xCC, 8)), 2),
        bc.bv_shl_const(bc.bv_and(x, bc.const_word(0x33, 8)), 2),
    )
    x = bc.bv_or(
        bc.bv_lshr_const(bc.bv_and(x, bc.const_word(0xAA, 8)), 1),
        bc.bv_shl_const(bc.bv_and(x, bc.const_word(0x55, 8)), 1),
    )
    return x


def _bitrev16_unopt(bc: BitCircuit, x):
    lo = _bitrev8(bc, x[:8])
    hi = _bitrev8(bc, x[8:])
    return hi + lo


def _bitrev32_unopt(bc: BitCircuit, x):
    lo = _bitrev16_unopt(bc, x[:16])
    hi = _bitrev16_unopt(bc, x[16:])
    return hi + lo


def _bitrev64_unopt(bc: BitCircuit, x):
    lo = _bitrev32_unopt(bc, x[:32])
    hi = _bitrev32_unopt(bc, x[32:])
    return hi + lo


def _bitrev64_cado(bc: BitCircuit, a):
    a = bc.bv_xor(bc.bv_lshr_const(a, 32), bc.bv_shl_const(a, 32))
    for shift, mask in (
        (16, 0x0000FFFF0000FFFF),
        (8, 0x00FF00FF00FF00FF),
        (4, 0x0F0F0F0F0F0F0F0F),
        (2, 0x3333333333333333),
        (1, 0x5555555555555555),
    ):
        m = bc.const_word(mask, 64)
        nm = bc.const_word((~mask) & ((1 << 64) - 1), 64)
        a = bc.bv_xor(
            bc.bv_and(bc.bv_lshr_const(a, shift), m),
            bc.bv_and(bc.bv_shl_const(a, shift), nm),
        )
    return a


def _gen_bitrev_models() -> dict[str, str]:
    out: dict[str, str] = {}
    for variant in ("consistency", "spec-equiv", "russian-doll-equiv", "involutory"):
        bc = BitCircuit()
        x = bc.new_word(64, "x")
        cado = _bitrev64_cado(bc, x)
        if variant == "consistency":
            bc.fix_word(x, 0x0123456789ABCDEF)
            _named_word(bc, cado, "rev")
            hdr = "// SSBE 4.7: 64-bit CADO-NFS bitrev64 consistency witness."
        elif variant == "spec-equiv":
            bc.assert_neq_words(cado, list(reversed(x)))
            hdr = "// SSBE 4.7: bitrev64(x) != direct bit reversal rev(x) (UNSAT)."
        elif variant == "russian-doll-equiv":
            unopt = _bitrev64_unopt(bc, x)
            bc.assert_neq_words(cado, unopt)
            hdr = "// SSBE 4.7: bitrev64(x) != bitrev64_unoptimized(x) (UNSAT)."
        else:
            unopt = _bitrev64_unopt(bc, x)
            roundtrip = _bitrev64_cado(bc, unopt)
            bc.assert_neq_words(roundtrip, x)
            hdr = "// SSBE 4.7 (bitrev_Z3.py): bitrev64(bitrev64_unoptimized(x)) != x (UNSAT)."
        out[f"bitrev/bitrev64-{variant}.cfr"] = bc.render(hdr)
    return out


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
    for variant, fixed_x in (
        ("consistency-neg42", (-42) & 0xFFFFFFFF),
        ("consistency-intmin", 0x80000000),
        ("equiv", None),
    ):
        bc = BitCircuit()
        x = bc.new_word(32, "x")
        neg_x = bc.bv_neg(x)
        res1 = bc.bv_ite(x[31], neg_x, x)
        y = [x[31]] * 32  # x >>s 31
        res2, _ = bc.bv_sub(bc.bv_xor(x, y), y)
        if fixed_x is not None:
            bc.fix_word(x, fixed_x)
            _named_word(bc, res1, "r1")
            _named_word(bc, res2, "r2")
            bc.assert_eq_words(res1, res2)
            hdr = f"// SSBE 4.10 (abs.smt): 32-bit branchless abs consistency ({variant})."
        else:
            bc.assert_neq_words(res1, res2)
            hdr = "// SSBE 4.10 (abs.smt): 32-bit branchless abs counterexample search (UNSAT)."
        out[f"abs/abs32-{variant}.cfr"] = bc.render(hdr)
    return out


# ---------------------------------------------------------------------------
# §4.11: Branchless min/max (32-bit unsigned & signed)
# ---------------------------------------------------------------------------

def _gen_minmax_models() -> dict[str, str]:
    out: dict[str, str] = {}
    for signed in (False, True):
        tag = "signed" if signed else "unsigned"
        for variant in ("consistency", "equiv"):
            bc = BitCircuit()
            x = bc.new_word(32, "x")
            y = bc.new_word(32, "y")
            lt = bc.bv_slt(x, y) if signed else bc.bv_ult(x, y)
            # min1 = (x <= y ? x : y) == (x < y ? x : y), max1 = (x >= y ? x : y) == (x < y ? y : x)
            min1 = bc.bv_ite(lt, x, y)
            max1 = bc.bv_ite(lt, y, x)
            # -(x < y ? 1 : 0) is all-1s if lt else all-0s
            mask = [lt] * 32
            xy_xor = bc.bv_xor(x, y)
            masked = bc.bv_and(xy_xor, mask)
            min2 = bc.bv_xor(y, masked)
            max2 = bc.bv_xor(x, masked)
            if variant == "consistency":
                bc.fix_word(x, 0xFFFFFFFF)
                bc.fix_word(y, 0x00000001)
                _named_word(bc, min1, "min1")
                _named_word(bc, max1, "max1")
                _named_word(bc, min2, "min2")
                _named_word(bc, max2, "max2")
                bc.assert_eq_words(min1, min2)
                bc.assert_eq_words(max1, max2)
                hdr = f"// SSBE 4.11 ({tag}): consistency at x=0xFFFFFFFF, y=1."
            else:
                bc.assert_neq_words(min1 + max1, min2 + max2)
                hdr = f"// SSBE 4.11 ({tag}): branchless min/max counterexample search (UNSAT)."
            out[f"minmax/minmax32-{tag}-{variant}.cfr"] = bc.render(hdr)
    return out


# ---------------------------------------------------------------------------
# §4.12: Determine if 32-bit word has a zero byte (nozerobytes.smt)
# ---------------------------------------------------------------------------

def _gen_haszero_models() -> dict[str, str]:
    out: dict[str, str] = {}

    def build(drop_notv: bool = False):
        bc = BitCircuit()
        v = bc.new_word(32, "v")
        sub, _ = bc.bv_sub(v, bc.const_word(0x01010101, 32))
        if drop_notv:
            raw = sub
        else:
            raw = bc.bv_and(sub, bc.bv_not(v))
        # Mask with 0x80808080 -> only bits 7, 15, 23, 31 survive
        flag_bits = [raw[7], raw[15], raw[23], raw[31]]
        out_nz = bc.b_or(bc.b_or(flag_bits[0], flag_bits[1]), bc.b_or(flag_bits[2], flag_bits[3]))

        # HasZeroByte: at least one of the 4 bytes is all zeros
        byte_zero = []
        for b in range(4):
            nz = "0"
            for i in range(8):
                nz = bc.b_or(nz, v[8 * b + i])
            byte_zero.append(bc.neg(nz))
        has_zero = bc.b_or(bc.b_or(byte_zero[0], byte_zero[1]), bc.b_or(byte_zero[2], byte_zero[3]))
        return bc, v, flag_bits, out_nz, has_zero

    # 1. Consistency: word with zero byte (0x12003456) and without (0x12345678)
    for tag, val, expect_zero in (("zero", 0x12003456, True), ("nonzero", 0x12345678, False)):
        bc, v, flag_bits, out_nz, has_zero = build()
        bc.fix_word(v, val)
        hz = bc.new_bit("hasZero")
        nz = bc.new_bit("outNonZero")
        bc.assert_eq_words([hz, nz], [has_zero, out_nz])
        bc.constraints.append(hz[0] if expect_zero else f"!{hz[0]}")
        bc.constraints.append(nz[0] if expect_zero else f"!{nz[0]}")
        out[f"haszero/haszero32-consistency-{tag}.cfr"] = bc.render(
            f"// SSBE 4.12: haszero consistency witness ({tag}, v=0x{val:08X})."
        )

    # 2. Source direction (nozerobytes.smt): HasZeroByte && out == 0 (UNSAT)
    bc, v, _, out_nz, has_zero = build()
    bc.constraints.append(bc.expr(has_zero))
    bc.constraints.append(bc.expr(bc.neg(out_nz)))
    out["haszero/haszero32-source-dir.cfr"] = bc.render(
        "// SSBE 4.12 (nozerobytes.smt): HasZeroByte && (out == 0) counterexample (UNSAT)."
    )

    # 3. Missing converse direction: !HasZeroByte && out != 0 (UNSAT)
    bc, v, _, out_nz, has_zero = build()
    bc.constraints.append(bc.expr(bc.neg(has_zero)))
    bc.constraints.append(bc.expr(out_nz))
    out["haszero/haszero32-converse-dir.cfr"] = bc.render(
        "// SSBE 4.12 converse (omitted by nozerobytes.smt): !HasZeroByte && (out != 0) (UNSAT)."
    )

    # 4. Dropped `& ~v` mutation: passes source-dir (UNSAT), fails converse-dir (SAT false positive!)
    bc, v, _, out_nz, has_zero = build(drop_notv=True)
    bc.constraints.append(bc.expr(has_zero))
    bc.constraints.append(bc.expr(bc.neg(out_nz)))
    out["haszero/haszero32-drop-notv-source.cfr"] = bc.render(
        "// SSBE 4.12 mutation (dropping ~v): still passes nozerobytes.smt's one-way check (UNSAT)."
    )

    bc, v, _, out_nz, has_zero = build(drop_notv=True)
    bc.constraints.append(bc.expr(bc.neg(has_zero)))
    bc.constraints.append(bc.expr(out_nz))
    out["haszero/haszero32-drop-notv-converse.cfr"] = bc.render(
        "// SSBE 4.12 mutation (dropping ~v): caught by converse check with false positive (SAT)."
    )
    return out


# ---------------------------------------------------------------------------
# §4.13: Arithmetical shift right bit-twiddling hack (bvashr.smt & bvashr_part.c)
# ---------------------------------------------------------------------------

def _gen_bvashr_models() -> dict[str, str]:
    out: dict[str, str] = {}
    bias = 0x80000000

    for variant in ("consistency", "equiv"):
        bc = BitCircuit()
        x = bc.new_word(32, "x")
        n = bc.new_word(5, "n")  # 0..31 (bvule n 31)
        # MK85 barrel arithmetic right shifter
        res1 = bc.bv_barrel_shr(x, n, arith=True)
        # Hack: ((x + 0x80000000) >>u n) - (0x80000000 >>u n)
        x_biased, _ = bc.bv_add(x, bc.const_word(bias, 32))
        s_x = bc.bv_barrel_shr(x_biased, n, arith=False)
        s_b = bc.bv_barrel_shr(bc.const_word(bias, 32), n, arith=False)
        res2, _ = bc.bv_sub(s_x, s_b)
        if variant == "consistency":
            bc.fix_word(x, 0x80000010)
            bc.fix_word(n, 4)
            _named_word(bc, res1, "r1")
            _named_word(bc, res2, "r2")
            bc.assert_eq_words(res1, res2)
            hdr = "// SSBE 4.13 (bvashr.smt): consistency at x=0x80000010, n=4 -> 0xF8000001."
        else:
            bc.assert_neq_words(res1, res2)
            hdr = "// SSBE 4.13 (bvashr.smt): MK85 barrel bvashr != unsigned-shift hack for n in 0..31 (UNSAT)."
        out[f"bvashr/bvashr32-{variant}.cfr"] = bc.render(hdr)

    # Guard necessity (bvashr_part.c disable_shifter for n >= 32):
    # At n = 32, bvashr(x, 32) = repeat(MSB(x), 32), while lshr yields 0 -> 0 - 0 = 0!
    bc = BitCircuit()
    x = bc.new_word(32, "x")
    n = bc.new_word(6, "n")  # 0..63, testing n >= 32 via n[5]
    disable = n[5]
    res1_in = bc.bv_barrel_shr(x, n[:5], arith=True)
    res1 = bc.bv_ite(disable, [x[31]] * 32, res1_in)
    x_biased, _ = bc.bv_add(x, bc.const_word(bias, 32))
    s_x = bc.bv_ite(disable, ["0"] * 32, bc.bv_barrel_shr(x_biased, n[:5], arith=False))
    s_b = bc.bv_ite(disable, ["0"] * 32, bc.bv_barrel_shr(bc.const_word(bias, 32), n[:5], arith=False))
    res2, _ = bc.bv_sub(s_x, s_b)
    _named_word(bc, res1, "r1")
    _named_word(bc, res2, "r2")
    bc.assert_neq_words(res1, res2)
    out["bvashr/bvashr32-shift32-bug.cfr"] = bc.render(
        "// SSBE 4.13 guard necessity: relaxing bvule n 31 to 6-bit n in 0..63 breaks the hack\n"
        "// whenever n >= 32 and x < 0 (SAT counterexample)."
    )
    return out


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
