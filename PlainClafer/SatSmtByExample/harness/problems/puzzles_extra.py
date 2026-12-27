"""Independent oracles, strict decoders, and workload checker for Chapter 8 puzzles."""
from __future__ import annotations

import importlib.util
import itertools
from pathlib import Path

from harness.common import named, require


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Independent Reference Oracles & Validators
# ---------------------------------------------------------------------------

INKALA_GIVENS = {
    (0, 2): 5, (0, 3): 3, (1, 0): 8, (1, 7): 2, (2, 1): 7, (2, 4): 1, (2, 6): 5,
    (3, 0): 4, (3, 5): 5, (3, 6): 3, (4, 1): 1, (4, 4): 7, (4, 8): 6,
    (5, 2): 3, (5, 3): 2, (5, 7): 8, (6, 1): 6, (6, 3): 5, (6, 8): 9,
    (7, 2): 4, (7, 7): 3, (8, 5): 9, (8, 6): 7,
}

ARRAY_SOURCE_GIVENS = {
    k: v for k, v in INKALA_GIVENS.items() if k != (8, 5)
} | {(8, 4): 9}

INKALA_UNIQUE = (
    (1, 4, 5, 3, 2, 7, 6, 9, 8),
    (8, 3, 9, 6, 5, 4, 1, 2, 7),
    (6, 7, 2, 9, 1, 8, 5, 4, 3),
    (4, 9, 6, 1, 8, 5, 3, 7, 2),
    (2, 1, 8, 4, 7, 3, 9, 5, 6),
    (7, 5, 3, 2, 9, 6, 4, 8, 1),
    (3, 6, 7, 5, 4, 2, 8, 1, 9),
    (9, 8, 4, 7, 6, 1, 2, 3, 5),
    (5, 2, 1, 8, 3, 9, 7, 6, 4),
)

GT_INEQS = [
    ((0, 0), ">", (0, 1)), ((1, 0), ">", (1, 1)), ((2, 0), "<", (2, 1)),
    ((0, 1), "<", (0, 2)), ((0, 2), "<", (1, 2)),
    ((0, 4), ">", (1, 4)), ((1, 3), ">", (2, 3)), ((1, 4), ">", (2, 4)), ((1, 5), ">", (2, 5)),
    ((0, 6), ">", (0, 7)), ((0, 7), "<", (0, 8)), ((0, 6), "<", (1, 6)), ((1, 7), "<", (1, 8)),
    ((1, 6), ">", (2, 6)), ((1, 7), ">", (2, 7)), ((1, 8), ">", (2, 8)),
    ((3, 0), "<", (4, 0)), ((4, 0), "<", (5, 0)), ((4, 1), "<", (4, 2)),
    ((4, 1), ">", (5, 1)), ((4, 2), "<", (5, 2)),
    ((3, 4), ">", (4, 4)), ((3, 4), "<", (3, 5)), ((4, 3), "<", (4, 4)), ((4, 3), "<", (5, 3)),
    ((3, 6), ">", (3, 7)), ((3, 7), ">", (3, 8)), ((3, 6), ">", (4, 6)),
    ((4, 6), "<", (4, 7)), ((4, 7), "<", (4, 8)), ((5, 7), "<", (5, 8)),
    ((6, 0), ">", (6, 1)), ((6, 1), "<", (6, 2)), ((6, 1), ">", (7, 1)),
    ((7, 0), "<", (7, 1)), ((7, 0), ">", (8, 0)), ((7, 2), ">", (8, 2)),
    ((6, 3), ">", (6, 4)), ((6, 4), ">", (6, 5)), ((7, 3), ">", (7, 4)),
    ((7, 4), "<", (7, 5)), ((8, 3), ">", (8, 4)), ((8, 4), "<", (8, 5)), ((7, 4), ">", (8, 4)),
    ((6, 7), ">", (6, 8)), ((6, 7), ">", (7, 7)), ((7, 7), ">", (8, 7)), ((8, 7), ">", (8, 8)),
]

KILLER_CAGES = [
    ([(0, 0), (1, 0)], 13), ([(0, 1), (1, 1)], 5), ([(0, 2), (0, 3), (0, 4), (0, 5)], 14),
    ([(0, 6), (1, 6)], 15), ([(0, 7), (0, 8), (1, 7), (1, 8), (2, 7), (2, 8), (3, 7)], 34),
    ([(1, 2), (2, 2), (2, 3)], 16), ([(1, 3), (1, 4)], 10), ([(1, 5), (2, 4), (2, 5)], 17),
    ([(2, 6), (3, 5), (3, 6), (4, 5), (4, 6)], 28), ([(3, 2), (3, 3)], 7), ([(3, 4), (4, 4), (5, 4)], 16),
    ([(3, 8), (4, 7), (4, 8)], 11), ([(4, 0), (4, 1), (5, 0)], 11), ([(4, 2), (4, 3), (5, 2), (5, 3), (6, 2)], 25),
    ([(5, 1), (6, 0), (6, 1), (7, 0), (7, 1), (8, 0), (8, 1)], 40), ([(5, 5), (5, 6)], 13), ([(5, 7), (6, 7)], 7),
    ([(5, 8), (6, 8)], 16), ([(6, 3), (6, 4), (7, 3)], 22), ([(6, 5), (6, 6), (7, 6)], 6),
    ([(7, 2), (8, 2)], 11), ([(7, 4), (7, 5)], 8), ([(7, 7), (8, 7)], 10),
    ([(7, 8), (8, 8)], 12), ([(8, 3), (8, 4), (8, 5), (8, 6)], 17),
]

