"""Independent oracles, strict decoders, and workload checker for Chapter 23 (Toy Solvers)."""
from __future__ import annotations

import itertools
import math
from pathlib import Path
from harness.common import named, require

BINSEARCH_ARRAY = [
    335, 481, 668, 1169, 1288, 1437, 1485, 1523,
    1839, 2058, 2537, 2585, 2698, 2722, 3245, 3675,
    4067, 4139, 4356, 4599, 5578, 6334, 6751, 7244,
    7845, 8220, 8272, 8296, 8297, 8358, 9138, 9650,
]


# ---------------------------------------------------------------------------
# Independent reference semantics
# ---------------------------------------------------------------------------

def popcnt4_solutions() -> set[tuple[int, ...]]:
    return {c for c in itertools.combinations(range(1, 9), 4)}


def factor_pairs(n: int) -> set[tuple[int, int]]:
    return {(a, n // a) for a in range(2, math.isqrt(n) + 1) if n % a == 0 and n // a < 256}


def adder4_solutions(target: int = 4) -> set[tuple[int, int]]:
    return {(a, b) for a in range(16) for b in range(16) if (a + b) % 16 == target}


def common_divisors(nums: tuple[int, ...]) -> set[int]:
    g = math.gcd(*nums)
    return {d for d in range(1, g + 1) if g % d == 0}


def barrel_shifter_solutions(direction: str, mask: int = 0xF1110100, target: int = 0x12345678) -> set[tuple[int, int]]:
    out = set()
    for b in range(32):
        if direction == "shl":
            if (target & ((1 << b) - 1)) != 0:
                continue
            low = target >> b
            # Top b bits shifted out can be arbitrary if unmasked by `mask`
            free_bits = [k for k in range(32 - b, 32) if not ((mask >> k) & 1)]
            if (low & mask) != 0:
                continue
            for combo in itertools.product((0, 1), repeat=len(free_bits)):
                a = low | sum(bit << k for bit, k in zip(combo, free_bits))
                if ((a << b) & 0xFFFFFFFF) == target and (a & mask) == 0:
                    out.add((a, b))
        elif direction == "shr":
            if target >= (1 << (32 - b)):
                continue
            high = (target << b) & 0xFFFFFFFF
            if (high & mask) != 0:
                continue
            free_bits = [k for k in range(b) if not ((mask >> k) & 1)]
            for combo in itertools.product((0, 1), repeat=len(free_bits)):
                a = high | sum(bit << k for bit, k in zip(combo, free_bits))
                if (a >> b) == target and (a & mask) == 0:
                    out.add((a, b))
        else:
            raise ValueError(direction)
    return out


# ---------------------------------------------------------------------------
# Strict Decoders
# ---------------------------------------------------------------------------

def _prob_elems(inst: dict) -> dict:
    roots = named(inst.get("elements", []))
    require("Problem" in roots, "Missing Problem root")
    return named(roots["Problem"].get("elements", []))


def _plain_bit(elems: dict, name: str) -> bool:
    if name not in elems:
        return False
    node = elems[name]
    require("value" not in node and not node.get("elements"), f"Bit {name} must be plain presence")
    return True


def _bits_val(elems: dict, prefix: str, width: int) -> int:
    return sum((1 << k) for k in range(width) if _plain_bit(elems, f"{prefix}{k}"))


def _int_val(elems: dict, name: str) -> int:
    require(name in elems, f"Missing integer {name}")
    node = elems[name]
    require(type(node.get("value")) is int and not node.get("elements"), f"Invalid integer {name}")
    return node["value"]


def decode_popcnt4(inst: dict, grouped: bool) -> tuple[int, ...]:
    elems = _prob_elems(inst)
    src = named(elems["bits"].get("elements", [])) if grouped else elems
    chosen = tuple(i for i in range(1, 9) if _plain_bit(src, f"x{i}"))
    require(len(chosen) == 4, f"POPCNT4 must have exactly 4 bits, got {chosen}")
    return chosen


def decode_factor8(inst: dict, target: int) -> tuple[int, int]:
    elems = _prob_elems(inst)
    a = _bits_val(elems, "a", 8)
    b = _bits_val(elems, "b", 8)
    require(2 <= a <= b < 256 and a * b == target, f"Invalid 8-bit factorization {(a, b)} for {target}")
    return a, b


def decode_adder4(inst: dict) -> tuple[int, int]:
    elems = _prob_elems(inst)
    a = _bits_val(elems, "a", 4)
    b = _bits_val(elems, "b", 4)
    s = _bits_val(elems, "sum", 4)
    require(s == (a + b) % 16 == 4, f"4-bit adder mismatch: {a} + {b} = {s}")
    return a, b


def decode_adder4_modular(inst: dict) -> tuple[int, int]:
    roots = named(inst.get("elements", []))
    require(set(roots) == {"adder"}, f"Unexpected modular adder roots: {set(roots)}")
    elems = named(roots["adder"].get("elements", []))
    for key in ("a", "b", "out"):
        require(key in elems, f"Missing Word<4> child {key}")
    a = _bits_val(named(elems["a"].get("elements", [])), "b_", 4)
    b = _bits_val(named(elems["b"].get("elements", [])), "b_", 4)
    s = _bits_val(named(elems["out"].get("elements", [])), "b_", 4)
    cout = int(_plain_bit(elems, "carryOut"))
    require(s + 16 * cout == a + b and s == 4,
            f"Modular 4-bit adder mismatch: {a} + {b} = {s} (carry {cout})")
    carry = 0
    for k in range(4):
        stage = named(elems[f"stage_{k}"].get("elements", []))
        ak = (a >> k) & 1
        bk = (b >> k) & 1
        require(int(_plain_bit(stage, "a")) == ak and int(_plain_bit(stage, "b")) == bk,
                f"Stage stage_{k} inputs mismatch")
        require(int(_plain_bit(stage, "carryIn")) == carry, f"Stage stage_{k} carryIn mismatch")
        sk = ak ^ bk ^ carry
        carry = (ak & bk) | (carry & (ak ^ bk))
        require(int(_plain_bit(stage, "sumOut")) == sk and int(_plain_bit(stage, "carryOut")) == carry,
                f"Stage stage_{k} outputs mismatch")
    require(cout == carry, "Top-level carryOut mismatch")
    return a, b


def decode_gcd(inst: dict) -> tuple[int, int, int, int]:
    elems = _prob_elems(inst)
    x = _int_val(elems, "x")
    y = _int_val(elems, "y")
    z = _int_val(elems, "z")
    g = _int_val(elems, "gcd")
    require(g >= 1 and x * g == 861 and y * g == 3969 and z * g == 840,
            f"Invalid GCD tuple {(x, y, z, g)}")
    return x, y, z, g


def decode_barrel_shifter(inst: dict, direction: str, masked: bool) -> tuple[int, int]:
    elems = _prob_elems(inst)
    a = _bits_val(elems, "a", 32)
    b = _bits_val(elems, "b", 5)
    b_hi = _plain_bit(elems, "b_hi")
    out = _bits_val(elems, "out", 32)
    require(not b_hi and out == 0x12345678, f"Invalid shifter output {hex(out)}, b_hi={b_hi}")
    if masked:
        require((a & 0xF1110100) == 0, f"Masked bits set in a={hex(a)}")
    expected = ((a << b) & 0xFFFFFFFF) if direction == "shl" else (a >> b)
    require(expected == 0x12345678, f"Shifter ({direction}) mismatch: {hex(a)} op {b} = {hex(expected)}")
    return a, b


def decode_popsicles_step(inst: dict) -> tuple[int, int, int, int]:
    elems = _prob_elems(inst)
    a = _int_val(elems, "a")
    b = _int_val(elems, "b")
    c = _int_val(elems, "c")
    val = _int_val(elems, "val")
    vbits = _bits_val(elems, "v", 4)
    require(a + 2 * b + 3 * c == 8 and val == a + 3 * b + 5 * c == vbits,
            f"Invalid popsicles tuple {(a, b, c, val, vbits)}")
    return a, b, c, val


def decode_binsearch_temporal(trace: dict) -> tuple[int, list[int]]:
    states = trace.get("states", [])
    require(len(states) >= 6, f"Expected >= 6 binsearch ticks, got {len(states)}")
    r0 = named(states[0].get("elements", []))
    target_k = _bits_val(named(r0["Target"].get("elements", [])), "k", 5)
    history = []
    cur = 0
    for t in range(6):
        rt = named(states[t].get("elements", []))
        st_elems = named(rt["step"].get("elements", []))
        require(set(st_elems) == {f"s{t}"}, f"Expected step s{t}, got {set(st_elems)}")
        idx = _bits_val(named(rt["Idx"].get("elements", [])), "b", 5)
        require(idx == cur, f"Binsearch idx mismatch at tick {t}: got {idx} expected {cur}")
        history.append(idx)
        if t < 5:
            bit = 4 - t
            probe = cur | (1 << bit)
            if BINSEARCH_ARRAY[probe] <= BINSEARCH_ARRAY[target_k]:
                cur = probe
    require(history[-1] == target_k, f"Binsearch ended at {history[-1]} != {target_k}")
    return target_k, history


# ---------------------------------------------------------------------------
# Workload Dispatcher
# ---------------------------------------------------------------------------

def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["solver_case"]
    sdir = root / "solvers"

    if case == "solver-popcnt4-cnf":
        expected = popcnt4_solutions()
        s_cnf = run(sdir / "popcnt4/popcnt4-cnf.cfr", "cnf", 80, True)
        got_cnf = {decode_popcnt4(x, grouped=False) for x in s_cnf}
        require(len(s_cnf) == 70 and got_cnf == expected, f"POPCNT4 CNF expected 70 solutions, got {len(s_cnf)}")
        s_card = run(sdir / "popcnt4/popcnt4-card.cfr", "card", 80, True)
        got_card = {decode_popcnt4(x, grouped=True) for x in s_card}
        require(len(s_card) == 70 and got_card == expected, f"POPCNT4 card expected 70 solutions, got {len(s_card)}")
        require(run(sdir / "popcnt4/popcnt4-equiv.cfr", "equiv", 1, True) == [], "POPCNT4 CNF != #bits=4!")

    elif case == "solver-satwl-factor8":
        s221 = run(sdir / "sat-wl/factor8-221.cfr", "f221", 8, True)
        got221 = {decode_factor8(x, 221) for x in s221}
        require(len(s221) == 1 and got221 == {(13, 17)}, f"factor8(221) mismatch: {got221}")
        s210 = run(sdir / "sat-wl/factor8-210.cfr", "f210", 16, True)
        got210 = {decode_factor8(x, 210) for x in s210}
        require(len(s210) == 7 and got210 == factor_pairs(210), f"factor8(210) mismatch: {got210}")
        require(run(sdir / "sat-wl/factor8-251-prime.cfr", "f251", 1, True) == [], "Prime 251 factored!")

    elif case == "solver-mk85-adder4":
        sols = run(sdir / "mk85/adder4-bvadd4.cfr", "bvadd4", 32, True)
        got = {decode_adder4(x) for x in sols}
        require(len(sols) == 16 and got == adder4_solutions(4), f"adder4 expected 16 solutions, got {len(sols)}")
        require(run(sdir / "mk85/adder4-equiv.cfr", "equiv", 1, True) == [], "adder4 Tseitin != (a+b)%16!")
        mod_sols = run(sdir / "mk85/adder4-modular.cfr", "modular", 32, True)
        mod_got = {decode_adder4_modular(x) for x in mod_sols}
        require(len(mod_sols) == 16 and mod_got == adder4_solutions(4),
                f"adder4 modular expected 16 solutions, got {len(mod_sols)}")

    elif case == "solver-mk85-gcd-opt":
        feas = run(sdir / "mk85/gcd-feasible.cfr", "feasible", 16, True)
        divs = {decode_gcd(x)[3] for x in feas}
        require(len(feas) == 4 and divs == common_divisors((861, 3969, 840)), f"GCD divisors mismatch: {divs}")
        opt = run(sdir / "mk85/gcd-optimize.cfr", "optimize", 4, True)
        require(len(opt) == 1 and decode_gcd(opt[0]) == (41, 189, 40, 21), "GCD optimum must be unique 21")
        require(run(sdir / "mk85/gcd-above-21-unsat.cfr", "above-21", 1, True) == [], "GCD > 21 must be UNSAT")

    elif case == "solver-mk85-barrel-shifter":
        sols = run(sdir / "mk85/shifter-shl-masked.cfr", "shl-masked", 8, True)
        got = {decode_barrel_shifter(x, "shl", masked=True) for x in sols}
        require(len(sols) == 1 and got == {(0x02468ACF, 3)}, f"Barrel shifter bvshl mismatch: {got}")
        cons = run(sdir / "mk85/shifter-shr-consistency.cfr", "shr-cons", 4, True)
        got_cons = {decode_barrel_shifter(x, "shr", masked=False) for x in cons}
        require(len(cons) == 2 and got_cons == {(0x2468ACF0, 1), (0x2468ACF1, 1)},
                f"Unmasked bvlshr consistency mismatch: {got_cons}")
        require(run(sdir / "mk85/shifter-shr-prose-unsat.cfr", "shr-unsat", 1, True) == [],
                "Prose a>>b with mask must be UNSAT")

    elif case == "solver-mk85-maxsmt-popsicles":
        s3 = run(sdir / "mk85/maxsmt-step-b3.cfr", "b3", 1, False)
        require(len(s3) == 1 and decode_popsicles_step(s3[0])[3] >= 8, "Step b3=1 should be SAT")
        s2 = run(sdir / "mk85/maxsmt-step-b2.cfr", "b2", 1, False)
        require(len(s2) == 1 and decode_popsicles_step(s2[0])[3] >= 12, "Step b3=1,b2=1 should be SAT")
        require(run(sdir / "mk85/maxsmt-step-b1-unsat.cfr", "b1-unsat", 1, True) == [],
                "Step b3=1,b2=1,b1=1 must be UNSAT")
        s0 = run(sdir / "mk85/maxsmt-step-b0-final.cfr", "b0-final", 4, True)
        require(len(s0) == 1 and decode_popsicles_step(s0[0]) == (0, 1, 2, 13),
                "Final LEXSAT step must uniquely yield (0,1,2, val=13)")

    elif case == "solver-mk85-binsearch-temporal":
        c = run(sdir / "mk85/binsearch-temporal-consistency.cfr", "consistency", 1, False)
        require(len(c) == 1, "Expected binsearch consistency trace")
        require(decode_binsearch_temporal(c[0]) == (13, [0, 0, 8, 12, 12, 13]),
                "binsearch(2722) temporal trace mismatch")
        require(run(sdir / "mk85/binsearch-temporal-equiv.cfr", "equiv", 1, True) == [],
                "binsearch.c failed for some target in 0..31!")

    else:
        raise AssertionError(f"Unknown toy-solver case: {case}")
