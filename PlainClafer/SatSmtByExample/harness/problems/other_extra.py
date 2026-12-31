"""Independent oracles, strict decoders, and workload checker for Chapter 22 remaining items."""
from __future__ import annotations

import importlib.util
import itertools
from pathlib import Path

from harness.common import bv_val, named, require


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Independent reference semantics
# ---------------------------------------------------------------------------

TSORT_EDGES = [(5, 1), (3, 4), (3, 0), (7, 0), (7, 1), (1, 2), (1, 4), (1, 6), (0, 6)]


def tsort_orders() -> set[tuple[int, ...]]:
    out = set()
    for perm in itertools.permutations(range(8)):
        # perm[node] = position
        if all(perm[a] < perm[b] for a, b in TSORT_EDGES):
            out.add(perm)
    return out


def verify_jobshop_schedule(jobs: list[list[tuple[int, int]]], starts: dict[tuple[int, int], int], makespan: int) -> None:
    by_machine: dict[int, list[tuple[int, int]]] = {}
    for j, tasks in enumerate(jobs):
        prev_end = 0
        for s, (m, d) in enumerate(tasks):
            require((j, s) in starts, f"Missing start time for job {j} step {s}")
            b = starts[(j, s)]
            e = b + d
            require(b >= 0 and e <= makespan, f"Task ({j},{s}) [{b},{e}] out of [0,{makespan}]")
            require(b >= prev_end, f"Precedence violated for ({j},{s}): {b} < {prev_end}")
            prev_end = e
            by_machine.setdefault(m, []).append((b, e))
    for m, intervals in by_machine.items():
        intervals.sort()
        for (b1, e1), (b2, e2) in zip(intervals, intervals[1:]):
            require(e1 <= b2, f"Machine {m} overlap: [{b1},{e1}] vs [{b2},{e2}]")


def verify_tiling(board: list[str], tiles: list[list[str]], chosen_placements: list[tuple[int, frozenset[tuple[int, int]]]], mode: str) -> None:
    board_cells = {(r, c) for r in range(len(board)) for c in range(len(board[0])) if board[r][c] == "*"}
    covered: set[tuple[int, int]] = set()
    used_tids: list[int] = []
    for tid, cells in chosen_placements:
        require(cells.issubset(board_cells), f"Placement {cells} leaves board")
        require(covered.isdisjoint(cells), f"Overlapping cells {covered & cells}")
        covered |= cells
        used_tids.append(tid)
    if mode in ("1", "pack"):
        require(sorted(used_tids) == list(range(len(tiles))), f"Expected each tile once, got {sorted(used_tids)}")
    if mode in ("1", "x"):
        require(covered == board_cells, f"Uncovered board cells: {board_cells - covered}")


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


def _word(elems: dict, prefix: str, width: int) -> int:
    return sum((1 << i) for i in range(width) if _plain_bit(elems, f"{prefix}_{i}"))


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


def decode_mus_drops(inst: dict) -> frozenset[int]:
    e = _root_elems(inst, "Assign")
    return frozenset(int(k[1:]) for k in e if k.startswith("d") and k[1:].isdigit())


def decode_tiling_xor(inst: dict, pls: list[tuple[int, frozenset[tuple[int, int]]]], n_tiles: int) -> list[tuple[int, frozenset[tuple[int, int]]]]:
    e = _root_elems(inst, "Tiling")
    chosen = []
    for tid in range(n_tiles):
        ch = _xor_choice(e, f"t{tid}")
        require(ch.startswith("p") and ch[1:].isdigit(), f"Invalid placement {ch}")
        idx = int(ch[1:])
        require(pls[idx][0] == tid, f"Placement {idx} belongs to tile {pls[idx][0]} != {tid}")
        chosen.append(pls[idx])
    return chosen


def decode_tiling_opt(inst: dict, pls: list[tuple[int, frozenset[tuple[int, int]]]]) -> frozenset[int]:
    e = _root_elems(inst, "Tiling")
    picked = frozenset(int(k[1:]) for k in e if k.startswith("p") and k[1:].isdigit())
    return picked


def decode_jobshop(inst: dict, jobs: list[list[tuple[int, int]]]) -> tuple[int, dict[tuple[int, int], int]]:
    e = _root_elems(inst, "Schedule")
    ms = _int_val(e, "makespan")
    starts = {}
    for j, tasks in enumerate(jobs):
        for s in range(len(tasks)):
            starts[(j, s)] = _int_val(e, f"j{j}_s{s}")
    verify_jobshop_schedule(jobs, starts, ms)
    return ms, starts