KILLER_UNIQUE = (
    (5, 3, 4, 7, 1, 2, 8, 9, 6),
    (8, 2, 1, 4, 6, 9, 7, 5, 3),
    (9, 6, 7, 8, 3, 5, 4, 2, 1),
    (2, 4, 6, 1, 9, 7, 3, 8, 5),
    (7, 1, 9, 3, 5, 8, 6, 4, 2),
    (3, 8, 5, 6, 2, 4, 9, 1, 7),
    (4, 7, 2, 5, 8, 3, 1, 6, 9),
    (6, 5, 8, 9, 7, 1, 2, 3, 4),
    (1, 9, 3, 2, 4, 6, 5, 7, 8),
)

ZEBRA_CATS = (
    ("Yellow", "Blue", "Red", "Ivory", "Green"),
    ("Norwegian", "Ukrainian", "Englishman", "Spaniard", "Japanese"),
    ("Water", "Tea", "Milk", "OrangeJuice", "Coffee"),
    ("Kools", "Chesterfield", "OldGold", "LuckyStrike", "Parliament"),
    ("Fox", "Horse", "Snails", "Dog", "ZebraPet"),
)

ZEBRA_UNIQUE = {
    "Yellow": 1, "Blue": 2, "Red": 3, "Ivory": 4, "Green": 5,
    "Norwegian": 1, "Ukrainian": 2, "Englishman": 3, "Spaniard": 4, "Japanese": 5,
    "Water": 1, "Tea": 2, "Milk": 3, "OrangeJuice": 4, "Coffee": 5,
    "Kools": 1, "Chesterfield": 2, "OldGold": 3, "LuckyStrike": 4, "Parliament": 5,
    "Fox": 1, "Horse": 2, "Snails": 3, "Dog": 4, "ZebraPet": 5,
}


def verify_sudoku_grid(grid: tuple[tuple[int, ...], ...]) -> None:
    require(len(grid) == 9 and all(len(r) == 9 for r in grid), "Sudoku grid must be 9x9")
    digits = set(range(1, 10))
    for r in range(9):
        require(set(grid[r]) == digits, f"Row {r} invalid: {grid[r]}")
    for c in range(9):
        col = {grid[r][c] for r in range(9)}
        require(col == digits, f"Column {c} invalid")
    for br in range(0, 9, 3):
        for bc in range(0, 9, 3):
            box = {grid[br + dr][bc + dc] for dr in range(3) for dc in range(3)}
            require(box == digits, f"Box ({br},{bc}) invalid")


def verify_zebra(assign: dict[str, int], check_clue15: bool = True) -> None:
    for cat in ZEBRA_CATS:
        vals = [assign[k] for k in cat]
        require(set(vals) == {1, 2, 3, 4, 5}, f"Zebra category {cat} not bijection: {vals}")
    require(assign["Englishman"] == assign["Red"], "Clue 2 violated")
    require(assign["Spaniard"] == assign["Dog"], "Clue 3 violated")
    require(assign["Coffee"] == assign["Green"], "Clue 4 violated")
    require(assign["Ukrainian"] == assign["Tea"], "Clue 5 violated")
    require(assign["Green"] == assign["Ivory"] + 1, "Clue 6 violated")
    require(assign["OldGold"] == assign["Snails"], "Clue 7 violated")
    require(assign["Kools"] == assign["Yellow"], "Clue 8 violated")
    require(assign["Milk"] == 3, "Clue 9 violated")
    require(assign["Norwegian"] == 1, "Clue 10 violated")
    require(abs(assign["Chesterfield"] - assign["Fox"]) == 1, "Clue 11 violated")
    require(abs(assign["Kools"] - assign["Horse"]) == 1, "Clue 12 violated")
    require(assign["LuckyStrike"] == assign["OrangeJuice"], "Clue 13 violated")
    require(assign["Japanese"] == assign["Parliament"], "Clue 14 violated")
    if check_clue15:
        require(abs(assign["Norwegian"] - assign["Blue"]) == 1, "Clue 15 violated")


def queens_all_92() -> set[tuple[int, ...]]:
    out = set()
    for p in itertools.permutations(range(8)):
        if len({r + c for r, c in enumerate(p)}) == 8 and len({r - c for r, c in enumerate(p)}) == 8:
            out.add(p)
    return out


def queens_d4_orbit(q: tuple[int, ...]) -> set[tuple[int, ...]]:
    n = len(q)
    inv = [0] * n
    for r, c in enumerate(q):
        inv[c] = r
    p = tuple(inv)
    return {
        q,
        tuple(n - 1 - q[r] for r in range(n)),
        tuple(q[n - 1 - r] for r in range(n)),
        tuple(n - 1 - q[n - 1 - r] for r in range(n)),
        p,
        tuple(n - 1 - p[r] for r in range(n)),
        tuple(p[n - 1 - r] for r in range(n)),
        tuple(n - 1 - p[n - 1 - r] for r in range(n)),
    }


def queens_fundamental_12() -> set[tuple[int, ...]]:
    return {min(queens_d4_orbit(q)) for q in queens_all_92()}


def mk85_tree1_solutions(target: int, mod: int | None) -> set[tuple[str, ...]]:
    op_names = ("add", "sub", "mul")
    out = set()
    for ops in itertools.product(range(3), repeat=6):
        val = 7
        for idx, lhs in enumerate((6, 5, 4, 3, 2, 1)):
            op = ops[idx]
            if op == 0:
                val = lhs + val
            elif op == 1:
                val = lhs - val
            else:
                val = lhs * val
            if mod is not None:
                val %= mod
        if val == target:
            out.add(tuple(op_names[o] for o in ops))
    return out


