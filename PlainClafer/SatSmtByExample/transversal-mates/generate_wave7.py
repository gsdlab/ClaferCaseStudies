"""Generate Clafer models for SSBE 12.3 remaining transversal problems:
- problem.12.3.driver8: order-8 transversal exact-cover mate enumeration (2-MOLS8.txt first square, 70 transversals).
- problem.12.3.three: sequential 3-MOLS search via transversals (MOLS.py --MOLS3) for orders 3 (UNSAT), 4, 5, 7 (3-MOLS7.txt), and 8 (3-MOLS8.txt).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STUDY = ROOT.parent
sys.path.insert(0, str(STUDY))
from harness.problems.latin_mates import transversals  # noqa: E402


def common_transversals(sq1: list[list[int]], sq2: list[list[int]]) -> list[tuple[int, tuple[int, ...]]]:
    n = len(sq1)
    return [(k, cols) for k, cols in transversals(sq1) if len({sq2[r][c] for r, c in enumerate(cols)}) == n]


def exact_cover_model(n: int, cands: list[tuple[int, tuple[int, ...]]], title: str) -> str:
    lines = [
        f"//# OPTIONS --minint=0 --maxint={max(n + 2, 10)}",
        f"// SSBE 12.3: {title}",
        f"// Order {n}, {len(cands)} candidate transversals; select {n} disjoint transversals covering all {n*n} cells.",
        f"{n}..{n} cover",
    ]
    for i, (_, cols) in enumerate(cands):
        lines += [f"  // Columns: {' '.join(map(str, cols))}", f"  t{i}"]
    lines.append("")
    for r in range(n):
        for c in range(n):
            terms = [f"cover.t{i}" for i, (_, cols) in enumerate(cands) if cols[r] == c]
            if not terms:
                lines.append(f"// Cell ({r}, {c}) uncovered by any candidate transversal -> UNSAT")
                lines.append("[ 1 = 0 ]")
            else:
                lines.append(f"[ one ({' ++ '.join(terms)}) ]")
    return "\n".join(lines) + "\n"


def load_3mols_pair(order: int) -> tuple[list[list[int]], list[list[int]], list[list[int]]]:
    import importlib.util
    spec = importlib.util.spec_from_file_location("_mols3_gen", STUDY / "orthogonal-latin/generate_mols3.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    raw = mod.BOOK_3MOLS7 if order == 7 else mod.BOOK_3MOLS8
    squares = []
    for s in raw:
        squares.append([[int(s[r * order + c]) for c in range(order)] for r in range(order)])
    return squares[0], squares[1], squares[2]


def generated() -> dict[str, str]:
    out: dict[str, str] = {}
    # 1. problem.12.3.driver8: order-8 transversal exact cover for published 2-MOLS8 first square (70 transversals)
    inst8 = json.loads((STUDY / "orthogonal-latin/instances.json").read_text())["witnesses"]["8"]
    sq8 = inst8["first"]
    cands8 = transversals(sq8)
    out["driver8-cover.cfr"] = exact_cover_model(
        8, cands8, "Order-8 transversal exact-cover mate search on 2-MOLS8 first square (70 transversals)."
    )

    # 2. problem.12.3.three: sequential 3-MOLS via transversals (MOLS.py --MOLS3)
    # Order 3: sq1=(r+c)%3, sq2=(r+2c)%3 -> 0 common transversals (proves no 3-MOLS(3))
    s3_1 = [[(r + c) % 3 for c in range(3)] for r in range(3)]
    s3_2 = [[(r + 2 * c) % 3 for c in range(3)] for r in range(3)]
    out["seq3-order3-stage2.cfr"] = exact_cover_model(
        3, transversals(s3_1), "Sequential 3-MOLS(3) Stage 2: find mate of Z_3 Latin square."
    )
    # Order 4: Klein-4 sq1=r^c, unique normalized mate s4_2 -> Stage 2 (8 cands) and Stage 3 (4 common cands)
    s4_1 = [[r ^ c for c in range(4)] for r in range(4)]
    gf4_mul2 = [0, 2, 3, 1]
    s4_2 = [[r ^ gf4_mul2[c] for c in range(4)] for r in range(4)]
    out["seq3-order4-stage2.cfr"] = exact_cover_model(
        4, transversals(s4_1), "Sequential 3-MOLS(4) Stage 2: transversal cover of GF(4) first square."
    )
    out["seq3-order4-stage3.cfr"] = exact_cover_model(
        4, common_transversals(s4_1, s4_2), "Sequential 3-MOLS(4) Stage 3: common transversal cover for 3rd square."
    )
    # Order 5: cyclic Z_5 sq1=(r+c)%5, sq2=(r+2c)%5 -> Stage 2 (15 cands) and Stage 3 (common cands)
    s5_1 = [[(r + c) % 5 for c in range(5)] for r in range(5)]
    s5_2 = [[(r + 2 * c) % 5 for c in range(5)] for r in range(5)]
    out["seq3-order5-stage2.cfr"] = exact_cover_model(
        5, transversals(s5_1), "Sequential 3-MOLS(5) Stage 2: transversal cover of Z_5 first square."
    )
    out["seq3-order5-stage3.cfr"] = exact_cover_model(
        5, common_transversals(s5_1, s5_2), "Sequential 3-MOLS(5) Stage 3: common transversal cover for 3rd square."
    )
    # Order 7 & Order 8 from published 3-MOLS7.txt / 3-MOLS8.txt (via mols3_instances.json!)
    for ord_n in (7, 8):
        p1, p2, _ = load_3mols_pair(ord_n)
        ct = common_transversals(p1, p2)
        out[f"seq3-order{ord_n}-stage3.cfr"] = exact_cover_model(
            ord_n, ct, f"Sequential 3-MOLS({ord_n}) Stage 3: common transversal cover of published 3-MOLS{ord_n} pair ({len(ct)} cands)."
        )
    return out


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} Ch. 12.3 transversal models in {ROOT}")
