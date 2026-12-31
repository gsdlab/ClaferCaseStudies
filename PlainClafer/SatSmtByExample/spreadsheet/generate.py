"""Generate Clafer models for SSBE §3.11 (Micro-spreadsheet recalculation, unsat core, DAG stress test)."""
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parent


def build_dag_spreadsheet(width: int = 7, height: int = 8, seed: int = 2026) -> tuple[list[tuple[str, str]], dict[str, int]]:
    """Deterministic 7x8 = 56-cell DAG spreadsheet mirroring math.tex (WIDTH=7, HEIGHT=8, +, -, *).

    Coefficients and dependency depth are bounded so all evaluated values stay exact and modest.
    """
    rng = random.Random(seed)
    names = [f"{'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[r]}{c}" for r in range(height) for c in range(width)]
    # Random topological order (matches math.tex's acyclic DAG + TopologicalSort)
    order = list(names)
    rng.shuffle(order)
    vals: dict[str, int] = {}
    exprs: dict[str, str] = {}
    for pos, cell in enumerate(order):
        # First 16 nodes in topological order (or ~30% leaves) are constants, rest are DAG expressions
        if pos < 16 or rng.random() < 0.2:
            v = rng.randint(1, 20)
            vals[cell] = v
            exprs[cell] = str(v)
        else:
            # Pick 1 to 3 earlier nodes in topological order
            k = rng.randint(1, min(3, pos))
            deps = rng.sample(order[:pos], k)
            # Use + / - freely, and * only with a small constant (1..5) so integers stay tractable
            if len(deps) == 1:
                c = rng.randint(1, 5)
                op = rng.choice(["+", "-", "*"])
                if op == "+":
                    vals[cell] = vals[deps[0]] + c
                    exprs[cell] = f"{deps[0]} + {c}"
                elif op == "-":
                    vals[cell] = vals[deps[0]] - c
                    exprs[cell] = f"{deps[0]} - {c}"
                else:
                    vals[cell] = vals[deps[0]] * c
                    exprs[cell] = f"{deps[0]} * {c}"
            else:
                cur_val = vals[deps[0]]
                parts = [deps[0]]
                for d in deps[1:]:
                    op = rng.choice(["+", "-"])
                    if op == "+":
                        cur_val += vals[d]
                        parts.append(f"+ {d}")
                    else:
                        cur_val -= vals[d]
                        parts.append(f"- {d}")
                vals[cell] = cur_val
                exprs[cell] = " ".join(parts)
    ordered_defs = [(name, exprs[name]) for name in names]
    return ordered_defs, vals


