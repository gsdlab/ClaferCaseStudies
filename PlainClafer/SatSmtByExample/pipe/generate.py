"""Generate Pipe puzzle Clafer models for SSBE 8.3.1 (generation invariant) and 8.3.2 (8x16 solver)."""
from __future__ import annotations

from pathlib import Path

# Exact 8x16 tile types from solve_pipe_puzzle1.py / solve_pipe_puzzle2.py
CELLS_8X16 = [
    ["0", "0", "2b", "3", "2a", "2a", "2a", "3", "3", "2a", "3", "2b", "2b", "2b", "0", "0"],
    ["2b", "2b", "3", "2b", "0", "0", "2b", "3", "3", "3", "3", "3", "4", "2b", "0", "0"],
    ["3", "4", "2b", "0", "0", "0", "3", "2b", "2b", "4", "2b", "3", "4", "2b", "2b", "2b"],
    ["2b", "4", "3", "2a", "3", "3", "3", "2b", "2b", "3", "3", "3", "2a", "2b", "4", "3"],
    ["0", "2b", "3", "2b", "3", "4", "2b", "3", "3", "2b", "3", "3", "3", "0", "2a", "2a"],
    ["0", "0", "2b", "2b", "0", "3", "3", "4", "3", "4", "3", "3", "3", "2b", "3", "3"],
    ["0", "2b", "3", "2b", "0", "3", "3", "4", "3", "4", "4", "3", "0", "3", "4", "3"],
    ["0", "2b", "3", "3", "2a", "3", "2b", "2b", "3", "3", "3", "3", "2a", "3", "3", "2b"],
]

# Angle -> (T, R, B, L) booleans matching solve_pipe_puzzle1.py
ORIENTATIONS = {
    "0": [(0, False, False, False, False)],
    "2a": [
        (0, True, False, True, False),    # ┃
        (90, False, True, False, True),   # ━
    ],
    "2b": [
        (0, False, True, True, False),    # ┏
        (90, False, False, True, True),   # ┓
        (180, True, False, False, True),  # ┛
        (270, True, True, False, False),  # ┗
    ],
    "3": [
        (0, True, True, True, False),     # ┣
        (90, False, True, True, True),    # ┳
        (180, True, False, True, True),   # ┫
        (270, True, True, False, True),   # ┻
    ],
    "4": [(0, True, True, True, True)],   # ╋
}


def render_gen_4x4(force_dangling: bool = False) -> str:
    # Mirrors gen_pipe_puzzle.c post-remove_danglings() invariant on a 4x4 grid:
    # internal horizontal joints h_r_c (between (r,c) and (r,c+1)) and
    # vertical joints v_r_c (between (r,c) and (r+1,c)); border joints are absent.
    # No cell may have degree 1 (no dangling ends).
    H, W = 4, 4
    tag = "dangling-unsat" if force_dangling else "valid"
    lines = [
        f"// SSBE 8.3.1 (gen_pipe_puzzle.c): 4x4 pipe-generation no-dangling invariant ({tag}).",
        "PipeGen",
    ]
    for r in range(H):
        for c in range(W - 1):
            lines.append(f"    h_{r}_{c} ?")
    for r in range(H - 1):
        for c in range(W):
            lines.append(f"    v_{r}_{c} ?")
    # Every cell has degree != 1 (forbid each of the 4 single-joint patterns).
    for r in range(H):
        for c in range(W):
            nbrs = []
            if r > 0:
                nbrs.append(f"v_{r-1}_{c}")
            if c < W - 1:
                nbrs.append(f"h_{r}_{c}")
            if r < H - 1:
                nbrs.append(f"v_{r}_{c}")
            if c > 0:
                nbrs.append(f"h_{r}_{c-1}")
            for i, active in enumerate(nbrs):
                others = [f"!{n}" for j, n in enumerate(nbrs) if j != i]
                cond = " && ".join([active] + others)
                lines.append(f"    [ !({cond}) ]")
    # Non-trivial pipe network: at least one pipe joint exists.
    all_edges = [f"h_{r}_{c}" for r in range(H) for c in range(W - 1)] + [
        f"v_{r}_{c}" for r in range(H - 1) for c in range(W)
    ]
    lines.append(f"    [ {' || '.join(all_edges)} ]")
    if force_dangling:
        # Force cell (0,0) to have degree 1 (contradicts remove_danglings invariant).
        lines.append("    [ h_0_0 && !v_0_0 ]")
    return "\n".join(lines) + "\n"


def render_solve_8x16() -> str:
    H, W = len(CELLS_8X16), len(CELLS_8X16[0])
    lines = [
        "// SSBE 8.3.2 (solve_pipe_puzzle1.py / solve_pipe_puzzle2.py): exact 8x16 pipe puzzle.",
        "// Pure Boolean xor orientation per tile with shared-edge matching; exactly 2 solutions.",
        "Pipe8x16",
    ]
    # Declare xor orientation groups only for tiles with >1 rotation (2a, 2b, 3).
    for r in range(H):
        for c in range(W):
            ty = CELLS_8X16[r][c]
            opts = ORIENTATIONS[ty]
            if len(opts) > 1:
                lines.append(f"    xor c_{r}_{c}")
                for ang, *_ in opts:
                    lines.append(f"        a{ang}")

    def port_expr(r: int, c: int, side: int) -> str:
        # side: 0=T, 1=R, 2=B, 3=L
        ty = CELLS_8X16[r][c]
        opts = ORIENTATIONS[ty]
        if len(opts) == 1:
            return "1 = 1" if opts[0][side + 1] else "1 = 0"
        on = [f"c_{r}_{c}.a{ang}" for ang, t, ri, b, le in opts if (t, ri, b, le)[side]]
        if not on:
            return "1 = 0"
        if len(on) == len(opts):
            return "1 = 1"
        return "(" + " || ".join(on) + ")"

    def simplify_eq(e1: str, e2: str) -> str | None:
        if e1 == e2:
            return None
        if e1 == "1 = 1":
            return e2
        if e2 == "1 = 1":
            return e1
        if e1 == "1 = 0":
            return f"!({e2})"
        if e2 == "1 = 0":
            return f"!({e1})"
        return f"({e1}) <=> ({e2})"

    # Border constraints: no outward port.
    for c in range(W):
        e = simplify_eq(port_expr(0, c, 0), "1 = 0")
        if e:
            lines.append(f"    [ {e} ]")
        e = simplify_eq(port_expr(H - 1, c, 2), "1 = 0")
        if e:
            lines.append(f"    [ {e} ]")
    for r in range(H):
        e = simplify_eq(port_expr(r, 0, 3), "1 = 0")
        if e:
            lines.append(f"    [ {e} ]")
        e = simplify_eq(port_expr(r, W - 1, 1), "1 = 0")
        if e:
            lines.append(f"    [ {e} ]")

    # Adjacent internal edge matching.
    for r in range(H):
        for c in range(W - 1):
            e = simplify_eq(port_expr(r, c, 1), port_expr(r, c + 1, 3))
            if e:
                lines.append(f"    [ {e} ]")
    for r in range(H - 1):
        for c in range(W):
            e = simplify_eq(port_expr(r, c, 2), port_expr(r + 1, c, 0))
            if e:
                lines.append(f"    [ {e} ]")
    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "gen-4x4.cfr": render_gen_4x4(False),
        "gen-4x4-dangling.cfr": render_gen_4x4(True),
        "solve-8x16.cfr": render_solve_8x16(),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
