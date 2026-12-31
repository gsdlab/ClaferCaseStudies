"""Generate native bv4 Clafer models for SSBE §3.15 (TAOCP 7.1.3 Exercise 15: 4-bit identity synthesis)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def models() -> dict[str, str]:
    all_ok = " && ".join(f"ok[{x}]" for x in range(16))
    return {
        "ex15-4bit.cfr": (
            "// SSBE 3.15 (TAOCP 7.1.3 Ex 15): find all 4-bit (a, b) such that\n"
            "// ((x + a) ^ b) - a == ((x - a) ^ b) + a for all 4-bit x (128 solutions, native bv4).\n"
            "Problem\n"
            "  a -> bv4\n"
            "  b -> bv4\n"
            "  for x in 0..15\n"
            "    [ (((bv4(x) + a) ^ b) - a) = (((bv4(x) - a) ^ b) + a) ]\n"
        ),
        "ex15-closed-form-equiv.cfr": (
            "// SSBE 3.15: prove 4-bit identity predicate <=> Knuth closed form\n"
            "// (a0 => !b1 && !b2) && (!a0 && a1 => !b2) (UNSAT, native bv4).\n"
            "Problem\n"
            "  a -> bv4\n"
            "  b -> bv4\n"
            "  ok[16] ?\n"
            "  for x in 0..15\n"
            "    [ ok[x] <=> ((((bv4(x) + a) ^ b) - a) = (((bv4(x) - a) ^ b) + a)) ]\n"
            "  allOk ?\n"
            f"  [ allOk <=> ({all_ok}) ]\n"
            "  closed ?\n"
            "  [ closed <=> (((extract(a, 0, 0) = 1) => (extract(b, 1, 1) = 0 && extract(b, 2, 2) = 0))"
            " && ((extract(a, 0, 0) = 0 && extract(a, 1, 1) = 1) => (extract(b, 2, 2) = 0))) ]\n"
            "  [ allOk xor closed ]\n"
        ),
    }


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} native bv4 TAOCP Ex 15 Clafer files.")


if __name__ == "__main__":
    main()
