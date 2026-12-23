"""Generate Clafer models for SSBE §22.2 (regex_SAT popcnt1.cnf & backreference word patterns)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. Exact 5-variable, 11-clause popcnt1.cnf from other/regex_SAT/files/popcnt1.cnf
    clauses = [
        (-2, -5), (-2, -4), (-4, -5), (-2, -3), (-1, -4),
        (-1, -5), (-1, -2), (-1, -3), (-3, -4), (-3, -5),
        (1, 2, 3, 4, 5),
    ]
    cnf_lines = [
        "// SSBE 22.2 (other/regex_SAT/files/popcnt1.cnf): 5-variable 11-clause one-hot CNF (5 models).",
        "opt Problem",
        "  x1\n  x2\n  x3\n  x4\n  x5",
    ]
    for cl in clauses:
        expr = " || ".join((f"x{l}" if l > 0 else f"!x{-l}") for l in cl)
        cnf_lines.append(f"  [ {expr} ]")
    out["popcnt1-cnf.cfr"] = "\n".join(cnf_lines) + "\n"

    # Idiomatic xor-group equivalence check against popcnt1.cnf
    eq_lines = [
        "// SSBE 22.2: prove popcnt1.cnf 11-clause encoding <=> idiomatic Clafer 1..1 group cardinality (UNSAT).",
        "opt Problem",
        "  x1\n  x2\n  x3\n  x4\n  x5",
        "  cnfOk",
        "  oneHot",
    ]
    cnf_conj = " && ".join(
        "(" + " || ".join((f"x{l}" if l > 0 else f"!x{-l}") for l in cl) + ")" for cl in clauses
    )
    oh_disj = " || ".join(
        "(" + " && ".join((f"x{j}" if j == i else f"!x{j}") for j in range(1, 6)) + ")"
        for i in range(1, 6)
    )
    eq_lines.append(f"  [ cnfOk <=> ({cnf_conj}) ]")
    eq_lines.append(f"  [ oneHot <=> ({oh_disj}) ]")
    eq_lines.append("  [ cnfOk xor oneHot ]")
    out["popcnt1-equiv.cfr"] = "\n".join(eq_lines) + "\n"

    # 2. §22.2.3 Backreference pattern ^(.+)\1(.+)$ (repeated non-empty prefix with non-empty tail)
    #    Modeled over 5-character words (e.g., "cocos" = [c,o,c,o,s] with k=2 matches; "apple" = [a,p,p,l,e] does not!).
    #    Alphabet encoded as small integers a=1..z=26.
    prefix_base = (
        "//# OPTIONS --minint=0 --maxint=26\n"
        "// SSBE 22.2.3: non-regular backreference ^(.+)\\1(.+)$ over 5-letter words.\n"
        "// Exists prefix length k in {1, 2} such that w[i] = w[i+k] for 0 <= i < k (with 2*k < 5).\n"
        "Word5\n"
        "  c0 -> integer\n  c1 -> integer\n  c2 -> integer\n  c3 -> integer\n  c4 -> integer\n"
        "  [ c0 >= 1 && c0 <= 26 && c1 >= 1 && c1 <= 26 && c2 >= 1 && c2 <= 26 && c3 >= 1 && c3 <= 26 && c4 >= 1 && c4 <= 26 ]\n"
        "  xor k\n"
        "    k1\n"
        "    k2\n"
        "  [ k.k1 => (c0 = c1) ]\n"
        "  [ k.k2 => (c0 = c2 && c1 = c3) ]\n"
    )
    out["backref-prefix5-base.cfr"] = prefix_base
    # "cocos": c=3, o=15, c=3, o=15, s=19 -> matches with k=2!
    out["backref-prefix5-cocos.cfr"] = (
        "//# OPTIONS --import=backref-prefix5-base.cfr\n"
        "[ Word5.c0 = 3 && Word5.c1 = 15 && Word5.c2 = 3 && Word5.c3 = 15 && Word5.c4 = 19 ]\n"
    )
    # "apple": a=1, p=16, p=16, l=12, e=5 -> neither c0=c1 nor (c0=c2 && c1=c3) -> UNSAT!
    out["backref-prefix5-apple-unsat.cfr"] = (
        "//# OPTIONS --import=backref-prefix5-base.cfr\n"
        "[ Word5.c0 = 1 && Word5.c1 = 16 && Word5.c2 = 16 && Word5.c3 = 12 && Word5.c4 = 5 ]\n"
    )

    # 3. §22.2.3 Triple-repeat suffix backreference ^(.+)(.+)\2\2$ on 7-letter words
    #    (book example: "ratatat" = r + at + at + at -> k=2!)
    suffix3_base = (
        "//# OPTIONS --minint=0 --maxint=26\n"
        "// SSBE 22.2.3: non-regular backreference ^(.+)(.+)\\2\\2$ over 7-letter words.\n"
        "// Exists suffix length k in {1, 2} (with 3*k < 7) repeating 3 times at the end.\n"
        "Word7\n"
        "  c0 -> integer\n  c1 -> integer\n  c2 -> integer\n  c3 -> integer\n"
        "  c4 -> integer\n  c5 -> integer\n  c6 -> integer\n"
        "  [ c0 >= 1 && c0 <= 26 && c1 >= 1 && c1 <= 26 && c2 >= 1 && c2 <= 26 && c3 >= 1 && c3 <= 26 ]\n"
        "  [ c4 >= 1 && c4 <= 26 && c5 >= 1 && c5 <= 26 && c6 >= 1 && c6 <= 26 ]\n"
        "  xor k\n"
        "    k1\n"
        "    k2\n"
        "  [ k.k1 => (c4 = c5 && c5 = c6) ]\n"
        "  [ k.k2 => (c1 = c3 && c3 = c5 && c2 = c4 && c4 = c6) ]\n"
    )
    out["backref-suffix3-base.cfr"] = suffix3_base
    # "ratatat": r=18, a=1, t=20, a=1, t=20, a=1, t=20 -> matches k=2!
    out["backref-suffix3-ratatat.cfr"] = (
        "//# OPTIONS --import=backref-suffix3-base.cfr\n"
        "[ Word7.c0 = 18 && Word7.c1 = 1 && Word7.c2 = 20 && Word7.c3 = 1 && Word7.c4 = 20 && Word7.c5 = 1 && Word7.c6 = 20 ]\n"
    )
    # "coconut": c=3, o=15, c=3, o=15, n=14, u=21, t=20 -> UNSAT!
    out["backref-suffix3-coconut-unsat.cfr"] = (
        "//# OPTIONS --import=backref-suffix3-base.cfr\n"
        "[ Word7.c0 = 3 && Word7.c1 = 15 && Word7.c2 = 3 && Word7.c3 = 15 && Word7.c4 = 14 && Word7.c5 = 21 && Word7.c6 = 20 ]\n"
    )
    return out


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 22 §22.2 regex-SAT/backref Clafer files.")


if __name__ == "__main__":
    main()
