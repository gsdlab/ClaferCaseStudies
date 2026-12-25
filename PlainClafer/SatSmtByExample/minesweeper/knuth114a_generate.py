"""Generate Clafer models for SSBE problem.3.10.knuth-a (TAOCP 7.2.2.2 Ex 114(a), 13 gray cells)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Transcribed directly from minesweeper2.png state (gamma): rows 1..9, cols 21..30 of Knuth's 25x30 board.
# Note: top edge (r=1) and right edge (c=30) are real board borders; bottom (r=9) and left (c=21)
# continue into the rest of the 25x30 board, so ONLY interior clues (r <= 8 and c >= 22) whose entire
# 8-neighborhood lies inside 1..9 x 21..30 are constrained!
GAMMA_ROWS = {
    1: "01?X200000",
    2: "12?X310000",
    3: "2X?4X20000",
    4: "5X??X31000",
    5: "XX??4X2000",
    6: "5X???X3000",
    7: "3X???X3000",
    8: "2X424X3000",
    9: "12X23X3100",
}

GRAY_CELLS = [
    (r, 21 + idx)
    for r in range(1, 10)
    for idx, ch in enumerate(GAMMA_ROWS[r])
    if ch == "?"
]
assert len(GRAY_CELLS) == 13

FIXED_CELLS = {
    (r, 21 + idx): (1 if ch == "X" else 0)
    for r in range(1, 10)
    for idx, ch in enumerate(GAMMA_ROWS[r])
    if ch != "?"
}

INTERIOR_CLUES = [
    (r, 21 + idx, int(ch))
    for r in range(1, 9)  # r <= 8 so r+1 <= 9 is inside shown subgrid
    for idx, ch in enumerate(GAMMA_ROWS[r])
    if ch.isdigit() and (21 + idx) >= 22  # c >= 22 so c-1 >= 21 is inside shown subgrid
]


def _clue_constraint(r: int, c: int, total: int) -> str | None:
    """Return Clafer sum constraint over gray neighbors of (r, c), or None if trivial."""
    fixed_mines = 0
    gray_neighbors = []
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            nr, nc = r + dr, c + dc
            if nr < 1 or nc > 30:  # real top/right board borders
                continue
            assert 1 <= nr <= 9 and 21 <= nc <= 30, f"Clue ({r},{c}) touches outside cell ({nr},{nc})"
            if (nr, nc) in FIXED_CELLS:
                fixed_mines += FIXED_CELLS[(nr, nc)]
            else:
                gray_neighbors.append(f"g_{nr}_{nc}")
    rem = total - fixed_mines
    if not gray_neighbors:
        assert rem == 0, f"Inconsistent fixed clue at ({r},{c})"
        return None
    lhs = " + ".join(f"(#{g})" for g in gray_neighbors)
    return f"  // clue ({r},{c}) = {total} ({fixed_mines} known mines, {rem} among gray neighbors)\n  [ {lhs} = {rem} ]"


def _render_stage(title: str, extra_clues: list[tuple[int, int, int]], extra_constraints: list[str] | None = None) -> str:
    lines = [
        "//# OPTIONS --minint=0 --maxint=8",
        f"// {title}",
        "opt Gray",
    ]
    for r, c in GRAY_CELLS:
        lines.append(f"  g_{r}_{c}")
    for r, c, total in INTERIOR_CLUES + extra_clues:
        # If this is a newly revealed gray cell, it is itself safe (no mine)
        if (r, c) not in FIXED_CELLS:
            lines.append(f"  [ no g_{r}_{c} ]")
        cst = _clue_constraint(r, c, total)
        if cst is not None:
            lines.append(cst)
    for ec in extra_constraints or []:
        lines.append(f"  [ {ec} ]")
    return "\n".join(lines) + "\n"


def models() -> dict[str, str]:
    stage2_clues = [(7, 23, 5), (7, 25, 5)]
    stage3_clues = stage2_clues + [(4, 24, 2), (5, 24, 2)]
    return {
        # Stage 1: state (gamma) alone -> 28 completions; forces (3,23)=0, (7,23)=0, (7,24)=1, (7,25)=0
        "knuth114a-stage1.cfr": _render_stage(
            "SSBE problem.3.10.knuth-a Stage 1: state (gamma) interior clues only (28 completions).",
            [],
        ),
        "knuth114a-stage1-force-check.cfr": _render_stage(
            "SSBE problem.3.10.knuth-a Stage 1 forcing proof: violating any of (3,23)=0, (7,23)=0, (7,24)=1, (7,25)=0 is UNSAT.",
            [],
            ["g_3_23 || g_7_23 || !g_7_24 || g_7_25"],
        ),
        # Stage 2: reveal n[7,23]=5, n[7,25]=5 -> 8 completions; newly forces (4,24)=0, (5,24)=0
        "knuth114a-stage2.cfr": _render_stage(
            "SSBE problem.3.10.knuth-a Stage 2: after revealing n[7,23]=5, n[7,25]=5 (8 completions).",
            stage2_clues,
        ),
        "knuth114a-stage2-force-check.cfr": _render_stage(
            "SSBE problem.3.10.knuth-a Stage 2 forcing proof: violating (4,24)=0 or (5,24)=0 is UNSAT.",
            stage2_clues,
            ["g_4_24 || g_5_24"],
        ),
        # Stage 3: reveal n[4,24]=2, n[5,24]=2 -> unique (1) completion of all 13 gray cells!
        "knuth114a-stage3.cfr": _render_stage(
            "SSBE problem.3.10.knuth-a Stage 3: after revealing n[4,24]=2, n[5,24]=2 (unique completion of all 13 gray cells).",
            stage3_clues,
        ),
    }


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 3 Knuth 114(a) Clafer files.")


if __name__ == "__main__":
    main()
