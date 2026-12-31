"""Generate Numberlink / Flow Free Clafer models (SSBE 8.8.1 Z3Py and 8.8.2 MaxSAT PCB router)."""
from __future__ import annotations

from pathlib import Path

PUZZLE_7X7 = [
    "   4   ",
    " 3  25 ",
    "   31  ",
    "   5   ",
    "       ",
    "  1    ",
    "2   4  ",
]

# Compact 4x4 2-pair PCB grid where SAT admits a spurious disconnected 2x2 loop
# while MaxSAT maximizing empty cells eliminates the loop (opt empty = 6 vs SAT loop empty = 2).
PUZZLE_SMALL = [
    "1  1",
    "    ",
    "    ",
    "2  2",
]

PUZZLE_10X10 = [
    " 1 5  3  6",
    "         2",
    " 5        ",
    "          ",
    "7         ",
    "    3  2  ",
    " 4  6     ",
    "        8 ",
    "   19 7   ",
    "4      89 ",
]


def _render_grid(puzzle: list[str], allow_empty: bool, optimize_empty: bool, root_name: str, comment: str) -> str:
    H, W = len(puzzle), len(puzzle[0])
    max_color = max(int(ch) for row in puzzle for ch in row if ch != " ")
    lines = [
        f"//# OPTIONS --minint=0 --maxint={max(max_color, H * W)}",
        f"// {comment}",
        root_name,
    ]
    # Shared edge booleans: h_r_c between (r,c)-(r,c+1); v_r_c between (r,c)-(r+1,c)
    for r in range(H):
        for c in range(W - 1):
            lines.append(f"    h_{r}_{c} ?")
    for r in range(H - 1):
        for c in range(W):
            lines.append(f"    v_{r}_{c} ?")

    # Color per cell (1..max_color); for empty-allowed grids, optional Empty marker per blank cell
    for r in range(H):
        for c in range(W):
            ch = puzzle[r][c]
            lines.append(f"    c_{r}_{c} -> integer")
            if ch == " ":
                lines.append(f"        [ this >= 1 && this <= {max_color} ]")
            else:
                lines.append(f"        [ this = {ch} ]")
    if allow_empty:
        lines.append("    abstract EmptyCell")
        for r in range(H):
            for c in range(W):
                if puzzle[r][c] == " ":
                    lines.append(f"    e_{r}_{c} : EmptyCell ?")

    # Degree constraints via exact valid L/R/U/D patterns
    for r in range(H):
        for c in range(W):
            L = f"h_{r}_{c-1}" if c > 0 else None
            R = f"h_{r}_{c}" if c < W - 1 else None
            U = f"v_{r-1}_{c}" if r > 0 else None
            D = f"v_{r}_{c}" if r < H - 1 else None
            present = [p for p in (L, R, U, D) if p is not None]
            ch = puzzle[r][c]
            if ch != " ":
                # Terminal: degree == 1
                ways = []
                for i, p in enumerate(present):
                    lits = [p] + [f"!{q}" for j, q in enumerate(present) if j != i]
                    ways.append("(" + " && ".join(lits) + ")")
                lines.append(f"    [ {' || '.join(ways)} ]")
            else:
                # Non-terminal: degree == 2 (or 0 if allow_empty)
                ways2 = []
                for i in range(len(present)):
                    for j in range(i + 1, len(present)):
                        lits = [present[i], present[j]] + [
                            f"!{q}" for k, q in enumerate(present) if k not in (i, j)
                        ]
                        ways2.append("(" + " && ".join(lits) + ")")
                zero = "(" + " && ".join(f"!{q}" for q in present) + ")"
                if allow_empty:
                    lines.append(f"    [ e_{r}_{c} <=> {zero} ]")
                    lines.append(f"    [ e_{r}_{c} || {' || '.join(ways2)} ]")
                else:
                    lines.append(f"    [ {' || '.join(ways2)} ]")

    # Color equality across active edges
    for r in range(H):
        for c in range(W - 1):
            lines.append(f"    [ h_{r}_{c} => (c_{r}_{c} = c_{r}_{c+1}) ]")
    for r in range(H - 1):
        for c in range(W):
            lines.append(f"    [ v_{r}_{c} => (c_{r}_{c} = c_{r+1}_{c}) ]")

    if optimize_empty:
        lines.append("<< maximize #EmptyCell >>")
    return "\n".join(lines) + "\n"


