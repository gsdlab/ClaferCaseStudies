"""Generate Eight Queens SAT and dihedral-symmetry-breaking Clafer models (SSBE 8.4.1-8.4.4)."""
from __future__ import annotations

from itertools import combinations
from pathlib import Path


def render_one_hot() -> str:
    # Mirrors popcnt1.cnf (5 variables, 11 clauses) vs Clafer's native xor group.
    lines = [
        "// SSBE 8.4.1 (8queens/popcnt1.cnf): 5-variable make_one_hot CNF vs Clafer xor.",
        "OneHot",
        "    v1 ?",
        "    v2 ?",
        "    v3 ?",
        "    v4 ?",
        "    v5 ?",
        "    // Exact 11 clauses of popcnt1.cnf",
        "    [ !v2 || !v5 ]",
        "    [ !v2 || !v4 ]",
        "    [ !v4 || !v5 ]",
        "    [ !v2 || !v3 ]",
        "    [ !v1 || !v4 ]",
        "    [ !v1 || !v5 ]",
        "    [ !v1 || !v2 ]",
        "    [ !v1 || !v3 ]",
        "    [ !v3 || !v4 ]",
        "    [ !v3 || !v5 ]",
        "    [ v1 || v2 || v3 || v4 || v5 ]",
        "    xor native",
        "        n1",
        "        n2",
        "        n3",
        "        n4",
        "        n5",
        "    [ v1 <=> native.n1 ]",
        "    [ v2 <=> native.n2 ]",
        "    [ v3 <=> native.n3 ]",
        "    [ v4 <=> native.n4 ]",
        "    [ v5 <=> native.n5 ]",
        "    assert [ (v1 && !v2 && !v3 && !v4 && !v5) || (!v1 && v2 && !v3 && !v4 && !v5) || (!v1 && !v2 && v3 && !v4 && !v5) || (!v1 && !v2 && !v3 && v4 && !v5) || (!v1 && !v2 && !v3 && !v4 && v5) ]",
    ]
    return "\n".join(lines) + "\n"


def render_sat_grid() -> str:
    # Mirrors 8queens/8queens.py: 64-cell Boolean board with make_one_hot rows
    # and AtMost1 columns and diagonals.
    N = 8
    lines = [
        "// SSBE 8.4.2 (8queens/8queens.py): 64-cell Boolean SAT board.",
        "Board",
    ]
    for r in range(N):
        lines.append(f"    xor r{r}")
        for c in range(N):
            lines.append(f"        c{c}")
    # Column AtMost1
    for c in range(N):
        for r1, r2 in combinations(range(N), 2):
            lines.append(f"    [ !(r{r1}.c{c} && r{r2}.c{c}) ]")
    # Diagonals AtMost1
    for diff in range(-(N - 1), N):
        cells = [(r, r - diff) for r in range(N) if 0 <= r - diff < N]
        for (r1, c1), (r2, c2) in combinations(cells, 2):
            lines.append(f"    [ !(r{r1}.c{c1} && r{r2}.c{c2}) ]")
    for s in range(0, 2 * N - 1):
        cells = [(r, s - r) for r in range(N) if 0 <= s - r < N]
        for (r1, c1), (r2, c2) in combinations(cells, 2):
            lines.append(f"    [ !(r{r1}.c{c1} && r{r2}.c{c2}) ]")
    return "\n".join(lines) + "\n"


def render_bijection_92() -> str:
    # SSBE 8.4.3: compact pure-Boolean row+column bijection model enumerating all 92 solutions.
    N = 8
    lines = [
        "// SSBE 8.4.3: pure-Boolean 8-queens bijection (row xor + column coverage + diagonal AtMost1).",
        "Queens92",
    ]
    for r in range(N):
        lines.append(f"    xor r{r}")
        for c in range(N):
            lines.append(f"        c{c}")
    # Each column covered at least once (with 8 rows xor => exact bijection!).
    for c in range(N):
        disj = " || ".join(f"r{r}.c{c}" for r in range(N))
        lines.append(f"    [ {disj} ]")
    # Diagonals AtMost1
    for diff in range(-(N - 1), N):
        cells = [(r, r - diff) for r in range(N) if 0 <= r - diff < N]
        for (r1, c1), (r2, c2) in combinations(cells, 2):
            lines.append(f"    [ !(r{r1}.c{c1} && r{r2}.c{c2}) ]")
    for s in range(0, 2 * N - 1):
        cells = [(r, s - r) for r in range(N) if 0 <= s - r < N]
        for (r1, c1), (r2, c2) in combinations(cells, 2):
            lines.append(f"    [ !(r{r1}.c{c1} && r{r2}.c{c2}) ]")
    return "\n".join(lines) + "\n"


def render_fundamental_12() -> str:
    # SSBE 8.4.4: declarative D4 dihedral lexicographic symmetry breaking over queens/book.cfr.
    # Enumerates exactly 12 fundamental solutions (one canonical lex-min per D4 orbit).
    N = 8
    lines = [
        "//# OPTIONS --import=book.cfr",
        "// SSBE 8.4.4: exact D4 dihedral lex-min symmetry breaking (12 fundamental solutions).",
        "// Inverse permutation p[c] = row of queen in column c.",
        "Inv",
    ]
    for c in range(N):
        lines.append(f"    p{c} -> integer")
        lines.append(f"        [ this >= 0 && this <= 7 ]")
    # Channel q[r].column = c <=> Inv.p[c] = r
    for r in range(N):
        for c in range(N):
            lines.append(f"    [ (q{r}.column = {c}) <=> (p{c} = {r}) ]")

    q = [f"q{r}.column" for r in range(N)]
    p = [f"p{c}" for c in range(N)]
    transforms = [
        ("horiz_flip", [f"(7 - {q[r]})" for r in range(N)]),
        ("vert_flip", [q[7 - r] for r in range(N)]),
        ("rot180", [f"(7 - {q[7 - r]})" for r in range(N)]),
        ("transpose", [p[r] for r in range(N)]),
        ("rot90_cw", [f"(7 - {p[r]})" for r in range(N)]),
        ("rot270_cw", [p[7 - r] for r in range(N)]),
        ("anti_diag", [f"(7 - {p[7 - r]})" for r in range(N)]),
    ]
    for name, b in transforms:
        lines.append(f"    // q <=_lex {name}(q)")
        for k in range(N):
            if k == 0:
                lines.append(f"    [ {q[0]} <= {b[0]} ]")
            else:
                eqs = " && ".join(f"({q[j]} = {b[j]})" for j in range(k))
                lines.append(f"    [ ({eqs}) => ({q[k]} <= {b[k]}) ]")
    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "one-hot.cfr": render_one_hot(),
        "sat-grid.cfr": render_sat_grid(),
        "bijection-92.cfr": render_bijection_92(),
        "fundamental-12.cfr": render_fundamental_12(),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