def verify_numberlink(puzzle: list[str], colors: list[list[int]], h_edges: set[tuple[int, int]],
                      v_edges: set[tuple[int, int]], allow_empty: bool) -> int:
    H, W = len(puzzle), len(puzzle[0])
    empty_count = 0
    adj: dict[tuple[int, int], list[tuple[int, int]]] = {(r, c): [] for r in range(H) for c in range(W)}
    for r, c in h_edges:
        require(0 <= r < H and 0 <= c < W - 1, f"Bad horizontal edge {(r, c)}")
        require(colors[r][c] == colors[r][c + 1], f"Color mismatch on h_({r},{c})")
        adj[(r, c)].append((r, c + 1))
        adj[(r, c + 1)].append((r, c))
    for r, c in v_edges:
        require(0 <= r < H - 1 and 0 <= c < W, f"Bad vertical edge {(r, c)}")
        require(colors[r][c] == colors[r + 1][c], f"Color mismatch on v_({r},{c})")
        adj[(r, c)].append((r + 1, c))
        adj[(r + 1, c)].append((r, c))
    for r in range(H):
        for c in range(W):
            deg = len(adj[(r, c)])
            ch = puzzle[r][c]
            if ch != " ":
                require(colors[r][c] == int(ch), f"Terminal ({r},{c}) color mismatch")
                require(deg == 1, f"Terminal ({r},{c}) degree {deg} != 1")
            else:
                if deg == 0:
                    require(allow_empty, f"Empty cell ({r},{c}) forbidden")
                    empty_count += 1
                else:
                    require(deg == 2, f"Non-terminal ({r},{c}) degree {deg} not in {{0,2}}")
    # Also verify every terminal pair is actually connected in the same path component!
    terminals: dict[int, list[tuple[int, int]]] = {}
    for r in range(H):
        for c in range(W):
            if puzzle[r][c] != " ":
                terminals.setdefault(int(puzzle[r][c]), []).append((r, c))
    for num, pts in terminals.items():
        require(len(pts) == 2, f"Expected 2 terminals for {num}")
        start, goal = pts
        seen = {start}
        stack = [start]
        while stack:
            u = stack.pop()
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        require(goal in seen, f"Terminal pair {num} disconnected!")
    return empty_count


# ---------------------------------------------------------------------------
# Strict Decoders
# ---------------------------------------------------------------------------

def _root_elems(inst: dict, name: str) -> dict:
    roots = named(inst.get("elements", []))
    require(name in roots, f"Missing root clafer {name}")
    return named(roots[name].get("elements", []))


def _plain_bit(elems: dict, name: str) -> bool:
    if name not in elems:
        return False
    node = elems[name]
    require("value" not in node and not node.get("elements"), f"Bit {name} must be plain presence")
    return True


def _int_val(elems: dict, name: str) -> int:
    require(name in elems, f"Missing integer {name}")
    node = elems[name]
    require(type(node.get("value")) is int and not node.get("elements"), f"Invalid integer {name}")
    return node["value"]


def _xor_choice(elems: dict, group: str) -> str:
    require(group in elems, f"Missing xor group {group}")
    ch = named(elems[group].get("elements", []))
    require(len(ch) == 1, f"xor group {group} must have 1 choice, got {list(ch)}")
    return next(iter(ch))


def decode_sudoku_grid(inst: dict) -> tuple[tuple[int, ...], ...]:
    roots = named(inst.get("elements", []))
    rows = []
    for r in range(9):
        require(f"r_{r}" in roots, f"Missing row r_{r}")
        re = named(roots[f"r_{r}"].get("elements", []))
        rows.append(tuple(_int_val(re, f"c_{c}") for c in range(9)))
    grid = tuple(rows)
    verify_sudoku_grid(grid)
    return grid


def decode_sudoku_bool(inst: dict) -> tuple[tuple[int, ...], ...]:
    e = _root_elems(inst, "Board")
    rows = []
    for r in range(9):
        row = []
        for c in range(9):
            key = f"c_{r}_{c}"
            require(key in e, f"Missing cell {key}")
            ce = named(e[key].get("elements", []))
            ch = _xor_choice(ce, "val")
            require(ch.startswith("d_") and ch[2:].isdigit(), f"Bad digit choice {ch}")
            row.append(int(ch[2:]) + 1)
        rows.append(tuple(row))
    grid = tuple(rows)
    verify_sudoku_grid(grid)
    return grid


def decode_zebra_int(inst: dict, root_name: str = "Zebra") -> dict[str, int]:
    e = _root_elems(inst, root_name)
    out = {}
    for cat in ZEBRA_CATS:
        for k in cat:
            out[k] = _int_val(e, k)
    return out


def decode_zebra_houses(inst: dict) -> dict[str, int]:
    e = _root_elems(inst, "Street")
    out: dict[str, int] = {}
    for idx in range(1, 6):
        hk = f"h{idx}"
        require(hk in e, f"Missing house {hk}")
        he = named(e[hk].get("elements", []))
        for grp in ("color", "nation", "drink", "smoke", "pet"):
            ch = _xor_choice(he, grp)
            require(ch not in out, f"Duplicate attribute {ch}")
            out[ch] = idx
    return out


