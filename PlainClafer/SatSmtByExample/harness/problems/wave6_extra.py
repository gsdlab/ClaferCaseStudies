"""Independent oracles, strict decoders, and workload checker for Wave 6A (Ch 5.3.3, 15.2.4, 21.1.2, 21.2)."""
from __future__ import annotations

from pathlib import Path

from harness.common import named, require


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


def decode_word(inst: dict, root: str, prefix: str, width: int) -> int:
    e = _root_elems(inst, root)
    return sum((1 << i) for i in range(width) if _plain_bit(e, f"{prefix}{i}"))


def decode_kmp_haystack(inst: dict, length: int) -> str:
    e = _root_elems(inst, "KmpRestarts")
    return "".join(_xor_choice(e, f"h{i}") for i in range(length))


def kmp_restarts_ref(hay: str, needle: str, T: list[int]) -> bool:
    i, j = 0, 0
    n, m = len(hay), len(needle)
    while i < n:
        if j < 0 or hay[i] == needle[j]:
            i += 1
            j += 1
            if j == m:
                return True
        else:
            j = T[j]
    return False


def verify_gol_still(grid: list[list[bool]], chunk_len: int | None) -> None:
    H, W = len(grid), len(grid[0])
    for r in range(H):
        require(any(grid[r]), f"Row {r} is empty")
    for c in range(W):
        require(any(grid[r][c] for r in range(H)), f"Col {c} is empty")
    for r in range(-1, H + 1):
        for c in range(-1, W + 1):
            alive = (0 <= r < H and 0 <= c < W and grid[r][c])
            nbrs = 0
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < H and 0 <= nc < W and grid[nr][nc]:
                        nbrs += 1
            if alive:
                require(nbrs in (2, 3), f"Live cell ({r},{c}) dies with {nbrs} neighbors")
            else:
                require(nbrs != 3, f"Dead cell ({r},{c}) spawns with 3 neighbors")
    if chunk_len is not None:
        flat = [grid[r][c] for r in range(H) for c in range(W)]
        for i in range(0, len(flat) - chunk_len + 1, chunk_len):
            require(any(flat[i : i + chunk_len]), f"Chunk starting at {i} is all dead")


def decode_gol_still(inst: dict, n: int, chunk_len: int | None) -> list[list[bool]]:
    e = _root_elems(inst, "StillLife")
    grid = [[_plain_bit(e, f"c_{r}_{c}") for c in range(n)] for r in range(n)]
    verify_gol_still(grid, chunk_len)
    return grid


def verify_ca1d(grid: list[list[bool]], rule: int, wrapped: bool, shifted: int, reversed_bits: bool) -> None:
    states, width = len(grid), len(grid[0])
    bits = [bool((rule >> i) & 1) for i in range(8)]
    if reversed_bits:
        bits = list(reversed(bits))
    for st in range(states):
        require(any(grid[st]) and not all(grid[st]), f"State {st} is trivial")
        if not wrapped:
            require(not grid[st][0] and not grid[st][width - 1], f"State {st} violates zero border")
    for st in range(1, states):
        rng = range(width) if wrapped else range(1, width - 1)
        for i in rng:
            li = (i - 1) % width
            ri = (i + 1) % width
            idx = (int(grid[st - 1][li]) << 2) | (int(grid[st - 1][i]) << 1) | int(grid[st - 1][ri])
            require(grid[st][i] == bits[idx], f"Transition mismatch at st={st}, i={i}")
    rng = range(width) if wrapped else range(1, width - 1)
    for i in rng:
        j = i if shifted == 0 else ((i - 1) % width if wrapped else i - 1) if shifted == 1 else ((i + 1) % width if wrapped else i + 1)
        require(grid[0][i] == grid[states - 1][j], f"Period/shift mismatch at i={i}")
    if states > 2:
        require(grid[0] != grid[1], "Trivial fixed point for states > 2")


def decode_ca1d(inst: dict, states: int, width: int, rule: int, wrapped: bool, shifted: int, reversed_bits: bool) -> list[list[bool]]:
    e = _root_elems(inst, "CA1D")
    grid = [[_plain_bit(e, f"s_{st}_{i}") for i in range(width)] for st in range(states)]
    verify_ca1d(grid, rule, wrapped, shifted, reversed_bits)
    return grid


