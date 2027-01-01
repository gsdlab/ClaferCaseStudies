"""Generate pure-Boolean Sudoku models for SSBE 8.1.5 (KLEE 0x3FE bitmask) and 8.1.6 (SAT one-hot)."""
from __future__ import annotations

from pathlib import Path

INKALA = (
    "..53....."
    "8......2."
    ".7..1.5.."
    "4....53.."
    ".1..7...6"
    "..32...8."
    ".6.5....9"
    "..4....3."
    ".....97.."
)


def _header(comment: str) -> list[str]:
    return [
        "//# OPTIONS --import=../lib/graph.cfr",
        f"// {comment}",
        "abstract Cell",
        "    xor val",
        "        d[9]",
        "Board : Grid<9, 9, Cell>",
    ]


def _givens() -> list[str]:
    out = []
    for r in range(9):
        row_clues = [f"c[{r}][{c}].val.d[{int(INKALA[r * 9 + c]) - 1}]" for c in range(9) if INKALA[r * 9 + c] != "."]
        if row_clues:
            out.append("    [ " + " && ".join(row_clues) + " ]")
    return out


def render_klee_bitmask() -> str:
    # Mirrors klee_sudoku_or1.c / klee_sudoku_or2.c:
    # Each cell sets exactly one bit (1 << digit), and the bitwise OR across
    # every row, column, and 3x3 box equals 0x3FE (all 9 digit bits set).
    lines = _header("SSBE 8.1.5 (klee_sudoku_or1.c / klee_sudoku_or2.c): 9-bit one-hot mask OR == 0x3FE.")
    lines += [
        "    for d in 0..8",
        "        for i in 0..8",
        "            [ some c[i][*].val.d[d] ]",
        "            [ some c[*][i].val.d[d] ]",
        "        for br in 0..2",
        "            for bc in 0..2",
        "                [ some c[(3 * br)..(3 * br + 2)][(3 * bc)..(3 * bc + 2)].val.d[d] ]",
    ]
    lines.extend(_givens())
    return "\n".join(lines) + "\n"


def render_sat_onehot() -> str:
    # Mirrors sudoku_SAT.py: 9x9x9 one-hot SAT encoding with popcnt=1 per digit per unit,
    # lowered linearly across Choco-solver, Z3, and Alloy via disjoint sibling-set cardinality (#297).
    lines = _header("SSBE 8.1.6 (sudoku_SAT.py): 9x9x9 one-hot SAT encoding with popcnt=1 per unit.")
    lines += [
        "    for d in 0..8",
        "        for i in 0..8",
        "            [ one c[i][*].val.d[d] ]",
        "            [ one c[*][i].val.d[d] ]",
        "        for br in 0..2",
        "            for bc in 0..2",
        "                [ one c[(3 * br)..(3 * br + 2)][(3 * bc)..(3 * bc + 2)].val.d[d] ]",
    ]
    lines.extend(_givens())
    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "klee-bitmask.cfr": render_klee_bitmask(),
        "sat-onehot.cfr": render_sat_onehot(),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
