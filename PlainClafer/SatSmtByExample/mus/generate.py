"""Generate Clafer models for SSBE §22.1 (MUS, MCS, MaxSAT on Knuth TAOCP 7.1.1 CNF)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Exact 16 clauses of other/MUS/1.cnf (variables 1..7 = t, u, v, w, x, y, z)
# Note source discrepancies preserved verbatim from 1.cnf:
#   #3 comment says "u y", CNF is (2, -6) = u | !y
#   #14 comment says "y x", CNF is (2, 5) = u | x
VARS = {1: "t", 2: "u", 3: "v", 4: "w", 5: "x", 6: "y", 7: "z"}
CLAUSES_16 = [
    (1, (-1, -4)),
    (2, (-2, -7)),
    (3, (2, -6)),
    (4, (2, 7)),
    (5, (-6, 7)),
    (6, (1, -5)),
    (7, (1, 7)),
    (8, (-5, 7)),
    (9, (-1, -7)),
    (10, (-3, 6)),
    (11, (3, -4)),
    (12, (3, -6)),
    (13, (-4, -6)),
    (14, (2, 5)),
    (15, (-2, 3)),
    (16, (-3, -5)),
]
# Exact 8 clauses of other/MUS/muser2-output.cnf (indices 2, 4, 5, 6, 9, 10, 14, 15)
MUSER2_IDS = (2, 4, 5, 6, 9, 10, 14, 15)


def _clause_expr(lits: tuple[int, ...]) -> str:
    return " || ".join((VARS[l] if l > 0 else f"!{VARS[-l]}") for l in lits)


def models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. Full 16-clause 1.cnf (UNSAT)
    lines = [
        "// SSBE 22.1 (other/MUS/1.cnf): Knuth TAOCP 7.1.1 16-clause CNF (UNSAT).",
        "opt Assign",
    ]
    lines.extend(f"  {v}" for v in VARS.values())
    for cid, lits in CLAUSES_16:
        lines.append(f"  // clause #{cid}: {lits}")
        lines.append(f"  [ {_clause_expr(lits)} ]")
    out["full-16-unsat.cfr"] = "\n".join(lines) + "\n"

    # 2. MUSer2 8-clause MUS (UNSAT)
    lines = [
        "// SSBE 22.1.1 (muser2-output.cnf): 8-clause MUS extracted by MUSer2/PicoMUS (UNSAT).",
        "opt Assign",
    ]
    lines.extend(f"  {v}" for v in VARS.values())
    for cid, lits in CLAUSES_16:
        if cid in MUSER2_IDS:
            lines.append(f"  // clause #{cid}: {lits}")
            lines.append(f"  [ {_clause_expr(lits)} ]")
    out["muser2-8-unsat.cfr"] = "\n".join(lines) + "\n"

    # 3. Irreducible minimality of MUSer2's 8-clause MUS:
    #    For every single clause k in MUSER2_IDS, dropping ONLY k makes the remaining 7 clauses SAT!
    m_base = [
        "//# OPTIONS --minint=0 --maxint=8",
        "// SSBE 22.1.1: relaxable 8-clause MUSer2 subformula to prove irreducible minimality.",
        "abstract Drop",
        "opt Assign",
    ]
    m_base.extend(f"  {v}" for v in VARS.values())
    for cid, lits in CLAUSES_16:
        if cid in MUSER2_IDS:
            m_base.append(f"  d{cid} : Drop ?")
            m_base.append(f"  [ (no d{cid}) => ({_clause_expr(lits)}) ]")
    out["muser2-relax-base.cfr"] = "\n".join(m_base) + "\n"
    for cid in MUSER2_IDS:
        out[f"muser2-drop-{cid}.cfr"] = (
            f"//# OPTIONS --import=muser2-relax-base.cfr\n"
            f"[ #Drop = 1 && some Assign.d{cid} ]\n"
        )

    # 4. Full 16-clause relaxable base (for PicoMCS + Open-WBO MaxSAT)
    r_base = [
        "//# OPTIONS --minint=0 --maxint=16",
        "// SSBE 22.1: relaxable 16-clause 1.cnf for MaxSAT and MCS extraction.",
        "abstract Drop",
        "opt Assign",
    ]
    r_base.extend(f"  {v}" for v in VARS.values())
    for cid, lits in CLAUSES_16:
        r_base.append(f"  d{cid} : Drop ?")
        r_base.append(f"  [ (no d{cid}) => ({_clause_expr(lits)}) ]")
    out["full-16-relax-base.cfr"] = "\n".join(r_base) + "\n"
    out["maxsat-16-opt.cfr"] = (
        "//# OPTIONS --import=full-16-relax-base.cfr\n"
        "// Open-WBO MaxSAT: minimize dropped clauses (optimum = 1, satisfying 15/16 clauses).\n"
        "<< minimize #Drop >>\n"
    )
    out["mcs-16-drop1.cfr"] = (
        "//# OPTIONS --import=full-16-relax-base.cfr\n"
        "// Single-clause MCSs: dropping exactly 1 clause restores satisfiability.\n"
        "[ #Drop = 1 ]\n"
    )
    # Verify PicoMCS 2-clause MCS {4, 8}: neither #4 alone nor #8 alone suffices, both together do!
    out["mcs-16-drop4-unsat.cfr"] = (
        "//# OPTIONS --import=full-16-relax-base.cfr\n[ #Drop = 1 && some Assign.d4 ]\n"
    )
    out["mcs-16-drop8-unsat.cfr"] = (
        "//# OPTIONS --import=full-16-relax-base.cfr\n[ #Drop = 1 && some Assign.d8 ]\n"
    )
    out["mcs-16-drop48-sat.cfr"] = (
        "//# OPTIONS --import=full-16-relax-base.cfr\n[ #Drop = 2 && some Assign.d4 && some Assign.d8 ]\n"
    )
    return out


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 22 §22.1 MUS Clafer files.")


if __name__ == "__main__":
    main()