def decode_zebra_onehot(inst: dict) -> dict[str, int]:
    e = _root_elems(inst, "ZebraSAT")
    out: dict[str, int] = {}
    for cat in ZEBRA_CATS:
        for k in cat:
            require(k in e, f"Missing zebra attribute {k}")
            ke = named(e[k].get("elements", []))
            ch = _xor_choice(ke, "pos")
            require(ch.startswith("p") and ch[1:].isdigit(), f"Bad pos {ch}")
            out[k] = int(ch[1:])
    return out


def decode_queens_bool(inst: dict, root_name: str) -> tuple[int, ...]:
    e = _root_elems(inst, root_name)
    cols = []
    for r in range(8):
        ch = _xor_choice(e, f"r_{r}")
        require(ch.startswith("c_") and ch[2:].isdigit(), f"Bad queen col {ch}")
        cols.append(int(ch[2:]))
    q = tuple(cols)
    require(len(set(q)) == 8, f"Queens share column: {q}")
    require(len({r + c for r, c in enumerate(q)}) == 8, f"Queens share main diag: {q}")
    require(len({r - c for r, c in enumerate(q)}) == 8, f"Queens share anti diag: {q}")
    return q


def decode_queens_int(inst: dict) -> tuple[int, ...]:
    roots = named(inst.get("elements", []))
    cols = []
    for r in range(8):
        require(f"q_{r}" in roots, f"Missing q_{r}")
        qe = named(roots[f"q_{r}"].get("elements", []))
        require(_int_val(qe, "row") == r, f"Row mismatch for q_{r}")
        cols.append(_int_val(qe, "column"))
    q = tuple(cols)
    require(len(set(q)) == 8, f"Queens share column: {q}")
    require(len({r + c for r, c in enumerate(q)}) == 8, f"Queens share main diag: {q}")
    require(len({r - c for r, c in enumerate(q)}) == 8, f"Queens share anti diag: {q}")
    return q


def decode_rubik_moves(inst: dict, root_name: str, turns: int) -> tuple[str, ...]:
    e = _root_elems(inst, root_name)
    return tuple(_xor_choice(e, f"m{t}") for t in range(turns))


def decode_rubik_temporal_moves(trace: dict, root_name: str, turns: int) -> tuple[str, ...]:
    states = trace.get("states")
    require(isinstance(states, list) and len(states) > turns, f"Trace too short: {len(states) if isinstance(states, list) else states}")
    moves = []
    for t in range(turns):
        e = _root_elems(states[t], root_name)
        mv = _xor_choice(e, "move")
        require(mv != "DONE", f"Unexpected DONE at step {t}")
        moves.append(mv)
    e_end = _root_elems(states[turns], root_name)
    require(_xor_choice(e_end, "move") == "DONE", f"Expected DONE at step {turns}")
    return tuple(moves)


def decode_numberlink(inst: dict, root_name: str, puzzle: list[str], allow_empty: bool) -> tuple[list[list[int]], set[tuple[int, int]], set[tuple[int, int]], int]:
    H, W = len(puzzle), len(puzzle[0])
    e = _root_elems(inst, root_name)
    colors = [[_int_val(e, f"c_{r}_{c}") for c in range(W)] for r in range(H)]
    h_edges = {(r, c) for r in range(H) for c in range(W - 1) if _plain_bit(e, f"h_{r}_{c}")}
    v_edges = {(r, c) for r in range(H - 1) for c in range(W) if _plain_bit(e, f"v_{r}_{c}")}
    empty = verify_numberlink(puzzle, colors, h_edges, v_edges, allow_empty)
    if allow_empty:
        marked = sum(1 for r in range(H) for c in range(W) if puzzle[r][c] == " " and _plain_bit(e, f"e_{r}_{c}"))
        require(marked == empty, f"EmptyCell marker count {marked} != actual empty {empty}")
    return colors, h_edges, v_edges, empty


def decode_numberlink_closure(inst: dict) -> tuple[dict[tuple[int, int], set[tuple[int, int]]], int]:
    """Decode and validate 4x4 relational-closure PCB routing (symmetric orthogonal edges, zero loops)."""
    roots = named(inst.get("elements", []))
    expected = {f"c_{r}_{c}" for r in range(4) for c in range(4)}
    require(set(roots) == expected, f"PCB closure cell population changed: {set(roots) ^ expected}")
    by_uid = {}
    for r in range(4):
        for c in range(4):
            node = roots[f"c_{r}_{c}"]
            uid = node.get("uid")
            require(isinstance(uid, str), f"Missing uid on c_{r}_{c}")
            by_uid[uid] = (r, c)
    require(len(by_uid) == 16, "Duplicate cell uids in PCB closure instance")
    adj: dict[tuple[int, int], set[tuple[int, int]]] = {(r, c): set() for r in range(4) for c in range(4)}
    for r in range(4):
        for c in range(4):
            for el in roots[f"c_{r}_{c}"].get("elements", []):
                require(el.get("ident") == "adj" and el.get("value") in by_uid, f"Invalid adj on c_{r}_{c}: {el}")
                nr, nc = by_uid[el["value"]]
                require(abs(nr - r) + abs(nc - c) == 1, f"Non-orthogonal edge {(r, c)} -> {(nr, nc)}")
                adj[(r, c)].add((nr, nc))
    terminals = {(0, 0), (0, 3), (3, 0), (3, 3)}
    for u, nbrs in adj.items():
        for v in nbrs:
            require(u in adj[v], f"Asymmetric adjacency {u} -> {v}")
        if u in terminals:
            require(len(nbrs) == 1, f"Terminal {u} degree {len(nbrs)} != 1")
        else:
            require(len(nbrs) in (0, 2), f"Interior {u} degree {len(nbrs)} not in {{0, 2}}")

    def comp(start: tuple[int, int]) -> set[tuple[int, int]]:
        seen, stack = {start}, [start]
        while stack:
            cur = stack.pop()
            for nb in adj[cur]:
                if nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        return seen

    c1, c2 = comp((0, 0)), comp((3, 0))
    require((0, 3) in c1 and (3, 3) in c2 and c1.isdisjoint(c2), "PCB terminal paths invalid or merged")
    active = {u for u, nbrs in adj.items() if nbrs}
    require(active == c1 | c2, f"Disconnected loop cells detected: {active - (c1 | c2)}")
    return adj, 16 - len(active)


