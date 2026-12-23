"""Generate Clafer models for SSBE §3.7 (Modulo inverse using SMT-solvers)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from proofs.generate import BitCircuit, _named_word


def models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. 16-bit faithful modinv.smt WITHOUT MSB mask: 0x1236 * m == 0x0612 (mod 2^16)
    # Exposes that EVEN multiplier 0x1236 admits TWO solutions: 0x2AAB and 0xAAAB!
    bc = BitCircuit()
    m = bc.new_word(16, "m")
    prod = bc.bv_mul_const(m, 0x1236)
    bc.assert_eq_words(prod, bc.const_word(0x0612, 16))
    out["modinv-16-source-unmasked.cfr"] = bc.render(
        "// SSBE 3.7 (modinv.smt without MSB mask): 0x1236 * m == 0x0612 (mod 2^16).\n"
        "// Because 0x1236 is even, two 16-bit solutions exist: 0x2AAB and 0xAAAB.",
        root_name="Problem",
    )

    # 2. 16-bit modinv.smt WITH MSB mask (m & 0x8000 == 0): isolates 0x2AAB (which is NOT 3^-1 mod 2^16!)
    bc = BitCircuit()
    m = bc.new_word(16, "m")
    prod = bc.bv_mul_const(m, 0x1236)
    bc.assert_eq_words(prod, bc.const_word(0x0612, 16))
    bc.constraints.append(bc.expr(bc.neg(m[15])))
    out["modinv-16-source-masked.cfr"] = bc.render(
        "// SSBE 3.7 (modinv.smt verbatim): adds (m & 0x8000) == 0, uniquely selecting 0x2AAB.\n"
        "// Discrepancy: 3 * 0x2AAB == 0x8001 != 1 (mod 2^16), so 0x2AAB is NOT the true inverse of 3.",
        root_name="Problem",
    )

    # 3. True 16-bit modular inverse of 3 mod 2^16: 3 * m == 1 (mod 2^16) -> unique 0xAAAB!
    bc = BitCircuit()
    m = bc.new_word(16, "m")
    prod = bc.bv_mul_const(m, 3)
    bc.assert_eq_words(prod, bc.const_word(1, 16))
    out["modinv-16-true-inv3.cfr"] = bc.render(
        "// SSBE 3.7 true 16-bit inverse: 3 * m == 1 (mod 2^16) uniquely selects m = 0xAAAB (43691).",
        root_name="Problem",
    )

    # 4. 16-bit divisor 10 has NO modular inverse mod 2^16: 10 * m == 1 (mod 2^16) is UNSAT
    bc = BitCircuit()
    m = bc.new_word(16, "m")
    prod = bc.bv_mul_const(m, 10)
    bc.assert_eq_words(prod, bc.const_word(1, 16))
    out["modinv-16-div10-unsat.cfr"] = bc.render(
        "// SSBE 3.7: gcd(10, 2^16) = 2 > 1, so 10 * m == 1 (mod 2^16) is UNSAT.",
        root_name="Problem",
    )

    # 5. 32-bit Z3Py listing in unbounded LIA (Z3): (0x1234567 * 3) * m == 0x1234567 (mod 2^32)
    # 0x1234567 = 19088743 (ODD!), const = 57266229, 2^32 = 4 * 1073741824.
    # Unique solution: m = 2863311531 = 0xAAAAAAAB (split into hi16/lo16 to keep literals in signed 32-bit range).
    out["modinv-32-div3-lia.cfr"] = (
        "// SSBE 3.7 (Z3Py 32-bit listing): (0x1234567 * 3) * m == 0x1234567 (mod 2^32).\n"
        "// Because 0x1234567 is odd, the solution is unique: m = 0xAAAAAAAB = 43690 * 65536 + 43691.\n"
        "Problem\n"
        "  mHi -> integer\n"
        "  mLo -> integer\n"
        "  q -> integer\n"
        "  p30 -> integer\n"
        "  [ p30 = 1073741824 ]\n"
        "  [ mHi >= 0 && mHi < 65536 ]\n"
        "  [ mLo >= 0 && mLo < 65536 ]\n"
        "  [ q >= 0 ]\n"
        "  [ 57266229 * (mHi * 65536 + mLo) = 4 * p30 * q + 19088743 ]\n"
    )

    # 6. 32-bit divisor 10 UNSAT in unbounded LIA (Z3): 10 * m == 1 (mod 2^32)
    out["modinv-32-div10-unsat-lia.cfr"] = (
        "// SSBE 3.7: 10 has no modular inverse modulo 2^32 (UNSAT).\n"
        "Problem\n"
        "  mHi -> integer\n"
        "  mLo -> integer\n"
        "  q -> integer\n"
        "  p30 -> integer\n"
        "  [ p30 = 1073741824 ]\n"
        "  [ mHi >= 0 && mHi < 65536 ]\n"
        "  [ mLo >= 0 && mLo < 65536 ]\n"
        "  [ q >= 0 ]\n"
        "  [ 10 * (mHi * 65536 + mLo) = 4 * p30 * q + 1 ]\n"
    )

    return out


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 3 §3.7 modinv Clafer files.")


if __name__ == "__main__":
    main()