# ---------------------------------------------------------------------------
# Workload Dispatcher
# ---------------------------------------------------------------------------

def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["other_extra_case"]

    if case == "other-mus-knuth":
        mdir = root / "mus"
        require(run(mdir / "full-16-unsat.cfr", "full-16", 1, True) == [], "1.cnf must be UNSAT!")
        require(run(mdir / "muser2-8-unsat.cfr", "muser2-8", 1, True) == [], "muser2-output.cnf must be UNSAT!")
        for cid in (2, 4, 5, 6, 9, 10, 14, 15):
            w = run(mdir / f"muser2-drop-{cid}.cfr", f"drop-{cid}", 1, False)
            require(len(w) == 1 and decode_mus_drops(w[0]) == frozenset({cid}),
                    f"Dropping clause #{cid} from MUSer2 MUS must be SAT!")
        # All 7 single-clause MCSs of 1.cnf
        d1 = run(mdir / "mcs-16-drop1.cfr", "mcs-drop1", 128, True)
        mcs1 = {next(iter(decode_mus_drops(x))) for x in d1}
        require(mcs1 == {2, 5, 6, 9, 10, 14, 15}, f"1-clause MCS mismatch: {sorted(mcs1)}")
        # PicoMCS 2-clause MCS {4, 8}
        require(run(mdir / "mcs-16-drop4-unsat.cfr", "drop4", 1, True) == [], "Dropping #4 alone must stay UNSAT")
        require(run(mdir / "mcs-16-drop8-unsat.cfr", "drop8", 1, True) == [], "Dropping #8 alone must stay UNSAT")
        w48 = run(mdir / "mcs-16-drop48-sat.cfr", "drop48", 1, False)
        require(len(w48) == 1 and decode_mus_drops(w48[0]) == frozenset({4, 8}),
                "Dropping {4, 8} together must be SAT!")

    elif case == "other-mus-knuth-opt":
        mdir = root / "mus"
        opt = run(mdir / "maxsat-16-opt.cfr", "maxsat-opt", 16, False)
        require(len(opt) >= 1, "Expected MaxSAT optimal assignment")
        for s in opt:
            drops = decode_mus_drops(s)
            require(len(drops) == 1 and next(iter(drops)) in {2, 5, 6, 9, 10, 14, 15},
                    f"MaxSAT optimum must drop exactly 1 valid MCS clause, got {drops}")

    elif case == "other-regex-backref":
        rdir = root / "regex-sat"
        p1 = run(rdir / "popcnt1-cnf.cfr", "popcnt1", 10, True)
        got_p1 = {
            tuple(i for i in range(1, 6) if _plain_bit(_root_elems(s, "Problem"), f"x{i}"))
            for s in p1
        }
        require(len(p1) == 5 and got_p1 == {(i,) for i in range(1, 6)}, f"popcnt1 mismatch: {got_p1}")
        require(run(rdir / "popcnt1-equiv.cfr", "popcnt1-equiv", 1, True) == [], "popcnt1 CNF != one-hot!")
        wc = run(rdir / "backref-prefix5-cocos.cfr", "cocos", 4, True)
        require(len(wc) == 1 and _xor_choice(_root_elems(wc[0], "Word5"), "k") == "k2",
                "'cocos' must uniquely match prefix-repeat with k=2")
        require(run(rdir / "backref-prefix5-apple-unsat.cfr", "apple", 1, True) == [],
                "'apple' must not match ^(.+)\\1(.+)$")
        wr = run(rdir / "backref-suffix3-ratatat.cfr", "ratatat", 4, True)
        require(len(wr) == 1 and _xor_choice(_root_elems(wr[0], "Word7"), "k") == "k2",
                "'ratatat' must uniquely match triple-suffix with k=2 ('at')")
        require(run(rdir / "backref-suffix3-coconut-unsat.cfr", "coconut", 1, True) == [],
                "'coconut' must not match ^(.+)(.+)\\2\\2$")

    elif case == "tsort-mk85-4bit":
        ddir = root / "dependency-order"
        sols = run(ddir / "mk85-4bit-unsigned.cfr", "unsigned", 160, True)
        got = {tuple(bv_val(_root_elems(s, "Sort"), f"o_{i}", 4) for i in range(8)) for s in sols}
        expected = tsort_orders()
        require(len(sols) == 150 and got == expected, f"MK85 4-bit tsort expected 150 orders, got {len(sols)}")
        require(run(ddir / "mk85-4bit-signed-unsat.cfr", "signed-unsat", 1, True) == [],
                "Signed 4-bit (order[i] <s 8 == -8) must be UNSAT!")

    elif case == "pkg-z3-source":
        pdir = root / "package-manager"
        o1 = run(pdir / "z3-source-p1-p7-opt.cfr", "p1-p7-opt", 4, True)
        require(len(o1) == 1, "Expected unique optimum for programA=1, programB=7")
        e1 = _root_elems(o1[0], "Install")
        got1 = tuple(_int_val(e1, k) for k in ("programA", "programB", "libA", "libB", "libC", "libD"))
        require(got1 == (1, 7, 2, 5, 10, 999), f"p1/p7 optimum mismatch: {got1}")
        o2 = run(pdir / "z3-source-p2-p7-opt.cfr", "p2-p7-opt", 4, True)
        require(len(o2) == 1, "Expected unique optimum for programA=2, programB=7")
        e2 = _root_elems(o2[0], "Install")
        got2 = tuple(_int_val(e2, k) for k in ("programA", "programB", "libA", "libB", "libC", "libD"))
        require(got2 == (2, 7, 3, 5, 11, 999), f"p2/p7 optimum mismatch: {got2}")
        require(run(pdir / "z3-source-p1-p8-unsat.cfr", "p1-p8-unsat", 1, True) == [], "p1/p8 must be UNSAT")
        bug = run(pdir / "z3-source-sentinel-bug.cfr", "sentinel-bug", 4, True)
        require(len(bug) == 1, "Expected 999-sentinel bug witness for programB=8 alone")

    elif case == "pkg-z3-feature-model":
        pdir = root / "package-manager"
        feas = run(pdir / "fm-p1-p7-feasible.cfr", "fm-feas", 8, True)
        got_b = {_int_val(named(_root_elems(x, "System")["libB"].get("elements", [])), "ver") for x in feas}
        require(len(feas) == 2 and got_b == {4, 5}, f"FM p1/p7 feasible libB mismatch: {got_b}")
        opt = run(pdir / "fm-p1-p7-opt.cfr", "fm-opt", 8, True)
        # Multi-objective Pareto front (`minimize #InstalledLib`, `maximize sum InstalledLib.ver`) has
        # exactly two incomparable optima: (3 libs, sum=17, no libD) and (4 libs, sum=27, libD=10).
        front = set()
        for s in opt:
            es = _root_elems(s, "System")
            la = _int_val(named(es["libA"].get("elements", [])), "ver")
            lb = _int_val(named(es["libB"].get("elements", [])), "ver")
            lc = _int_val(named(es["libC"].get("elements", [])), "ver")
            ld = _int_val(named(es["libD"].get("elements", [])), "ver") if "libD" in es else None
            front.add((la, lb, lc, ld))
        require(len(opt) == 2 and front == {(2, 5, 10, None), (2, 5, 10, 10)},
                f"FM Pareto front mismatch: {front}")
        require(run(pdir / "fm-p1-p8-unsat.cfr", "fm-p1-p8", 1, True) == [], "FM p1/p8 must be UNSAT")
        require(run(pdir / "fm-p8-alone-unsat.cfr", "fm-p8-alone", 1, True) == [],
                "FM programB=8 alone must be UNSAT (eliminating 999-sentinel bug)!")

    elif case == "pkg-sat-picosat":
        pdir = root / "package-manager"
        t1 = run(pdir / "sat-test1-opt.cfr", "test1-opt", 4, True)
        require(len(t1) == 1, "test1 optimum must be unique")
        e1 = _root_elems(t1[0], "Repo")
        require(
            (_xor_choice(e1, "p0"), _xor_choice(e1, "p1"), _xor_choice(e1, "p2")) == ("v2016", "v2018", "v2015"),
            "test1 max versions must be (2016, 2018, 2015)",
        )
        # test2 conflict & minimal conflict core {1, 2}
        require(run(pdir / "sat-test2-unsat.cfr", "test2-unsat", 1, True) == [], "test2 {0,1,2} must be UNSAT")
        d2 = run(pdir / "sat-test2-mus-diag.cfr", "test2-diag", 32, True)
        drops2 = {k for s in d2 for k in _root_elems(s, "Repo") if k.startswith("drop")}
        require(drops2 == {"drop1", "drop2"}, f"test2 conflict core must be drop1/drop2, got {drops2}")
        require(run(pdir / "sat-test2-keep12-unsat.cfr", "test2-keep12", 1, True) == [],
                "test2 keeping p1 and p2 must stay UNSAT")
        # test6 transitive conflict on p0
        require(run(pdir / "sat-test6-unsat.cfr", "test6-unsat", 1, True) == [], "test6 {1,2} must be UNSAT")
        d6 = run(pdir / "sat-test6-diag.cfr", "test6-diag", 16, True)
        drops6 = {k for s in d6 for k in _root_elems(s, "Repo") if k.startswith("drop")}
        require(drops6 == {"drop1", "drop2"}, f"test6 conflict core mismatch: {drops6}")
        # test_circ circular dependency -> unique SAT
        tc = run(pdir / "sat-test-circ.cfr", "test-circ", 4, True)
        require(len(tc) == 1, "test_circ must have unique solution pulling in all 3 packages")
        ec = _root_elems(tc[0], "Repo")
        require(
            (_xor_choice(ec, "p0"), _xor_choice(ec, "p1"), _xor_choice(ec, "p2")) == ("v2016", "v2018", "v2015"),
            "test_circ solution mismatch",
        )

    elif case == "tiling-small-color":
        tdir = root / "tiling"
        mod = _load_mod(tdir / "generate.py", "tiling_gen")
        pls = mod.find_placements(mod.SMALL_BOARD, mod.SMALL_TILES)
        sols = run(tdir / "small-14-exact.cfr", "exact", 40, True)
        seen = set()
        for s in sols:
            ch = decode_tiling_xor(s, pls, 4)
            verify_tiling(mod.SMALL_BOARD, mod.SMALL_TILES, ch, "1")
            seen.add(tuple(cells for _, cells in ch))
        require(len(sols) == 28 and len(seen) == 28, f"Small 14-cell tiling expected 28 solutions, got {len(sols)}")
        # 3-coloring witness
        col = run(tdir / "small-14-color3.cfr", "color3", 1, False)
        require(len(col) == 1, "Expected 3-colored small 14-cell tiling")
        ch = decode_tiling_xor(col[0], pls, 4)
        verify_tiling(mod.SMALL_BOARD, mod.SMALL_TILES, ch, "1")
        e = _root_elems(col[0], "Tiling")
        colors = [_xor_choice(e, f"col{i}") for i in range(4)]
        for i in range(4):
            for j in range(i + 1, 4):
                adj = any(abs(r1 - r2) + abs(c1 - c2) == 1 for r1, c1 in ch[i][1] for r2, c2 in ch[j][1])
                if adj:
                    require(colors[i] != colors[j], f"Adjacent tiles {i},{j} share color {colors[i]}")

    elif case == "tiling-pentomino-8x8":
        tdir = root / "tiling"
        mod = _load_mod(tdir / "generate.py", "tiling_gen")
        raw_pls = mod.find_placements(mod.BOARD_8X8_HOLE, mod.PENTOMINOS)
        def x_sym_filter(p):
            tid, pcells = p
            if tid != 9:
                return True
            rs = sorted(r for r, _ in pcells)
            cs = sorted(c for _, c in pcells)
            return rs[2] <= 3 and cs[2] <= rs[2]
        pls = [p for p in raw_pls if x_sym_filter(p)]
        w = run(tdir / "pentomino-8x8-hole.cfr", "pentomino", 1, False)
        require(len(w) == 1, "Expected valid 12-pentomino tiling of 8x8 center-hole board")
        ch = decode_tiling_xor(w[0], pls, 12)
        verify_tiling(mod.BOARD_8X8_HOLE, mod.PENTOMINOS, ch, "1")

    elif case == "tiling-mutilated-chessboard":
        tdir = root / "tiling"
        mod = _load_mod(tdir / "generate.py", "tiling_gen")
        # Consistency: 4x4 intact domino tiling has 36 solutions
        pls4 = mod.find_placements(["****"] * 4, mod.DOMINO)
        s4 = run(tdir / "domino-4x4.cfr", "domino-4x4", 48, True)
        seen4 = set()
        for s in s4:
            idxs = decode_tiling_opt(s, pls4)
            verify_tiling(["****"] * 4, mod.DOMINO, [pls4[i] for i in idxs], "x")
            seen4.add(idxs)
        require(len(s4) == 36 and len(seen4) == 36, f"4x4 dominoes expected 36, got {len(s4)}")
        # Mutilated 8x8 chessboard -> UNSAT!
        require(run(tdir / "mutilated-8x8-domino-unsat.cfr", "mutilated-8x8", 1, True) == [],
                "Mutilated 8x8 chessboard must be untileable by dominoes (UNSAT)!")

    elif case == "tiling-exact-cover-counts":
        tdir = root / "tiling"
        mod = _load_mod(tdir / "generate.py", "tiling_gen")
        pls29 = mod.find_placements(["*" * 9] * 2, mod.TRIOMINOS)
        s29 = run(tdir / "triomino-2x9.cfr", "triomino-2x9", 56, True)
        seen29 = set()
        for s in s29:
            idxs = decode_tiling_opt(s, pls29)
            verify_tiling(["*" * 9] * 2, mod.TRIOMINOS, [pls29[i] for i in idxs], "x")
            seen29.add(idxs)
        require(len(s29) == 41 and len(seen29) == 41, f"2x9 triominoes (PE 161) expected 41, got {len(s29)}")

    elif case == "tiling-kangaroo-pack":
        tdir = root / "tiling"
        mod = _load_mod(tdir / "generate.py", "tiling_gen")
        pls78 = mod.find_placements(["*" * 8] * 7, mod.KANGAROO_5)
        w = run(tdir / "kangaroo-5-7x8-sat.cfr", "k5-7x8", 1, False)
        require(len(w) == 1, "Expected valid 7x8 packing of Kangaroo parts 01..05")
        ch = decode_tiling_xor(w[0], pls78, 5)
        verify_tiling(["*" * 8] * 7, mod.KANGAROO_5, ch, "pack")
        require(run(tdir / "kangaroo-5-6x9-unsat.cfr", "k5-6x9-unsat", 1, True) == [],
                "Kangaroo parts 01..05 must not pack into 6x9 (area 54)!")

    elif case == "jobshop-3x3-decision":
        jdir = root / "job-shop"
        mod = _load_mod(jdir / "generate.py", "jobshop_gen")
        w = run(jdir / "jobshop-3x3-m11.cfr", "m11", 1, False)
        require(len(w) == 1, "Expected 3x3 job-shop schedule at makespan 11")
        ms, _ = decode_jobshop(w[0], mod.JOBS_3X3)
        require(ms == 11, f"Expected makespan 11, got {ms}")
        require(run(jdir / "jobshop-3x3-m10-unsat.cfr", "m10-unsat", 1, True) == [],
                "3x3 job-shop at makespan 10 must be UNSAT!")
        c = run(jdir / "overlap-equiv-consistency.cfr", "ov-cons", 1, False)
        require(len(c) == 1, "Expected non-overlap equivalence consistency witness")
        require(run(jdir / "overlap-equiv-unsat.cfr", "ov-equiv", 1, True) == [],
                "job.py 4-clause overlap != job_fix.py 2-clause overlap!")

    elif case == "jobshop-3x3-optimize":
        jdir = root / "job-shop"
        mod = _load_mod(jdir / "generate.py", "jobshop_gen")
        opt = run(jdir / "jobshop-3x3-opt.cfr", "opt", 4, False)
        require(len(opt) >= 1, "Expected optimal 3x3 job-shop schedule")
        for s in opt:
            ms, _ = decode_jobshop(s, mod.JOBS_3X3)
            require(ms == 11, f"Optimal 3x3 makespan must be 11, got {ms}")

    elif case == "jobshop-10x10-sas":
        jdir = root / "job-shop"
        mod = _load_mod(jdir / "generate.py", "jobshop_gen")
        w = run(jdir / "jobshop-10x10-m842.cfr", "m842", 1, False)
        require(len(w) == 1, "Expected valid 10x10 SAS job-shop schedule at makespan 842")
        ms, _ = decode_jobshop(w[0], mod.JOBS_10X10_SAS)
        require(ms == 842, f"Expected makespan 842, got {ms}")

    else:
        raise AssertionError(f"Unknown other_extra case: {case}")