def decode_mk85_ops(inst: dict, root_name: str) -> tuple[str, ...]:
    e = _root_elems(inst, root_name)
    return tuple(_xor_choice(e, f"op{i}") for i in range(6))


def decode_pipe_8x16(inst: dict, cells_grid: list[list[str]], orientations: dict) -> tuple[tuple[int, ...], ...]:
    e = _root_elems(inst, "Pipe8x16")
    H, W = len(cells_grid), len(cells_grid[0])
    angles = []
    ports: list[list[tuple[bool, bool, bool, bool]]] = []
    for r in range(H):
        arow = []
        prow = []
        for c in range(W):
            ty = cells_grid[r][c]
            opts = orientations[ty]
            if len(opts) == 1:
                ang, t, ri, b, le = opts[0]
            else:
                ch = _xor_choice(e, f"c_{r}_{c}")
                require(ch.startswith("a") and ch[1:].isdigit(), f"Bad pipe angle {ch}")
                ang = int(ch[1:])
                matched = [o for o in opts if o[0] == ang]
                require(len(matched) == 1, f"Invalid angle {ang} for tile {ty}")
                _, t, ri, b, le = matched[0]
            arow.append(ang)
            prow.append((t, ri, b, le))
        angles.append(tuple(arow))
        ports.append(prow)
    # Independent border & edge-matching check
    for c in range(W):
        require(not ports[0][c][0], f"Top border leak at (0,{c})")
        require(not ports[H - 1][c][2], f"Bottom border leak at ({H-1},{c})")
    for r in range(H):
        require(not ports[r][0][3], f"Left border leak at ({r},0)")
        require(not ports[r][W - 1][1], f"Right border leak at ({r},{W-1})")
    for r in range(H):
        for c in range(W - 1):
            require(ports[r][c][1] == ports[r][c + 1][3], f"H-mismatch ({r},{c})")
    for r in range(H - 1):
        for c in range(W):
            require(ports[r][c][2] == ports[r + 1][c][0], f"V-mismatch ({r},{c})")
    return tuple(angles)


# ---------------------------------------------------------------------------
# Workload Dispatcher
# ---------------------------------------------------------------------------

