"""Independent oracles, strict decoders, and workload checker for Wave 5 (Ch 9.1.1, 10.1.1, 12.2.4)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from harness.common import named, require


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _root_elems(inst: dict, name: str) -> dict:
    roots = named(inst.get("elements", []))
    require(name in roots, f"Missing root clafer {name}")
    return named(roots[name].get("elements", []))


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


def decode_europe_coloring(inst: dict, borders: dict[str, list[str]]) -> tuple[dict[str, str], int]:
    e = _root_elems(inst, "Europe")
    colors = {}
    for c in borders:
        ch = _xor_choice(e, c)
        require(ch in ("red", "green", "blue", "yellow"), f"Bad color {ch} for {c}")
        colors[c] = ch
    for u, nbrs in borders.items():
        for v in nbrs:
            require(colors[u] != colors[v], f"Adjacent countries {u} and {v} share color {colors[u]}")
    red_count = sum(1 for col in colors.values() if col == "red")
    return colors, red_count


def decode_mols3(inst: dict, n: int) -> tuple[tuple[tuple[int, ...], ...], ...]:
    e = _root_elems(inst, "MOLS3")
    squares = []
    for sq in ("a", "b", "c"):
        mat = tuple(tuple(_int_val(e, f"{sq}_{r}_{c}") for c in range(n)) for r in range(n))
        digits = set(range(n))
        for r in range(n):
            require(set(mat[r]) == digits, f"Square {sq} row {r} not Latin")
        for c in range(n):
            require({mat[r][c] for r in range(n)} == digits, f"Square {sq} col {c} not Latin")
        squares.append(mat)
    # Normalization check
    require(squares[0][0] == tuple(range(n)), "First row of A not normalized")
    for s_idx, mat in enumerate(squares):
        require(tuple(mat[r][0] for r in range(n)) == tuple(range(n)), f"First col of sq {s_idx} not normalized")
    # Pairwise orthogonality
    for i in range(3):
        for j in range(i + 1, 3):
            pairs = {(squares[i][r][c], squares[j][r][c]) for r in range(n) for c in range(n)}
            require(len(pairs) == n * n, f"Squares {i} and {j} not orthogonal ({len(pairs)}/{n*n})")
    return tuple(squares)


def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["wave5_case"]

    if case == "map-europe-red-opt":
        mdir = root / "map-coloring"
        mod = _load_mod(mdir / "generate.py", "map_gen")
        hi = run(mdir / "europe-max-red.cfr", "max-red", 1, False)
        require(len(hi) >= 1, "Expected optimal max-red Europe coloring")
        _, r_max = decode_europe_coloring(hi[0], mod.BORDERS)
        require(r_max == 22, f"Expected max red = 22, got {r_max}")
        lo = run(mdir / "europe-min-red.cfr", "min-red", 1, False)
        require(len(lo) >= 1, "Expected optimal min-red Europe coloring")
        _, r_min = decode_europe_coloring(lo[0], mod.BORDERS)
        require(r_min == 3, f"Expected min red = 3, got {r_min}")

    elif case == "map-europe-red-bounds":
        mdir = root / "map-coloring"
        mod = _load_mod(mdir / "generate.py", "map_gen")
        w22 = run(mdir / "europe-red-ge22.cfr", "ge22", 1, False)
        require(len(w22) == 1 and decode_europe_coloring(w22[0], mod.BORDERS)[1] >= 22, "22 red must be SAT")
        require(run(mdir / "europe-red-ge23-unsat.cfr", "ge23-unsat", 1, True) == [], "23 red must be UNSAT")
        w3 = run(mdir / "europe-red-le3.cfr", "le3", 1, False)
        require(len(w3) == 1 and decode_europe_coloring(w3[0], mod.BORDERS)[1] <= 3, "3 red must be SAT")
        require(run(mdir / "europe-red-le2-unsat.cfr", "le2-unsat", 1, True) == [], "<=2 red must be UNSAT")

    elif case == "popsicles-smtlib-bv16":
        pdir = root / "popsicles"
        opt = run(pdir / "smtlib-bv16.cfr", "bv16-opt", 4, False)
        require(len(opt) >= 1, "Expected optimal zero-extended popsicles solution")
        for s in opt:
            e = _root_elems(s, "PopsiclesSMT")
            b1, b3, b5 = _int_val(e, "box1pop"), _int_val(e, "box3pop"), _int_val(e, "box5pop")
            cost, pop = _int_val(e, "cost_total"), _int_val(e, "pop_total")
            require((b1, b3, b5, cost, pop) == (0, 1, 2, 8, 13), f"Unexpected popsicles optimum: {(b1, b3, b5, cost, pop)}")
        # Contrast: without zero_extend, 16-bit wraparound yields cost == 8 (mod 65536) with pop_total > 13
        w = run(pdir / "smtlib-bv16-wrap.cfr", "bv16-wrap", 1, False)
        require(len(w) == 1, "Expected 16-bit wraparound contrast witness")
        ew = _root_elems(w[0], "PopsiclesWrap16")
        b1, b3, b5 = _int_val(ew, "box1pop"), _int_val(ew, "box3pop"), _int_val(ew, "box5pop")
        require((b1 + 2 * b3 + 3 * b5) % 65536 == 8 and (b1 + 3 * b3 + 5 * b5) % 65536 > 13,
                "Invalid 16-bit wraparound popsicles witness")

    elif case == "mols3-small-and-book":
        odir = root / "orthogonal-latin"
        # 1. 3-MOLS(3) UNSAT (max MOLS(3) = 2)
        require(run(odir / "mols3-3-unsat.cfr", "mols3-3", 1, True) == [], "3-MOLS(3) must be UNSAT")
        # 2. 3-MOLS(4) exact 2 normalized solutions
        s4 = run(odir / "mols3-4.cfr", "mols3-4", 6, True)
        got4 = {decode_mols3(s, 4) for s in s4}
        require(len(s4) == 2 and len(got4) == 2, f"Expected exact 2 normalized 3-MOLS(4), got {len(s4)}")
        # 3. 3-MOLS(5) synthesis witness
        w5 = run(odir / "mols3-5.cfr", "mols3-5", 1, False)
        require(len(w5) == 1, "Expected valid normalized 3-MOLS(5)")
        decode_mols3(w5[0], 5)
        # 4. Published 3-MOLS7.txt & 3-MOLS8.txt validation inside Clafer
        w7 = run(odir / "mols3-7-book.cfr", "mols3-7-book", 1, False)
        require(len(w7) == 1, "Published 3-MOLS7.txt must validate in Clafer")
        decode_mols3(w7[0], 7)
        w8 = run(odir / "mols3-8-book.cfr", "mols3-8-book", 1, False)
        require(len(w8) == 1, "Published 3-MOLS8.txt must validate in Clafer")
        decode_mols3(w8[0], 8)

    else:
        raise AssertionError(f"Unknown wave5 case: {case}")
