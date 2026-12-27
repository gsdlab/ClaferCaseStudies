"""Generate native bv16/bv32 Clafer models for SSBE §3.7 (Modulo inverse using SMT-solvers)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def models() -> dict[str, str]:
    return {
        # 1. 16-bit faithful modinv.smt WITHOUT MSB mask: 0x1236 * m == 0x0612 (mod 2^16)
        "modinv-16-source-unmasked.cfr": (
            "// SSBE 3.7 (modinv.smt without MSB mask): 0x1236 * m == 0x0612 (mod 2^16).\n"
            "// Because 0x1236 is even, two 16-bit solutions exist: 0x2AAB and 0xAAAB.\n"
            "Problem\n"
            "  m -> bv16\n"
            "  [ 0x1236 * m = 0x0612 ]\n"
        ),
        # 2. 16-bit modinv.smt WITH MSB mask (m & 0x8000 == 0): isolates 0x2AAB (NOT 3^-1 mod 2^16!)
        "modinv-16-source-masked.cfr": (
            "// SSBE 3.7 (modinv.smt verbatim): adds (m & 0x8000) == 0, uniquely selecting 0x2AAB.\n"
            "// Discrepancy: 3 * 0x2AAB == 0x8001 != 1 (mod 2^16), so 0x2AAB is NOT the true inverse of 3.\n"
            "Problem\n"
            "  m -> bv16\n"
            "  [ 0x1236 * m = 0x0612 ]\n"
            "  [ (m & 0x8000) = 0 ]\n"
        ),
        # 3. True 16-bit modular inverse of 3 mod 2^16: 3 * m == 1 (mod 2^16) -> unique 0xAAAB!
        "modinv-16-true-inv3.cfr": (
            "// SSBE 3.7 true 16-bit inverse: 3 * m == 1 (mod 2^16) uniquely selects m = 0xAAAB (43691).\n"
            "Problem\n"
            "  m -> bv16\n"
            "  [ 3 * m = 1 ]\n"
        ),
        # 4. 16-bit divisor 10 has NO modular inverse mod 2^16: 10 * m == 1 (mod 2^16) is UNSAT
        "modinv-16-div10-unsat.cfr": (
            "// SSBE 3.7: gcd(10, 2^16) = 2 > 1, so 10 * m == 1 (mod 2^16) is UNSAT.\n"
            "Problem\n"
            "  m -> bv16\n"
            "  [ 10 * m = 1 ]\n"
        ),
        # 5. 32-bit Z3Py listing in native bv32: (0x1234567 * 3) * m == 0x1234567 (mod 2^32) -> unique 0xAAAAAAAB!
        "modinv-32-div3-lia.cfr": (
            "// SSBE 3.7 (Z3Py 32-bit listing in native bv32): (0x1234567 * 3) * m == 0x1234567 (mod 2^32).\n"
            "// Because 0x1234567 is odd, the solution is unique: m = 0xAAAAAAAB.\n"
            "Problem\n"
            "  m -> bv32\n"
            "  [ (bv32(0x01234567) * 3) * m = 0x01234567 ]\n"
        ),
        # 6. 32-bit divisor 10 UNSAT in native bv32: 10 * m == 1 (mod 2^32)
        "modinv-32-div10-unsat-lia.cfr": (
            "// SSBE 3.7: 10 has no modular inverse modulo 2^32 (UNSAT).\n"
            "Problem\n"
            "  m -> bv32\n"
            "  [ 10 * m = 1 ]\n"
        ),
    }


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} native bv16/bv32 modinv Clafer files.")


if __name__ == "__main__":
    main()