def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["puzzles_extra_case"]

    if case == "sudoku-array-source":
        sdir = root / "sudoku"
        # Verbatim sudoku_array.smt typo (#x84 = 9) yields >= 2 valid solutions distinct from Inkala!
        src = run(sdir / "array-source.cfr", "array-source", 3, False)
        require(len(src) >= 2, f"Expected >=2 solutions for literal sudoku_array.smt (#x84=9), got {len(src)}")
        grids_src = {decode_sudoku_grid(s) for s in src}
        require(len(grids_src) >= 2, "Expected distinct grids for literal sudoku_array.smt")
        for g in grids_src:
            for (r, c), v in ARRAY_SOURCE_GIVENS.items():
                require(g[r][c] == v, f"Missing source given ({r},{c})={v}")
            require(g != INKALA_UNIQUE, "Source typo grid must differ from Inkala unique solution")
        # Comment-consistent (#x85 = 9) yields Inkala's unique solution
        fix = run(sdir / "array-fixed.cfr", "array-fixed", 3, True)
        require(len(fix) == 1 and decode_sudoku_grid(fix[0]) == INKALA_UNIQUE,
                "Comment-consistent sudoku_array must uniquely match Inkala solution")

    elif case == "sudoku-greater-than":
        sdir = root / "sudoku"
        sols = run(sdir / "greater-than.cfr", "gt-sudoku", 3, False)
        require(len(sols) >= 2, f"Expected >=2 solutions for underconstrained sudoku_GT.py, got {len(sols)}")
        grids = {decode_sudoku_grid(s) for s in sols}
        require(len(grids) >= 2, "Expected distinct GT Sudoku grids")
        for g in grids:
            for (r1, c1), op, (r2, c2) in GT_INEQS:
                if op == ">":
                    require(g[r1][c1] > g[r2][c2], f"GT violated ({r1},{c1}) > ({r2},{c2})")
                else:
                    require(g[r1][c1] < g[r2][c2], f"LT violated ({r1},{c1}) < ({r2},{c2})")

    elif case == "sudoku-killer":
        sdir = root / "sudoku"
        sols = run(sdir / "killer.cfr", "killer-sudoku", 3, True)
        require(len(sols) == 1, f"Killer Sudoku must have unique solution, got {len(sols)}")
        g = decode_sudoku_grid(sols[0])
        for cells, total in KILLER_CAGES:
            vals = [g[r][c] for r, c in cells]
            require(len(set(vals)) == len(vals) and sum(vals) == total, f"Cage sum/distinct failed for {cells}")
        require(g == KILLER_UNIQUE, "Killer Sudoku solution mismatch")

    elif case == "sudoku-klee-bitmask":
        sdir = root / "sudoku"
        sols = run(sdir / "klee-bitmask.cfr", "klee-bitmask", 3, True)
        require(len(sols) == 1 and decode_sudoku_bool(sols[0]) == INKALA_UNIQUE,
                "KLEE 0x3FE bitmask Sudoku must uniquely yield Inkala solution")

    elif case == "sudoku-sat-onehot":
        sdir = root / "sudoku"
        sols = run(sdir / "sat-onehot.cfr", "sat-onehot", 3, True)
        require(len(sols) == 1 and decode_sudoku_bool(sols[0]) == INKALA_UNIQUE,
                "SAT one-hot Sudoku must uniquely yield Inkala solution")

    elif case == "zebra-smt":
        zdir = root / "zebra"
        sols = run(zdir / "smt.cfr", "zebra-smt", 4, True)
        require(len(sols) == 1, f"Zebra SMT must be unique, got {len(sols)}")
        got = decode_zebra_int(sols[0], "Zebra")
        verify_zebra(got, True)
        require(got == ZEBRA_UNIQUE, f"Zebra mismatch: {got}")
        # Relaxing clue 15 admits >= 2 valid solutions
        rel = run(zdir / "smt-no15.cfr", "zebra-no15", 4, False)
        require(len(rel) >= 2, f"Relaxing clue 15 should give >=2 solutions, got {len(rel)}")
        seen = {tuple(sorted(decode_zebra_int(s, "Zebra").items())) for s in rel}
        require(len(seen) >= 2, "Expected distinct solutions without clue 15")
        for s in rel:
            verify_zebra(decode_zebra_int(s, "Zebra"), False)

    elif case == "zebra-klee-guards":
        zdir = root / "zebra"
        sols = run(zdir / "klee.cfr", "zebra-klee", 4, True)
        require(len(sols) == 1, f"Zebra KLEE must be unique, got {len(sols)}")
        e = _root_elems(sols[0], "KleeZebra")
        require(_plain_bit(e, "assertReached"), "assertReached flag must be present")
        got = decode_zebra_int(sols[0], "KleeZebra")
        verify_zebra(got, True)
        require(got == ZEBRA_UNIQUE, "Zebra KLEE mismatch")

    elif case == "zebra-cbmc-houses":
        zdir = root / "zebra"
        sols = run(zdir / "cbmc-houses.cfr", "zebra-cbmc", 4, True)
        require(len(sols) == 1, f"Zebra CBMC houses must be unique, got {len(sols)}")
        got = decode_zebra_houses(sols[0])
        verify_zebra(got, True)
        require(got == ZEBRA_UNIQUE, "Zebra CBMC houses mismatch")

    elif case == "zebra-sat-onehot":
        zdir = root / "zebra"
        sols = run(zdir / "sat-onehot.cfr", "zebra-sat", 4, True)
        require(len(sols) == 1, f"Zebra SAT one-hot must be unique, got {len(sols)}")
        got = decode_zebra_onehot(sols[0])
        verify_zebra(got, True)
        require(got == ZEBRA_UNIQUE, "Zebra SAT one-hot mismatch")

    elif case == "pipe-gen-invariant":
        pdir = root / "pipe"
        w = run(pdir / "gen-4x4.cfr", "gen-valid", 1, False)
        require(len(w) == 1, "Expected valid non-empty 4x4 pipe network")
        e = _root_elems(w[0], "PipeGen")
        h = {(r, c) for r in range(4) for c in range(3) if _plain_bit(e, f"h_{r}_{c}")}
        v = {(r, c) for r in range(3) for c in range(4) if _plain_bit(e, f"v_{r}_{c}")}
        require(len(h) + len(v) >= 4, f"Valid closed pipe network needs >=4 edges, got {len(h)+len(v)}")
        for r in range(4):
            for c in range(4):
                deg = int((r, c) in h) + int((r, c - 1) in h) + int((r, c) in v) + int((r - 1, c) in v)
                require(deg != 1, f"Dangling degree-1 cell at ({r},{c})")
        require(run(pdir / "gen-4x4-dangling.cfr", "gen-dangling", 1, True) == [],
                "Forced degree-1 cell must contradict remove_danglings invariant!")

    elif case == "pipe-solve-8x16":
        pdir = root / "pipe"
        mod = _load_mod(pdir / "generate.py", "pipe_gen")
        sols = run(pdir / "solve-8x16.cfr", "solve-8x16", 6, True)
        decoded = {decode_pipe_8x16(s, mod.CELLS_8X16, mod.ORIENTATIONS) for s in sols}
        require(len(sols) == 2 and len(decoded) == 2,
                f"Pipe 8x16 must have exactly 2 distinct solutions, got {len(sols)} ({len(decoded)} unique)")

    elif case == "queens-one-hot":
        qdir = root / "queens"
        sols = run(qdir / "one-hot.cfr", "one-hot", 10, True)
        got = {
            (tuple(i for i in range(1, 6) if _plain_bit(_root_elems(s, "OneHot"), f"v{i}")),
             _xor_choice(_root_elems(s, "OneHot"), "native"))
            for s in sols
        }
        expected = {((i,), f"n{i}") for i in range(1, 6)}
        require(len(sols) == 5 and got == expected, f"popcnt1 one-hot mismatch: {got}")

    elif case == "queens-sat-grid":
        qdir = root / "queens"
        w = run(qdir / "sat-grid.cfr", "sat-grid", 1, False)
        require(len(w) == 1, "Expected valid 8-queens SAT witness")
        q = decode_queens_bool(w[0], "Board")
        require(q in queens_all_92(), f"Decoded queen board {q} not valid")

    elif case == "queens-bijection-92":
        qdir = root / "queens"
        sols = run(qdir / "bijection-92.cfr", "bij-92", 100, True)
        got = {decode_queens_bool(s, "Queens92") for s in sols}
        exp = queens_all_92()
        require(len(sols) == 92 and got == exp, f"Expected all 92 8-queens solutions, got {len(sols)} ({len(got)} unique)")

    elif case == "queens-fundamental-12":
        qdir = root / "queens"
        sols = run(qdir / "fundamental-12.cfr", "fund-12", 20, True)
        got = {decode_queens_int(s) for s in sols}
        exp = queens_fundamental_12()
        require(len(sols) == 12 and got == exp, f"Expected exact 12 D4 fundamental solutions, got {len(sols)} ({len(got)} unique)")

    elif case == "rubik2-rdur-smt":
        rdir = root / "rubik"
        mod = _load_mod(rdir / "generate.py", "rubik_gen")
        # 1-turn consistency
        s1 = run(rdir / "pocket-1turn.cfr", "p1turn", 4, True)
        m1 = {decode_rubik_moves(s, "PocketCube", 1) for s in s1}
        require(len(s1) == 1 and m1 == {("RCW",)}, f"1-turn pocket cube expected RCW, got {m1}")
        # 3-turn rdur UNSAT
        require(run(rdir / "pocket-rdur-3.cfr", "rdur3", 1, True) == [],
                "4-turn rdur scramble must be UNSAT in 3 turns!")
        # 4-turn rdur exact 2 commuting solutions
        s4 = run(rdir / "pocket-rdur-4.cfr", "rdur4", 6, True)
        m4 = {decode_rubik_moves(s, "PocketCube", 4) for s in s4}
        expected = {("RCW", "DCW", "UCW", "RCW"), ("RCW", "UCW", "DCW", "RCW")}
        require(len(s4) == 2 and m4 == expected, f"4-turn rdur expected {expected}, got {m4}")
        for seq in m4:
            require(mod.apply_moves_2(mod.RDUR_INIT, seq) == mod.SOLVED_2, f"Move sequence {seq} fails oracle")

    elif case == "rubik2-rdur-sat":
        rdir = root / "rubik"
        mod = _load_mod(rdir / "generate.py", "rubik_gen")
        s4 = run(rdir / "pocket-rdur-sat4.cfr", "rdur-sat4", 6, True)
        m4 = {decode_rubik_moves(s, "PocketSAT", 4) for s in s4}
        expected = {("RCW", "DCW", "UCW", "RCW"), ("RCW", "UCW", "DCW", "RCW")}
        require(len(s4) == 2 and m4 == expected, f"Pure-Boolean 4-turn rdur expected {expected}, got {m4}")
        for seq in m4:
            require(mod.apply_moves_2(mod.RDUR_INIT, seq) == mod.SOLVED_2, f"SAT move seq {seq} fails oracle")

    elif case == "rubik2-rdur-temporal":
        rdir = root / "rubik"
        mod = _load_mod(rdir / "generate.py", "rubik_gen")
        tr = run(rdir / "pocket-rdur-temporal.cfr", "rdur-temp", 1, False)
        require(len(tr) == 1, "Expected temporal trace solving 2x2x2 rdur in 4 transitions")
        seq = decode_rubik_temporal_moves(tr[0], "Cube", 4)
        require(seq in {("RCW", "DCW", "UCW", "RCW"), ("RCW", "UCW", "DCW", "RCW")},
                f"Unexpected temporal rdur sequence: {seq}")
        require(mod.apply_moves_2(mod.RDUR_INIT, seq) == mod.SOLVED_2, "Temporal rdur oracle mismatch")

    elif case == "rubik3-one-face":
        rdir = root / "rubik"
        mod = _load_mod(rdir / "generate.py", "rubik_gen")
        # 2-step consistency + 1-step UNSAT
        require(run(rdir / "cube3-1step-unsat.cfr", "c3-1unsat", 1, True) == [],
                "2-step 3x3x3 scramble must be UNSAT in 1 step")
        s2 = run(rdir / "cube3-2step.cfr", "c3-2step", 1, False)
        require(len(s2) == 1, "Expected 2-step 3x3x3 one-face solution")
        seq2 = decode_rubik_moves(s2[0], "Cube3OneFace", 2)
        end2 = mod.apply_moves_3(mod.TWO_STEP_3_INIT, seq2)
        require(all(end2[0]), f"2-step sequence {seq2} does not solve white face")
        # Book's exact 8-step scramble from rubik3_z3.py
        s8 = run(rdir / "cube3-8step.cfr", "c3-8step", 1, False)
        require(len(s8) == 1, "Expected 8-step solution for book 3x3x3 one-face scramble")
        seq8 = decode_rubik_moves(s8[0], "Cube3OneFace", 8)
        end8 = mod.apply_moves_3(mod.BOOK_3_INIT, seq8)
        require(all(end8[0]), f"8-step sequence {seq8} does not solve white face")

    elif case == "rubik3-one-face-temporal":
        rdir = root / "rubik"
        mod = _load_mod(rdir / "generate.py", "rubik_gen")
        tr = run(rdir / "cube3-temporal.cfr", "c3-temp", 1, False)
        require(len(tr) == 1, "Expected temporal trace for 2-step 3x3x3 one-face cube")
        seq = decode_rubik_temporal_moves(tr[0], "Cube3", 2)
        end = mod.apply_moves_3(mod.TWO_STEP_3_INIT, seq)
        require(all(end[0]), f"Temporal 3x3x3 sequence {seq} does not solve white face")

    elif case == "numberlink-z3-7x7":
        ndir = root / "numberlink"
        mod = _load_mod(ndir / "generate.py", "nl_gen")
        sols = run(ndir / "z3-7x7.cfr", "nl-7x7", 4, True)
        edges_set = set()
        for s in sols:
            _, h, v, emp = decode_numberlink(s, "Numberlink", mod.PUZZLE_7X7, False)
            require(emp == 0, "7x7 Numberlink must fill all cells")
            edges_set.add((frozenset(h), frozenset(v)))
        require(len(sols) == 1 and len(edges_set) == 1,
                f"7x7 Numberlink must have unique solution, got {len(sols)}")

    elif case == "numberlink-pcb-maxsat":
        ndir = root / "numberlink"
        mod = _load_mod(ndir / "generate.py", "nl_gen")
        # 1. Pure SAT permits spurious 2x2 disconnected loop (empty = 4, whereas optimal empty = 8)
        w_loop = run(ndir / "pcb-small-sat-loop.cfr", "small-loop", 1, False)
        require(len(w_loop) == 1, "Pure SAT must allow spurious 2x2 disconnected loop")
        _, _, _, emp_loop = decode_numberlink(w_loop[0], "PCB", mod.PUZZLE_SMALL, True)
        require(emp_loop == 4, f"Spurious-loop 4x4 grid should have 4 empty cells, got {emp_loop}")
        # 2. MaxSAT maximizing #EmptyCell eliminates the loop (exact optimal empty = 8!)
        w_opt = run(ndir / "pcb-small-maxsat.cfr", "small-opt", 4, False)
        require(len(w_opt) >= 1, "Expected MaxSAT optimal 4x4 PCB routing")
        for s in w_opt:
            _, _, _, emp_opt = decode_numberlink(s, "PCB", mod.PUZZLE_SMALL, True)
            require(emp_opt == 8, f"Optimal 4x4 PCB routing must have 8 empty cells, got {emp_opt}")
        # 3. Book's exact 10x10 9-pair PCB routing grid (SAT witness)
        w10 = run(ndir / "pcb-10x10-sat.cfr", "pcb10-sat", 1, False)
        require(len(w10) == 1, "Expected valid SAT routing for book 10x10 PCB grid")
        decode_numberlink(w10[0], "PCB10", mod.PUZZLE_10X10, True)

    elif case == "numberlink-pcb-closure":
        ndir = root / "numberlink"
        w = run(ndir / "pcb-small-closure.cfr", "small-closure", 1, False)
        require(len(w) == 1, "Expected valid loop-free 4x4 relational closure PCB routing")
        decode_numberlink_closure(w[0])
        unsat = run(ndir / "pcb-small-closure-loop-unsat.cfr", "small-closure-loop", 1, True)
        require(unsat == [], "Transitive closure must reject forced 2x2 disconnected loop (UNSAT)")

    elif case == "numberlink-pcb-10x10-opt":
        ndir = root / "numberlink"
        mod = _load_mod(ndir / "generate.py", "nl_gen")
        w10 = run(ndir / "pcb-10x10-maxsat.cfr", "pcb10-opt", 1, False)
        require(len(w10) >= 1, "Expected MaxSAT optimal 10x10 PCB routing")
        _, _, _, emp = decode_numberlink(w10[0], "PCB10", mod.PUZZLE_10X10, True)
        require(emp >= 21, f"Expected optimal 10x10 empty cells >= 21 (book results_MaxSAT.txt = 21), got {emp}")

    elif case == "missing-ops-mk85-7leaf":
        mdir = root / "missing-operators"
        # Target 13: exact Z and 8-bit mod 256 agree (exact 4 solutions)
        s_z = run(mdir / "mk85-7leaf-z.cfr", "mk85-z", 10, True)
        got_z = {decode_mk85_ops(s, "Expr7Z") for s in s_z}
        exp_13 = mk85_tree1_solutions(13, None)
        require(len(s_z) == 4 and got_z == exp_13, f"MK85 target 13 Z mismatch: {got_z}")
        s_m = run(mdir / "mk85-7leaf-mod256.cfr", "mk85-m256", 10, True)
        got_m = {decode_mk85_ops(s, "Expr7Mod256") for s in s_m}
        require(len(s_m) == 4 and got_m == mk85_tree1_solutions(13, 256) == exp_13,
                f"MK85 target 13 mod256 mismatch: {got_m}")
        # Target 52: UNSAT in Z, 2 wraparound-only solutions (-204 == 52 mod 256) in 8-bit!
        require(run(mdir / "mk85-wrap-z.cfr", "wrap-z", 1, True) == [],
                "Target 52 on tree #1 must be UNSAT over exact integers")
        w_m = run(mdir / "mk85-wrap-mod256.cfr", "wrap-m256", 10, True)
        got_w = {decode_mk85_ops(s, "Expr7Mod256") for s in w_m}
        exp_52 = mk85_tree1_solutions(52, 256)
        require(len(w_m) == 2 and got_w == exp_52, f"MK85 wrap target 52 mod256 mismatch: {got_w}")

    else:
        raise AssertionError(f"Unknown puzzles_extra case: {case}")