def render_small_with_spurious_loop() -> str:
    # Demonstrates that pure SAT (degree in {0, 2}) admits a disconnected closed loop in the middle 2x2.
    base = _render_grid(
        PUZZLE_SMALL,
        allow_empty=True,
        optimize_empty=False,
        root_name="PCB",
        comment="SSBE 8.8.2: pure-SAT 4x4 PCB router permits a spurious disconnected 2x2 loop.",
    )
    # Force the interior 2x2 disconnected loop to witness SAT allowing it:
    extra = "    [ h_1_1 && h_2_1 && v_1_1 && v_1_2 && !v_0_1 && !v_0_2 && !v_2_1 && !v_2_2 && !h_1_0 && !h_1_2 && !h_2_0 && !h_2_2 ]\n"
    return base + extra


def render_small_closure(force_loop: bool = False) -> str:
    """Pure relational 4x4 PCB router using #315 inverse/closure/rclosure (no MaxSAT needed)."""
    hdr = (
        "// SSBE 8.8.2: relational transitive-closure 4x4 PCB router rejects a forced 2x2 disconnected loop (UNSAT)."
        if force_loop
        else "// SSBE 8.8.2: relational 4x4 PCB router using inverse/closure/rclosure to forbid disconnected loops (no MaxSAT needed)."
    )
    lines = [
        hdr,
        "abstract Cell",
        "    adj -> Cell 0..2",
        "    [ !(this in adj.dref) ]",
        "    [ this.inverse(adj) = adj.dref ]",
        "c[4][4] : Cell",
        "for r in 0..3",
        "    for col in 0..3",
        "        [ c[r][col].adj.dref in (c[(if r > 0 then r - 1 else 0)..(if r < 3 then r + 1 else 3)][col] ++ c[r][(if col > 0 then col - 1 else 0)..(if col < 3 then col + 1 else 3)]) ]",
        "// Terminals (0,0)-(0,3) and (3,0)-(3,3) have degree 1; interior cells have degree 0 or 2.",
        "[ one c[0][0].adj && one c[0][3].adj && one c[3][0].adj && one c[3][3].adj ]",
        "for r in 0..3",
        "    for col in 0..3",
        "        if !((r = 0 || r = 3) && (col = 0 || col = 3))",
        "            [ no c[r][col].adj || !lone c[r][col].adj ]",
        "// Exact terminal connectivity, pair separation, and zero disconnected loops via closure/rclosure (#315).",
        "[ c[0][3] in c[0][0].closure(adj) ]",
        "[ c[3][3] in c[3][0].closure(adj) ]",
        "[ !(c[3][0] in c[0][0].closure(adj)) ]",
        "[ all x : Cell | some x.adj => x in (c[0][0] ++ c[3][0]).rclosure(adj) ]",
    ]
    if force_loop:
        lines.append("[ c[1][2] in c[1][1].adj && c[2][2] in c[1][2].adj && c[2][1] in c[2][2].adj && c[1][1] in c[2][1].adj ]")
    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "z3-7x7.cfr": _render_grid(
            PUZZLE_7X7, False, False, "Numberlink",
            "SSBE 8.8.1 (numberlink/Z3/numberlink.py): exact 7x7 5-pair Numberlink.",
        ),
        "pcb-small-sat-loop.cfr": render_small_with_spurious_loop(),
        "pcb-small-maxsat.cfr": _render_grid(
            PUZZLE_SMALL, True, True, "PCB",
            "SSBE 8.8.2 (MaxSAT): 4x4 PCB router maximizing #EmptyCell eliminates spurious loops.",
        ),
        "pcb-small-closure.cfr": render_small_closure(False),
        "pcb-small-closure-loop-unsat.cfr": render_small_closure(True),
        "pcb-10x10-sat.cfr": _render_grid(
            PUZZLE_10X10, True, False, "PCB10",
            "SSBE 8.8.2 (numberlink_WBO.py SAT mode): exact 10x10 9-pair PCB routing grid.",
        ),
        "pcb-10x10-maxsat.cfr": _render_grid(
            PUZZLE_10X10, True, True, "PCB10",
            "SSBE 8.8.2 (numberlink_WBO.py MaxSAT mode): exact 10x10 9-pair PCB router maximizing #EmptyCell.",
        ),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
