"""Independent oracles, strict decoders, and workload checker for Chapter 14 remaining (GCD, LCM, fanout faults)."""
from __future__ import annotations

import importlib.util
import math
from pathlib import Path
from harness.common import named, require


def _load_fanout_module(root: Path):
    spec = importlib.util.spec_from_file_location("fanout_generate", root / "circuit-tests/fanout_generate.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _root_elems(inst: dict, name: str = "Problem") -> dict:
    roots = named(inst.get("elements", []))
    require(name in roots, f"Missing root clafer {name}")
    return named(roots[name].get("elements", []))


def _int_val(elems: dict, name: str) -> int:
    require(name in elems, f"Missing integer {name}")
    node = elems[name]
    require(type(node.get("value")) is int and not node.get("elements"), f"Invalid integer {name}")
    return node["value"]


def decode_gcd_pair(inst: dict, a: int, b: int) -> tuple[int, int, int]:
    e = _root_elems(inst)
    x, y, g = _int_val(e, "x"), _int_val(e, "y"), _int_val(e, "g")
    require(g >= 1 and x * g == a and y * g == b, f"Invalid GCD({a},{b}) tuple {(x, y, g)}")
    return x, y, g


def decode_gcd_triple(inst: dict, a: int, b: int, c: int) -> tuple[int, int, int, int]:
    e = _root_elems(inst)
    x, y, z, g = _int_val(e, "x"), _int_val(e, "y"), _int_val(e, "z"), _int_val(e, "g")
    require(g >= 1 and x * g == a and y * g == b and z * g == c, f"Invalid GCD({a},{b},{c}) tuple {(x, y, z, g)}")
    return x, y, z, g


def decode_lcm_pair(inst: dict, a: int, b: int, has_xy: bool = True) -> tuple[int, ...]:
    e = _root_elems(inst)
    lcm = _int_val(e, "lcm")
    require(lcm >= 1 and lcm % a == 0 and lcm % b == 0, f"Invalid LCM({a},{b}): {lcm}")
    if has_xy:
        x, y = _int_val(e, "x"), _int_val(e, "y")
        require(a * x == lcm and b * y == lcm, f"Invalid LCM factors {(x, y, lcm)}")
        return x, y, lcm
    return (lcm,)


def decode_trial_set(inst: dict) -> frozenset[int]:
    roots = named(inst.get("elements", []))
    picked = []
    for name in roots:
        if name.startswith("t") and name[1:].isdigit():
            idx = int(name[1:])
            require(0 <= idx < 32, f"Out-of-range trial {name}")
            picked.append(idx)
    return frozenset(picked)


def check_fanout_suite(suite: frozenset[int], root: Path) -> None:
    mod = _load_fanout_module(root)
    detectable, undetectable = mod.fanout_fault_detectors()
    require(undetectable == [("s->q", 1)], "Unexpected undetectable fanout fault set")
    for fault, det in detectable.items():
        require(any(v in suite for v in det), f"Suite {sorted(suite)} misses fanout fault {fault}")


def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["maxsat_extra_case"]
    gdir = root / "gcd-lcm"
    cdir = root / "circuit-tests"

    if case == "maxsat-gcd-14-8":
        feas = run(gdir / "gcd-14-8-feasible.cfr", "feasible", 8, True)
        got = {decode_gcd_pair(x, 14, 8) for x in feas}
        require(len(feas) == 2 and got == {(14, 8, 1), (7, 4, 2)}, f"GCD(14,8) feasible mismatch: {got}")
        opt = run(gdir / "gcd-14-8-optimize.cfr", "optimize", 4, True)
        require(len(opt) == 1 and decode_gcd_pair(opt[0], 14, 8) == (7, 4, 2),
                f"GCD(14,8) optimum must be (7,4,2), got {[decode_gcd_pair(x, 14, 8) for x in opt]}")
        require(run(gdir / "gcd-14-8-above2-unsat.cfr", "above2", 1, True) == [], "GCD(14,8) > 2 must be UNSAT")

    elif case == "maxsat-gcd-300":
        feas = run(gdir / "gcd-300-feasible.cfr", "feasible", 8, True)
        got = {decode_gcd_triple(x, 300, 333, 900) for x in feas}
        require(len(feas) == 2 and got == {(300, 333, 900, 1), (100, 111, 300, 3)},
                f"GCD(300,333,900) feasible mismatch: {got}")
        opt = run(gdir / "gcd-300-optimize.cfr", "optimize", 4, True)
        require(len(opt) == 1 and decode_gcd_triple(opt[0], 300, 333, 900) == (100, 111, 300, 3),
                f"GCD(300,333,900) optimum mismatch")
        require(run(gdir / "gcd-300-above3-unsat.cfr", "above3", 1, True) == [], "GCD(300,333,900) > 3 must be UNSAT")

    elif case == "maxsat-gcd-alloy":
        # Non-optimizing backend (Alloy): complete enumeration + above-optimum UNSAT for GCD(14, 8)
        # (GCD(300, 333, 900) 11-bit multiplication exceeds Alloy's 60s SAT bitblasting budget).
        f1 = run(gdir / "gcd-14-8-feasible.cfr", "gcd14-feas", 8, True)
        require({decode_gcd_pair(x, 14, 8) for x in f1} == {(14, 8, 1), (7, 4, 2)}, "Alloy GCD(14,8) mismatch")
        require(run(gdir / "gcd-14-8-above2-unsat.cfr", "gcd14-above2", 1, True) == [], "Alloy GCD(14,8)>2 SAT!")

    elif case == "maxsat-lcm-4-6":
        feas = run(gdir / "lcm-4-6-feasible.cfr", "feasible", 16, True)
        got = {decode_lcm_pair(x, 4, 6, True) for x in feas}
        expected = {(3 * k, 2 * k, 12 * k) for k in range(1, 6)}
        require(len(feas) == 5 and got == expected, f"LCM(4,6) <= 60 feasible mismatch: {got}")
        opt = run(gdir / "lcm-4-6-optimize.cfr", "optimize", 4, True)
        require(len(opt) == 1 and decode_lcm_pair(opt[0], 4, 6, True) == (3, 2, 12),
                f"LCM(4,6) optimum must be (3,2,12)")
        opt_mod = run(gdir / "lcm-4-6-mod-optimize.cfr", "mod-optimize", 4, True)
        require(len(opt_mod) == 1 and decode_lcm_pair(opt_mod[0], 4, 6, False) == (12,),
                f"LCM(4,6) modulo optimum must be 12")
        require(run(gdir / "lcm-4-6-below12-unsat.cfr", "below12", 1, True) == [], "LCM(4,6) < 12 must be UNSAT")

    elif case == "maxsat-lcm-alloy":
        feas = run(gdir / "lcm-4-6-feasible.cfr", "feasible", 16, True)
        got = {decode_lcm_pair(x, 4, 6, True) for x in feas}
        require(got == {(3 * k, 2 * k, 12 * k) for k in range(1, 6)}, f"Alloy LCM(4,6) mismatch: {got}")
        require(run(gdir / "lcm-4-6-below12-unsat.cfr", "below12", 1, True) == [], "Alloy LCM(4,6) < 12 SAT!")

    elif case == "circuit-fanout-optimize":
        cons = run(cdir / "fanout-sq1-consistency.cfr", "sq1-cons", 1, False)
        require(len(cons) == 1, "Expected local activation witness for s->q stuck-at-1")
        require(run(cdir / "fanout-sq1-undetectable.cfr", "sq1-undet", 1, True) == [],
                "s->q stuck-at-1 should be proved undetectable!")
        require(run(cdir / "fanout-four-unsat.cfr", "four-unsat", 1, True) == [],
                "4 tests must not cover all 99 detectable fanout faults!")
        opt = run(cdir / "fanout-optimize.cfr", "optimize", 4, False)
        require(len(opt) >= 1, "Expected optimal 5-test fanout suite")
        for s in opt:
            suite = decode_trial_set(s)
            require(len(suite) == 5, f"Optimal fanout suite must have size 5, got {len(suite)}: {sorted(suite)}")
            check_fanout_suite(suite, root)

    elif case == "circuit-fanout-five":
        cons = run(cdir / "fanout-sq1-consistency.cfr", "sq1-cons", 1, False)
        require(len(cons) == 1, "Expected local activation witness for s->q stuck-at-1")
        require(run(cdir / "fanout-sq1-undetectable.cfr", "sq1-undet", 1, True) == [],
                "s->q stuck-at-1 should be proved undetectable!")
        require(run(cdir / "fanout-four-unsat.cfr", "four-unsat", 1, True) == [],
                "4 tests must not cover all 99 detectable fanout faults!")
        five = run(cdir / "fanout-five.cfr", "five", 4, False)
        require(len(five) >= 1, "Expected 5-test fanout suite")
        for s in five:
            suite = decode_trial_set(s)
            require(len(suite) == 5, f"Fanout suite size mismatch: {len(suite)}")
            check_fanout_suite(suite, root)

    else:
        raise AssertionError(f"Unknown maxsat_extra case: {case}")
