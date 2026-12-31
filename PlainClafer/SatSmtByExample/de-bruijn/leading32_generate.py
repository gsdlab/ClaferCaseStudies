"""Generate native bv32/bv6 Clafer models for SSBE problem.3.16.leading32 (32-bit LZCNT saturation + 0x4badf0d lookup)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

LZCNT32_TABLE = [
    -1, 31,  8, 30, -1,  7, -1, -1, 29, -1, 26,  6, -1, -1,  2, -1,
    -1, 28, -1, -1, -1, 19, 25, -1,  5, -1, 17, -1, 23, 14,  1, -1,
     9, -1, -1, -1, 27, -1,  3, -1, -1, -1, 20, -1, 18, 24, 15, 10,
    -1, -1,  4, -1, 21, -1, 16, 11, -1, 22, -1, 12, 13, -1,  0, -1,
]
LZCNT32_MAGIC = 0x04BADF0D


def _class_ok_disjunction() -> str:
    clauses = ["(s = 0 && idx = 0)"]
    for clz in range(32):
        sat_val = (1 << (32 - clz)) - 1
        valid_indices = [i for i, tv in enumerate(LZCNT32_TABLE) if tv == clz]
        assert len(valid_indices) == 1
        clauses.append(f"(s = 0x{sat_val:08X} && idx = {valid_indices[0]})")
    return " || ".join(clauses)


def models() -> dict[str, str]:
    out: dict[str, str] = {}

    sat_lines = [
        "  x -> bv32",
        "  sat -> bv32",
        "  spec -> bv32",
        "  [ let s1 = x | (x >>> 1) in let s2 = s1 | (s1 >>> 2) in"
        " let s3 = s2 | (s2 >>> 4) in let s4 = s3 | (s3 >>> 8) in sat = s4 | (s4 >>> 16) ]",
        "  for i in 0..31",
        "    [ extract(spec, i, i) = (if (x >>> i) != 0 then bv1(1) else bv1(0)) ]",
    ]
    out["leading32-sat-consistency.cfr"] = "\n".join([
        "// SSBE 3.16 (leading32): 32-bit shift-OR saturation consistency at x=0x00012345 (native bv32).",
        "Problem",
        *sat_lines,
        "  [ x = 0x00012345 && sat = spec ]",
    ]) + "\n"
    out["leading32-sat-equiv.cfr"] = "\n".join([
        "// SSBE 3.16 (leading32): 5-step shift-OR saturation != prefix-OR spec over all 2^32 inputs (UNSAT, native bv32).",
        "Problem",
        *sat_lines,
        "  [ sat != spec ]",
    ]) + "\n"

    class_ok = _class_ok_disjunction()
    for variant, fixed_clz in (
        ("consistency-zero", 32),
        ("consistency-15", 15),
        ("consistency-0", 0),
        ("equiv", None),
    ):
        lines = [
            (
                f"// SSBE 3.16 (leading32): multiply-and-table consistency for {variant} (native bv32/bv6)."
                if fixed_clz is not None
                else "// SSBE 3.16 (leading32): prove for every monotone saturated 32-bit word (all 33 classes)\n"
                     "// that v[((s * 0x04BADF0D) >> 26)] equals clz(x) (and -1 for x=0) (UNSAT, native bv32/bv6)."
            ),
            "Problem",
            "  s -> bv32",
            "  idx -> bv6",
            "  [ (s & (s + 1)) = 0 ]",
            f"  [ idx = extract((s * 0x{LZCNT32_MAGIC:08X}) >>> 26, 5, 0) ]",
        ]
        if fixed_clz is not None:
            sat_val = 0 if fixed_clz == 32 else ((1 << (32 - fixed_clz)) - 1)
            lines.append(f"  [ s = 0x{sat_val:08X} ]")
            lines.append(f"  [ {class_ok} ]")
        else:
            lines.append(f"  [ !({class_ok}) ]")
        out[f"leading32-lookup-{variant}.cfr"] = "\n".join(lines) + "\n"

    return out


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} native bv32/bv6 leading32 Clafer files.")


if __name__ == "__main__":
    main()