def models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. §3.11.1 test1 (3x4 exact spreadsheet -> unique solution)
    out["test1.cfr"] = (
        "//# OPTIONS --minint=0 --maxint=90000\n"
        "// SSBE 3.11.1 (spreadsheet/test1): exact 3x4 spreadsheet recalculation.\n"
        "Sheet\n"
        "  A0 -> integer\n  A1 -> integer\n  A2 -> integer\n  A3 -> integer\n"
        "  B0 -> integer\n  B1 -> integer\n  B2 -> integer\n  B3 -> integer\n"
        "  C0 -> integer\n  C1 -> integer\n  C2 -> integer\n  C3 -> integer\n"
        "  [ A0 = 1 ]\n"
        "  [ A1 = 0 ]\n"
        "  [ A2 = B0 + B2 ]\n"
        "  [ A3 = A0 * B0 * C0 ]\n"
        "  [ B0 = 123 ]\n"
        "  [ B1 = 10 ]\n"
        "  [ B2 = 12 ]\n"
        "  [ B3 = 11 ]\n"
        "  [ C0 = 667 ]\n"
        "  [ C1 = A0 + B1 ]\n"
        "  [ C2 = (C1 * A0) * 122 ]\n"
        "  [ C3 = A3 + C2 ]\n"
    )

    # 2. §3.11.2 test_circular (UNSAT over integers: C0 = C1 + 123, C1 = C0 * 123 => 122*C0 = -123)
    out["circular-unsat.cfr"] = (
        "//# OPTIONS --minint=-20000 --maxint=20000\n"
        "// SSBE 3.11.2 (spreadsheet/test_circular): unsatisfiable integer cycle (C0, C1).\n"
        "Sheet\n"
        "  A0 -> integer\n  A1 -> integer\n  A2 -> integer\n  A3 -> integer\n"
        "  B0 -> integer\n  B1 -> integer\n  B2 -> integer\n  B3 -> integer\n"
        "  C0 -> integer\n  C1 -> integer\n  C2 -> integer\n  C3 -> integer\n"
        "  [ A0 = 1 ]\n"
        "  [ A1 = 0 ]\n"
        "  [ A2 = B0 + B2 ]\n"
        "  [ A3 = A0 * B0 ]\n"
        "  [ B0 = 123 ]\n"
        "  [ B1 = 10 ]\n"
        "  [ B2 = 12 ]\n"
        "  [ B3 = 11 ]\n"
        "  [ C0 = C1 + 123 ]\n"
        "  [ C1 = C0 * 123 ]\n"
        "  [ C2 = A0 * 122 ]\n"
        "  [ C3 = A3 + C2 ]\n"
    )

    # 3. §3.11.2 Declarative MaxSMT / minimal-relaxation unsat-core diagnosis of test_circular:
    # Each formula cell can be dropped (`drop_<cell> ?`); minimizing #dropped isolates {C0} or {C1} (size 1),
    # and forcing both C0 and C1 active proves no other subset of cells causes UNSAT!
    cell_eqs = [
        ("A0", "A0 = 1"),
        ("A1", "A1 = 0"),
        ("A2", "A2 = B0 + B2"),
        ("A3", "A3 = A0 * B0"),
        ("B0", "B0 = 123"),
        ("B1", "B1 = 10"),
        ("B2", "B2 = 12"),
        ("B3", "B3 = 11"),
        ("C0", "C0 = C1 + 123"),
        ("C1", "C1 = C0 * 123"),
        ("C2", "C2 = A0 * 122"),
        ("C3", "C3 = A3 + C2"),
    ]
    diag_base = [
        "//# OPTIONS --minint=-500 --maxint=500",
        "// SSBE 3.11.2: declarative minimal-conflict diagnosis of test_circular.",
        "abstract DropCell",
        "Sheet",
        "  A0 -> integer\n  A1 -> integer\n  A2 -> integer\n  A3 -> integer",
        "  B0 -> integer\n  B1 -> integer\n  B2 -> integer\n  B3 -> integer",
        "  C0 -> integer\n  C1 -> integer\n  C2 -> integer\n  C3 -> integer",
    ]
    for cname, eq in cell_eqs:
        diag_base.append(f"  drop_{cname} : DropCell ?")
        diag_base.append(f"  [ (no drop_{cname}) => ({eq}) ]")
    out["circular-diag-base.cfr"] = "\n".join(diag_base) + "\n"
    out["circular-diag-one.cfr"] = (
        "//# OPTIONS --import=circular-diag-base.cfr\n"
        "// Drop exactly one cell to restore satisfiability: must drop either C0 or C1.\n"
        "[ #DropCell = 1 ]\n"
    )
    out["circular-diag-keep-c0c1-unsat.cfr"] = (
        "//# OPTIONS --import=circular-diag-base.cfr\n"
        "// Keeping both C0 and C1 active stays UNSAT even if all 10 other cells are dropped!\n"
        "[ no Sheet.drop_C0 && no Sheet.drop_C1 ]\n"
    )

    # 4. §3.11.2 Bonus: test_circular over exact reals (Z3) HAS a unique rational solution!
    out["circular-real.cfr"] = (
        "// SSBE 3.11.2 real-domain insight: test_circular is UNSAT over Z but uniquely SAT over R\n"
        "// with C0 = -123/122 and C1 = -15129/122.\n"
        "Sheet\n"
        "  A0 -> real\n  A1 -> real\n  A2 -> real\n  A3 -> real\n"
        "  B0 -> real\n  B1 -> real\n  B2 -> real\n  B3 -> real\n"
        "  C0 -> real\n  C1 -> real\n  C2 -> real\n  C3 -> real\n"
        "  [ A0 = 1.0 && A1 = 0.0 && A2 = B0 + B2 && A3 = A0 * B0 ]\n"
        "  [ B0 = 123.0 && B1 = 10.0 && B2 = 12.0 && B3 = 11.0 ]\n"
        "  [ C0 = C1 + 123.0 && C1 = C0 * 123.0 && C2 = A0 * 122.0 && C3 = A3 + C2 ]\n"
    )

    # 5. §3.11.2 test_circular2 (SAT circular dependency: C0 = C1 + 123, C1 = C0 - 123)
    out["circular2-base.cfr"] = (
        "//# OPTIONS --minint=-500 --maxint=500\n"
        "// SSBE 3.11.2 (spreadsheet/test_circular2): consistent circular dependency C0 - C1 = 123.\n"
        "Sheet\n"
        "  A0 -> integer\n  A1 -> integer\n  A2 -> integer\n  A3 -> integer\n"
        "  B0 -> integer\n  B1 -> integer\n  B2 -> integer\n  B3 -> integer\n"
        "  C0 -> integer\n  C1 -> integer\n  C2 -> integer\n  C3 -> integer\n"
        "  [ A0 = 1 && A1 = 0 && A2 = B0 + B2 && A3 = A0 * B0 ]\n"
        "  [ B0 = 123 && B1 = 10 && B2 = 12 && B3 = 11 ]\n"
        "  [ C0 = C1 + 123 && C1 = C0 - 123 && C2 = A0 * 122 && C3 = A3 + C2 ]\n"
    )
    out["circular2-res1.cfr"] = "//# OPTIONS --import=circular2-base.cfr\n[ Sheet.C0 = 0 ]\n"
    out["circular2-res2.cfr"] = "//# OPTIONS --import=circular2-base.cfr\n[ Sheet.C0 = -1 ]\n"

    # 6. §3.11.3 Stress test: 7x8 = 56-cell DAG spreadsheet matching math.tex geometry
    defs, vals = build_dag_spreadsheet(7, 8, seed=2026)
    lo, hi = min(vals.values()), max(vals.values())
    bound = max(abs(lo), abs(hi)) + 100
    dag_lines = [
        f"//# OPTIONS --minint={-bound} --maxint={bound}",
        "// SSBE 3.11.3 (spreadsheet/math.tex): 7x8 = 56-cell acyclic DAG spreadsheet stress test.",
        "Sheet",
    ]
    for name, _ in defs:
        dag_lines.append(f"  {name} -> integer")
    for name, expr in defs:
        dag_lines.append(f"  [ {name} = {expr} ]")
    out["dag-56.cfr"] = "\n".join(dag_lines) + "\n"
    return out


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 3 §3.11 spreadsheet Clafer files.")


if __name__ == "__main__":
    main()
