"""Generate pure-Boolean Sudoku models for SSBE 8.1.5 (KLEE 0x3FE bitmask) and 8.1.6 (SAT one-hot)."""
from __future__ import annotations

from itertools import combinations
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


def _cell_decls() -> list[str]:
    lines = ["abstract Cell", "    xor val"]
    for d in range(1, 10):
        lines.append(f"        d{d}")
    lines.append("Board")
    for r in range(9):
        for c in range(9):
            lines.append(f"    c_{r}_{c} : Cell")
    return lines


def _givens() -> list[str]:
    out = []
    for r in range(9):
        for c in range(9):
            ch = INKALA[r * 9 + c]
            if ch != ".":
                out.append(f"    [ c_{r}_{c}.val.d{ch} ]")
    return out


def _units() -> list[list[str]]:
    units = []
    for r in range(9):
        units.append([f"c_{r}_{c}" for c in range(9)])
    for c in range(9):
        units.append([f"c_{r}_{c}" for r in range(9)])
    for br in range(0, 9, 3):
        for bc in range(0, 9, 3):
            units.append([f"c_{br+dr}_{bc+dc}" for dr in range(3) for dc in range(3)])
    return units


def render_klee_bitmask() -> str:
    # Mirrors klee_sudoku_or1.c / klee_sudoku_or2.c:
    # Each cell sets exactly one bit (1 << digit), and the bitwise OR across
    # every row, column, and 3x3 box equals 0x3FE (all 9 digit bits set).
    lines = [
        "// SSBE 8.1.5 (klee_sudoku_or1.c / klee_sudoku_or2.c): 9-bit one-hot mask OR == 0x3FE.",
        *_cell_decls(),
    ]
    for unit in _units():
        for d in range(1, 10):
            disj = " || ".join(f"{cell}.val.d{d}" for cell in unit)
            lines.append(f"    [ {disj} ]")
    lines.extend(_givens())
    return "\n".join(lines) + "\n"


def render_sat_onehot() -> str:
    # Mirrors sudoku_SAT.py: 9x9x9 one-hot vectors with explicit popcnt=1 per digit per unit
    # (at-least-one plus pairwise at-most-one).
    lines = [
        "// SSBE 8.1.6 (sudoku_SAT.py): 9x9x9 one-hot SAT encoding with popcnt=1 per unit.",
        *_cell_decls(),
    ]
    for unit in _units():
        for d in range(1, 10):
            disj = " || ".join(f"{cell}.val.d{d}" for cell in unit)
            lines.append(f"    [ {disj} ]")
            for a, b in combinations(unit, 2):
                lines.append(f"    [ !({a}.val.d{d} && {b}.val.d{d}) ]")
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