def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["wave6_case"]

    if case == "verif-kmp-restarts":
        kdir = root / "verification/kmp"
        # 1. Mutation checks (SAT counterexamples) BEFORE UNSAT proofs!
        b_eel = run(kdir / "kmp-restarts-eel-bug.cfr", "eel-bug", 1, False)
        require(len(b_eel) == 1, "Corrupted T[2]=0 must produce counterexample for 'eel'")
        h_eel = decode_kmp_haystack(b_eel[0], 5)
        require(("eel" in h_eel) != kmp_restarts_ref(h_eel, "eel", [-1, 0, 0, 0]),
                f"Bogus eel counterexample: {h_eel}")
        b_coc = run(kdir / "kmp-restarts-cocos-bug.cfr", "cocos-bug", 1, False)
        require(len(b_coc) == 1, "Corrupted T[4]=0 must produce counterexample for 'cocos'")
        h_coc = decode_kmp_haystack(b_coc[0], 7)
        require(("cocos" in h_coc) != kmp_restarts_ref(h_coc, "cocos", [-1, 0, 0, 1, 0, 0]),
                f"Bogus cocos counterexample: {h_coc}")
        # 2. Full bounded equivalence proofs -> UNSAT!
        require(run(kdir / "kmp-restarts-eel-equiv.cfr", "eel-equiv", 1, True) == [],
                "KMP_restarts.c disagreed with brute force on 'eel'!")
        require(run(kdir / "kmp-restarts-cocos-equiv.cfr", "cocos-equiv", 1, True) == [],
                "KMP_restarts.c disagreed with brute force on 'cocos'!")

    elif case == "verif-kmp-restarts-temporal":
        kdir = root / "verification/kmp"
        tr = run(kdir / "kmp-restarts-temporal.cfr", "kmp-temp", 1, False)
        require(len(tr) == 1, "Expected temporal trace finding 'eel' in 'eex eel'")
        states = tr[0].get("states", [])
        require(any(_plain_bit(_root_elems(st, "KmpRun"), "found") and
                    _xor_choice(_root_elems(st, "KmpRun"), "ipos") == "i7" for st in states),
                "Temporal KMP trace did not reach found at i=7")

    elif case == "synth-mmix-mor-64bit":
        mdir = root / "synthesis/mmix-mor"
        # 1. Concrete consistency check: 0xdeadbeef -> 0x6465616462656566 ("deadbeef" little-endian bytes!)
        c = run(mdir / "mor-knuth-consistency.cfr", "cons", 1, False)
        require(len(c) == 1, "Knuth MOR consistency witness missing")
        x = decode_word(c[0], "Mor64", "x_", 32)
        y = decode_word(c[0], "Mor64", "y_s", 64)
        require(x == 0xDEADBEEF, f"Expected x=0xdeadbeef, got {hex(x)}")
        exp_y = sum(ord(f"{(x >> (4*i)) & 0xf:x}") << (8 * i) for i in range(8))
        require(y == exp_y, f"MOR output {hex(y)} != {hex(exp_y)}")
        # 2. Full 64-bit symbolic proof across ALL 2^32 inputs -> UNSAT for BOTH Knuth & check.c alt!
        require(run(mdir / "mor-knuth-64bit-equiv.cfr", "knuth-equiv", 1, True) == [],
                "Knuth MMIX MOR failed on some 32-bit input!")
        require(run(mdir / "mor-alt-64bit-equiv.cfr", "alt-equiv", 1, True) == [],
                "check.c alternative MMIX MOR failed on some 32-bit input!")

    elif case == "synth-mmix-mor-sketch":
        mdir = root / "synthesis/mmix-mor"
        sols = run(mdir / "mor-sketch-byte.cfr", "sketch", 16, True)
        require(len(sols) >= 1, "Expected synthesized MMIX MOR byte sketch")
        found = set()
        for s in sols:
            e = _root_elems(s, "MorSketch")
            cb, d4, eb = _int_val(e, "cByte"), _int_val(e, "dRow4"), _int_val(e, "eByte")
            for n in range(16):
                t = n + cb
                require(0 <= t <= 255, "Carry overflow into next byte")
                out = t + eb + (d4 if ((t >> 4) & 1) else 0)
                asc = (0x30 + n) if n <= 9 else (0x61 + n - 10)
                require(out == asc, f"Sketch {(cb, d4, eb)} failed at nibble {n}: {out} != {asc}")
            found.add((cb, d4, eb))
        require((0x06, 0x27, 0x2A) in found, f"Knuth's (0x06, 0x27, 0x2a) missing from {found}")

    elif case == "ca-gol-still-20x20":
        cdir = root / "cellular-automata"
        w2 = run(cdir / "gol-still-20x20-sl2.cfr", "sl2-20x20", 1, False)
        require(len(w2) == 1, "Expected valid 20x20 SL2 still life")
        decode_gol_still(w2[0], 20, None)
        w3 = run(cdir / "gol-still-20x20-sl3.cfr", "sl3-20x20", 1, False)
        require(len(w3) == 1, "Expected valid 20x20 SL3 chunk-dense still life")
        decode_gol_still(w3[0], 20, 3)

    elif case == "ca-1d-unwrapped-periods":
        cdir = root / "cellular-automata"
        w1 = run(cdir / "ca1d-unwrapped-rule110-p3.cfr", "r110-unwrap", 1, False)
        require(len(w1) == 1, "Expected unwrapped Rule 110 period-2 oscillator")
        decode_ca1d(w1[0], 3, 15, 110, False, 0, False)
        w2 = run(cdir / "ca1d-unwrapped-rule51-p3.cfr", "r51-unwrap", 1, False)
        require(len(w2) == 1, "Expected unwrapped Rule 51 period-2 oscillator")
        decode_ca1d(w2[0], 3, 15, 51, False, 0, False)
        require(run(cdir / "ca1d-unwrapped-rule90-p3-unsat.cfr", "r90-unwrap-unsat", 1, True) == [],
                "Unwrapped zero-border Rule 90 period-2 on width 15 must be UNSAT")
        w3 = run(cdir / "ca1d-wrapped-rule184-p4.cfr", "r184-p4", 1, False)
        require(len(w3) == 1, "Expected wrapped Rule 184 period-3 cycle")
        decode_ca1d(w3[0], 4, 15, 184, True, 0, False)
        w4 = run(cdir / "ca1d-wrapped-rule110-p4-src.cfr", "r110-p4", 1, False)
        require(len(w4) == 1, "Expected wrapped source-reversed Rule 110 period-3 cycle")
        decode_ca1d(w4[0], 4, 15, 110, True, 0, True)

    else:
        raise AssertionError(f"Unknown wave6 case: {case}")
