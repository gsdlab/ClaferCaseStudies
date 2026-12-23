"""Generate Clafer models for SSBE §3.15 (TAOCP 7.1.3 Exercise 15: 4-bit identity synthesis)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from proofs.generate import BitCircuit


def models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. Enumerate all 4-bit (a, b) such that ((x+a)^b)-a == ((x-a)^b)+a holds for ALL x in 0..15.
    bc = BitCircuit()
    a = bc.new_word(4, "a")
    b = bc.new_word(4, "b")
    for x_val in range(16):
        xw = bc.const_word(x_val, 4)
        xp, _ = bc.bv_add(xw, a)
        xm, _ = bc.bv_sub(xw, a)
        lhs, _ = bc.bv_sub(bc.bv_xor(xp, b), a)
        rhs, _ = bc.bv_add(bc.bv_xor(xm, b), a)
        bc.assert_eq_words(lhs, rhs)
    out["ex15-4bit.cfr"] = bc.render(
        "// SSBE 3.15 (TAOCP 7.1.3 Ex 15): find all 4-bit (a, b) such that\n"
        "// ((x + a) ^ b) - a == ((x - a) ^ b) + a for all 4-bit x (128 solutions).",
        root_name="Problem",
    )

    # 2. Prove equivalence against Knuth's closed-form characterization for 4-bit words:
    # (a_0 => (!b_1 && !b_2)) && ((!a_0 && a_1) => !b_2)
    bc = BitCircuit()
    a = bc.new_word(4, "a")
    b = bc.new_word(4, "b")
    all_ok = "1"
    for x_val in range(16):
        xw = bc.const_word(x_val, 4)
        xp, _ = bc.bv_add(xw, a)
        xm, _ = bc.bv_sub(xw, a)
        lhs, _ = bc.bv_sub(bc.bv_xor(xp, b), a)
        rhs, _ = bc.bv_add(bc.bv_xor(xm, b), a)
        for li, ri in zip(lhs, rhs):
            all_ok = bc.b_and(all_ok, bc.neg(bc.b_xor(li, ri)))

    # Closed form:
    # c1 = !a0 || (!b1 && !b2)
    # c2 = a0 || !a1 || !b2
    c1 = bc.b_or(bc.neg(a[0]), bc.b_and(bc.neg(b[1]), bc.neg(b[2])))
    c2 = bc.b_or(a[0], bc.b_or(bc.neg(a[1]), bc.neg(b[2])))
    closed = bc.b_and(c1, c2)
    bc.constraints.append(f"({bc.expr(all_ok)}) xor ({bc.expr(closed)})")
    out["ex15-closed-form-equiv.cfr"] = bc.render(
        "// SSBE 3.15: prove 4-bit identity predicate <=> Knuth closed form\n"
        "// (a0 => !b1 && !b2) && (!a0 && a1 => !b2) (UNSAT).",
        root_name="Problem",
    )
    return out


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 3 §3.15 TAOCP Ex 15 Clafer files.")


if __name__ == "__main__":
    main()
