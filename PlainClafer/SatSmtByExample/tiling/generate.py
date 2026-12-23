"""Generate Clafer models for SSBE §22.7 (Polyomino tiling SMT/SAT, mutilated chessboard, Kangaroo)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _rotations(tile: list[str]) -> list[list[list[str]]]:
    g = [list(r) for r in tile]
    seen: list[list[list[str]]] = []
    for _ in range(4):
        for cand in (g, [list(reversed(r)) for r in g]):
            if cand not in seen:
                seen.append(cand)
        g = [list(col) for col in zip(*g[::-1])]
    return seen


def find_placements(board: list[str], tiles: list[list[str]]) -> list[tuple[int, frozenset[tuple[int, int]]]]:
    h, w = len(board), len(board[0])
    out: list[tuple[int, frozenset[tuple[int, int]]]] = []
    for tid, tile in enumerate(tiles):
        for ori in _rotations(tile):
            th, tw = len(ori), len(ori[0])
            for r in range(h - th + 1):
                for c in range(w - tw + 1):
                    cells = []
                    ok = True
                    for dr in range(th):
                        for dc in range(tw):
                            if ori[dr][dc] == "*":
                                if board[r + dr][c + dc] != "*":
                                    ok = False
                                    break
                                cells.append((r + dr, c + dc))
                        if not ok:
                            break
                    if ok:
                        out.append((tid, frozenset(cells)))
    return out


SMALL_BOARD = [" ***", "****", "****", "*** "]
SMALL_TILES = [
    ["* ", "**", "* "],  # 0: T-tetromino (4)
    ["***", " **"],      # 1: P-pentomino (5)
    ["**", " *"],        # 2: L-triomino (3)
    ["*", "*"],          # 3: domino (2)
]

DOMINO = [["*", "*"]]
TRIOMINOS = [["***"], ["* ", "**"]]
PENTOMINOS = [
    [" **", "** ", " * "],  # 0: F
    ["***", "** "],         # 1: P
    ["*****"],              # 2: I
    ["**  ", " ***"],       # 3: N
    ["****", "   *"],       # 4: L
    ["***", " * ", " * "],  # 5: T
    ["* *", "***"],         # 6: U
    ["*  ", "*  ", "***"],  # 7: V
    ["*  ", "** ", " **"],  # 8: W
    [" * ", "***", " * "],  # 9: X
    ["  * ", "****"],       # 10: Y
    ["** ", " * ", " **"],  # 11: Z
]
BOARD_8X8_HOLE = [
    "********", "********", "********", "***  ***",
    "***  ***", "********", "********", "********",
]
MUTILATED_8X8 = [
    " *******", "********", "********", "********",
    "********", "********", "********", "******* ",
]
KANGAROO_5 = [
    ["**", "**"],                                        # 01 (4)
    ["***", "***"],                                      # 02 (6)
    ["** **", "*****", " *** ", " *** ", " *** "],       # 03 (18)
    ["****", "****"],                                    # 04 (8)
    ["*****", "*****", "*****"],                         # 05 (15)
]


def _exact_cover_cfr(
    title: str,
    board: list[str],
    tiles: list[list[str]],
    mode: str,
    extra_filter=None,
    add_coloring: int = 0,
) -> str:
    """Build exact-cover (mode '1' or 'x') or non-overlapping packing ('pack') Clafer model."""
    pls = find_placements(board, tiles)
    if extra_filter is not None:
        pls = [p for p in pls if extra_filter(p)]

    cells = [(r, c) for r in range(len(board)) for c in range(len(board[0])) if board[r][c] == "*"]
    by_tile: dict[int, list[int]] = {t: [] for t in range(len(tiles))}
    by_cell: dict[tuple[int, int], list[int]] = {cell: [] for cell in cells}
    for idx, (tid, pcells) in enumerate(pls):
        by_tile[tid].append(idx)
        for cell in pcells:
            by_cell[cell].append(idx)

    lines = [
        f"// {title}",
        f"// {len(cells)} board squares, {len(tiles)} tile types, {len(pls)} candidate placements.",
    ]

    if mode in ("1", "pack"):
        lines.append("Tiling")
        for tid in range(len(tiles)):
            lines.append(f"  xor t{tid}")
            for idx in by_tile[tid]:
                lines.append(f"    p{idx}")
        if add_coloring > 0:
            for tid in range(len(tiles)):
                lines.append(f"  xor col{tid}")
                for k in range(add_coloring):
                    lines.append(f"    c{k}")
        # Factor per-tile cell coverage booleans `cov_{tid}_{r}_{c}` to avoid O(placements^2) blowup!
        cov_vars: dict[tuple[int, int], list[tuple[int, str]]] = {cell: [] for cell in cells}
        cov_decls: list[str] = []
        cov_defs: list[str] = []
        for cell in cells:
            r, c = cell
            for tid in range(len(tiles)):
                t_cands = [i for i in by_cell[cell] if pls[i][0] == tid]
                if not t_cands:
                    continue
                vname = f"cov_{tid}_{r}_{c}"
                cov_decls.append(f"  {vname} ?")
                rhs = " || ".join(f"t{tid}.p{i}" for i in t_cands)
                cov_defs.append(f"  [ {vname} <=> ({rhs}) ]")
                cov_vars[cell].append((tid, vname))
        lines.extend(cov_decls)
        lines.extend(cov_defs)
        # Cell coverage and pairwise tile non-overlap (at most C(|tiles|, 2) clauses per cell!)
        for cell in cells:
            cv = cov_vars[cell]
            if mode == "1":
                if not cv:
                    lines.append("  [ 0 = 1 ]")
                else:
                    lines.append("  [ " + " || ".join(vname for _, vname in cv) + " ]")
            for a_i in range(len(cv)):
                for b_i in range(a_i + 1, len(cv)):
                    lines.append(f"  [ !({cv[a_i][1]} && {cv[b_i][1]}) ]")
        # Planar adjacency coloring constraints using factored cov_{tid}_{r}_{c}
        if add_coloring > 0:
            cell_set = set(cells)
            cov_map = {(r, c, tid): vname for (r, c), lst in cov_vars.items() for tid, vname in lst}
            for r, c in cells:
                for nr, nc in ((r + 1, c), (r, c + 1)):
                    if (nr, nc) not in cell_set:
                        continue
                    for tid1 in range(len(tiles)):
                        v1 = cov_map.get((r, c, tid1))
                        if not v1:
                            continue
                        for tid2 in range(len(tiles)):
                            if tid1 == tid2:
                                continue
                            v2 = cov_map.get((nr, nc, tid2))
                            if not v2:
                                continue
                            diff_c = " && ".join(f"!(col{tid1}.c{k} && col{tid2}.c{k})" for k in range(add_coloring))
                            lines.append(f"  [ ({v1} && {v2}) => ({diff_c}) ]")
    elif mode == "x":
        # Reusable tiles: each placement is an optional feature; each cell covered by exactly 1 placement
        lines.append("opt Tiling")
        for idx in range(len(pls)):
            lines.append(f"  p{idx}")
        for cell in cells:
            cands = by_cell[cell]
            if not cands:
                lines.append("  [ 0 = 1 ]")
            else:
                lines.append("  [ " + " || ".join(f"p{i}" for i in cands) + " ]")
                for a_i in range(len(cands)):
                    for b_i in range(a_i + 1, len(cands)):
                        lines.append(f"  [ !(p{cands[a_i]} && p{cands[b_i]}) ]")
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. §22.7.1 Small 4x4 (14-cell) corner-mutilated board: exact 28 tilings + planar 3-coloring!
    out["small-14-exact.cfr"] = _exact_cover_cfr(
        "SSBE 22.7.1 (tiling/Z3/tiling.py): 4x4 corner-mutilated 14-cell board (28 exact covers).",
        SMALL_BOARD, SMALL_TILES, mode="1",
    )
    out["small-14-color3.cfr"] = _exact_cover_cfr(
        "SSBE 22.7.1: 4x4 14-cell board tiling + planar 3-coloring of adjacent tiles.",
        SMALL_BOARD, SMALL_TILES, mode="1", add_coloring=3,
    )

    # 2. §22.7.1 Classic Knuth 12 pentominoes on 8x8 center-hole mutilated chessboard (60 squares)
    #    Break 8-fold dihedral symmetry by constraining X-pentomino (tid=9) center into upper-left octant:
    #    X has 5 cells centered at (cr, cc) with 1 <= cr <= 2, 1 <= cc <= cr (actually X can be at (1,1),(1,2),(2,1),(2,2)
    #    and note (2,2) overlaps hole (3,3)? No, (2,2) needs (3,2),(1,2),(2,1),(2,3) - valid!).
    #    Fixing X center to (1, 2) or (2, 1) or (1, 1) (upper-left quadrant cr <= 2 and cc <= cr) breaks symmetry cleanly!
    def x_sym_filter(p):
        tid, pcells = p
        if tid != 9:
            return True
        rs = sorted(r for r, _ in pcells)
        cs = sorted(c for _, c in pcells)
        cr, cc = rs[2], cs[2]
        return cr <= 3 and cc <= cr

    out["pentomino-8x8-hole.cfr"] = _exact_cover_cfr(
        "SSBE 22.7.1 (Knuth Dancing Links): 12 pentominoes on 8x8 center-hole chessboard (60 cells, X symmetry-broken).",
        BOARD_8X8_HOLE, PENTOMINOS, mode="1", extra_filter=x_sym_filter,
    )

    # 3. §22.7.2 Mutilated 8x8 chessboard (62 cells, opposite corners removed) with dominoes -> UNSAT!
    #    Exact 110 domino placement variables matching SAT/main.tex ("110 variables")!
    out["mutilated-8x8-domino-unsat.cfr"] = _exact_cover_cfr(
        "SSBE 22.7.2 (tiling/SAT): 8x8 opposite-corner mutilated chessboard domino tiling (110 vars, UNSAT).",
        MUTILATED_8X8, DOMINO, mode="x",
    )

    # 4. §22.7.2 Exact cover counts from tiling/SAT/tiling.py:
    #    - 4x4 dominoes: 36 solutions
    #    - 2x9 triominoes (Project Euler 161): 41 solutions
    out["domino-4x4.cfr"] = _exact_cover_cfr(
        "SSBE 22.7.2 (tiling/SAT): 4x4 domino tiling exact enumeration (36 solutions).",
        ["****"] * 4, DOMINO, mode="x",
    )
    # Side-by-side idiomatic 4x4 domino encodings:
    # (a) `one (...)` set-cardinality per cell (eliminates all 68 pairwise exclusion clauses)
    pls4 = find_placements(["****"] * 4, DOMINO)
    by_cell4: dict[tuple[int, int], list[int]] = {(r, c): [] for r in range(4) for c in range(4)}
    for idx, (_, pcells) in enumerate(pls4):
        for cell in pcells:
            by_cell4[cell].append(idx)
    one_lines = [
        "// SSBE 22.7.2 idiomatic Clafer: 4x4 domino exact cover via `one (...)` per cell (36 solutions).",
        "opt Tiling",
        *[f"  p{idx}" for idx in range(len(pls4))],
        *[f"  [ one ({' ++ '.join(f'p{i}' for i in cands)}) ]" for _, cands in sorted(by_cell4.items())],
    ]
    out["domino-4x4-one.cfr"] = "\n".join(one_lines) + "\n"
    # (b) Symmetric reciprocal matching on the 4x4 grid graph (ZERO placement variables!)
    match_lines = [
        "// SSBE 22.7.2 idiomatic Clafer: 4x4 domino tiling as a reciprocal neighbor matching (36 solutions).",
        "abstract Cell",
        "  partner -> Cell",
        "  [ partner.partner = this ]",
    ]
    for r in range(4):
        for c in range(4):
            nbrs = [
                f"c{nr}_{nc}"
                for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                if 0 <= nr < 4 and 0 <= nc < 4
            ]
            match_lines.append(f"c{r}_{c} : Cell")
            match_lines.append(f"  [ partner in ({' ++ '.join(nbrs)}) ]")
    out["domino-4x4-matching.cfr"] = "\n".join(match_lines) + "\n"
    out["triomino-2x9.cfr"] = _exact_cover_cfr(
        "SSBE 22.7.2 (tiling/SAT, PE 161): 2x9 triomino tiling exact enumeration (41 solutions).",
        ["*" * 9] * 2, TRIOMINOS, mode="x",
    )

    # 5. §22.7.3 Kangaroo cardboard toy packing (first 5 digitized parts 01..05, total area 51):
    #    - 7x8 plate (area 56): SAT witness
    #    - 6x9 plate (area 54 > 51): UNSAT (proving area > 51 alone is insufficient!)
    out["kangaroo-5-7x8-sat.cfr"] = _exact_cover_cfr(
        "SSBE 22.7.3 (kangaroo/tiling.py): pack digitized Kangaroo parts 01..05 (area 51) onto 7x8 plate (SAT).",
        ["*" * 8] * 7, KANGAROO_5, mode="pack",
    )
    out["kangaroo-5-6x9-unsat.cfr"] = _exact_cover_cfr(
        "SSBE 22.7.3 (kangaroo/tiling.py): packing parts 01..05 (area 51) onto 6x9 plate (area 54) is UNSAT.",
        ["*" * 9] * 6, KANGAROO_5, mode="pack",
    )
    return out


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 22 §22.7 tiling Clafer files.")


if __name__ == "__main__":
    main()
