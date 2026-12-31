"""Independent oracles, strict decoders, and workload checker for Chapter 16 (Toy Decompiler)."""
from __future__ import annotations

from pathlib import Path
from harness.common import named, require

MASK16 = (1 << 16) - 1
MASK32 = (1 << 32) - 1
MASK64 = (1 << 64) - 1


# ---------------------------------------------------------------------------
# Independent reference semantics
# ---------------------------------------------------------------------------

def fahr_to_celsius(f: int) -> tuple[int, int]:
    num = (f - 32) * 5
    # Truncating division/remainder (matches C/Clafer for nonnegative num)
    q = int(num / 9) if num >= 0 else -((-num) // 9)
    r = num - 9 * q
    return q, r


def align2grain16(i: int, grain: int) -> int:
    return ((i + grain - 1) & ~(grain - 1)) & MASK16


def div_by_mult_64(x: int, magic: int, shift: int) -> int:
    return (x * magic) >> shift


# ---------------------------------------------------------------------------
# Strict Decoders
# ---------------------------------------------------------------------------

def _prob_elems(inst: dict) -> dict:
    roots = named(inst.get("elements", []))
    require("Problem" in roots, "Missing Problem root")
    return named(roots["Problem"].get("elements", []))


def _int_val(elems: dict, name: str) -> int:
    require(name in elems, f"Missing integer {name}")
    node = elems[name]
    require(type(node.get("value")) is int and not node.get("elements"), f"Invalid integer {name}")
    return node["value"]


def _plain_bit(elems: dict, name: str) -> bool:
    if name not in elems:
        return False
    node = elems[name]
    require("value" not in node and not node.get("elements"), f"Bit {name} must be plain presence")
    return True


def _bits_val(elems: dict, prefix: str, width: int) -> int:
    return sum((1 << k) for k in range(width) if _plain_bit(elems, f"{prefix}{k}"))


def decode_fahr(inst: dict) -> tuple[int, int, int]:
    elems = _prob_elems(inst)
    arg1 = _int_val(elems, "arg1")
    rax = _int_val(elems, "rax")
    rdx = _int_val(elems, "rdx")
    require((rax, rdx) == fahr_to_celsius(arg1), f"fahr_to_celsius({arg1}) mismatch: got {(rax, rdx)}")
    return arg1, rax, rdx


def decode_align2grain(inst: dict) -> tuple[int, int, int]:
    elems = _prob_elems(inst)
    i = _bits_val(elems, "i", 16)
    sh_sub = named(elems["shift"].get("elements", []))
    require(len(sh_sub) == 1, "Expected single shift bit")
    k = int(next(iter(sh_sub))[1:])
    grain = 1 << k
    res = _bits_val(elems, "res", 16)
    return i, grain, res


def decode_div_mult(inst: dict, divisor: int, magic: int, shift: int) -> tuple[int, int, int]:
    elems = _prob_elems(inst)
    x = _int_val(elems, "x")
    qd = _int_val(elems, "q_div")
    qm = _int_val(elems, "q_mul")
    rm = _int_val(elems, "r_mul")
    require(0 <= x <= MASK64, f"x out of uint64 range: {x}")
    require(qd == x // divisor, f"q_div mismatch for x={x}")
    require(qm == div_by_mult_64(x, magic, shift) and x * magic == qm * (1 << shift) + rm and 0 <= rm < (1 << shift),
            f"Euclidean division mismatch for x={x}")
    return x, qd, qm


def decode_rewrite_temporal(trace: dict) -> tuple[int, list[int]]:
    states = trace.get("states", [])
    require(len(states) >= 4, f"Expected >= 4 rewrite ticks, got {len(states)}")
    r0 = named(states[0].get("elements", []))
    x = _int_val(r0, "x")
    vals = []
    expected_stages = ("raw", "step1", "step2", "reduced")
    for t, st_name in enumerate(expected_stages):
        rt = named(states[t].get("elements", []))
        stage = named(rt["stage"].get("elements", []))
        require(set(stage) == {st_name}, f"Expected stage {st_name} at tick {t}, got {set(stage)}")
        v = _int_val(rt, "val")
        require(v == (x + 2) % 256, f"Rewrite value drifted at tick {t}: {v} != {(x + 2) % 256}")
        vals.append(v)
    return x, vals


# ---------------------------------------------------------------------------
# Workload Dispatcher
# ---------------------------------------------------------------------------

def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["td_case"]
    tdir = root / "toy-decompiler"

    if case == "td-fahr-celsius":
        b = run(tdir / "simple/fahr-boiling.cfr", "boiling", 2, True)
        require(len(b) == 1 and decode_fahr(b[0]) == (212, 100, 0), "212F -> 100C rem 0 failed")
        bd = run(tdir / "simple/fahr-body.cfr", "body", 2, True)
        require(len(bd) == 1 and decode_fahr(bd[0]) == (98, 36, 6), "98F -> 36C rem 6 failed")
        inv = run(tdir / "simple/fahr-inverse-100.cfr", "inverse-100", 8, True)
        got = {decode_fahr(x)[0] for x in inv}
        require(len(inv) == 2 and got == {212, 213}, f"Expected {212, 213} for 100C, got {got}")

    elif case == "td-align2grain":
        c = run(tdir / "simple/align2grain-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1 and decode_align2grain(c[0]) == (100, 16, 112), "align2grain(100, 16) != 112")
        require(run(tdir / "simple/align2grain-equiv.cfr", "equiv", 1, True) == [],
                "align2grain 16-bit equivalence failed!")
        mut = run(tdir / "simple/align2grain-mutated.cfr", "mutated", 1, False)
        require(len(mut) == 1, "Mutated align2grain must produce counterexample")
        i, grain, res = decode_align2grain(mut[0])
        require(res != align2grain16(i, grain), "Mutated align2grain witness matched reference!")

    elif case == "td-compiler-opts":
        require(run(tdir / "opts/opt-add2-mul8.cfr", "add2-mul8", 1, True) == [], "add2 == x*8 failed!")
        require(run(tdir / "opts/opt-mul31-gcc.cfr", "mul31", 1, True) == [], "mul31_GCC failed!")
        m31 = run(tdir / "opts/opt-mul31-mutated.cfr", "mul31-mut", 1, False)
        require(len(m31) == 1, "Mutated mul31 (x*30) must produce counterexample")
        require(run(tdir / "opts/opt-and-by-shifts.cfr", "and-shifts", 1, True) == [], "AND_by_shifts2 failed!")
        mas = run(tdir / "opts/opt-and-by-shifts-mutated.cfr", "and-shifts-mut", 1, False)
        require(len(mas) == 1, "Mutated AND_by_shifts2 must produce counterexample")
        require(run(tdir / "opts/opt-demorgan-xor.cfr", "demorgan-xor", 1, True) == [], "De_Morgan/XOR1 failed!")

    elif case == "td-div-by-mult-64":
        for d, magic, sh in (
            (10, 0xCCCCCCCCCCCCCCCD, 67),
            (17, 0xF0F0F0F0F0F0F0F1, 68),
            (1234, 0x6A37991A23AEAD6F, 73),
        ):
            c = run(tdir / f"div-mult/div-mult-{d}-consistency.cfr", f"cons-{d}", 2, True)
            require(len(c) == 1 and decode_div_mult(c[0], d, magic, sh) == (d * 10, 10, 10),
                    f"div-mult-{d} consistency failed")
            require(run(tdir / f"div-mult/div-mult-{d}-equiv.cfr", f"equiv-{d}", 1, True) == [],
                    f"div-mult-{d} 64-bit equivalence failed!")
            mut = run(tdir / f"div-mult/div-mult-{d}-mutated.cfr", f"mut-{d}", 1, False)
            require(len(mut) == 1, f"Mutated div-mult-{d} (magic-1) must yield counterexample")
            x, qd, qm = decode_div_mult(mut[0], d, magic - 1, sh)
            require(qd != qm, f"Mutated div-mult-{d} witness did not disagree")
        bug = run(tdir / "div-mult/div-mult-10-source-smt-bug.cfr", "smt-bug", 2, True)
        require(len(bug) == 1 and _int_val(_prob_elems(bug[0]), "q_div") == 1, "Source SMT bug witness failed")

    elif case == "td-deobf-bitwise":
        require(run(tdir / "deobf/deobf-xor-chains.cfr", "xor-chains", 1, True) == [], "t9/t7 XOR chains failed!")
        require(run(tdir / "deobf/deobf-aha-nop-and-add2.cfr", "aha-nop-add2", 1, True) == [], "aha! deobf failed!")
        require(run(tdir / "deobf/deobf-fahr-absorption.cfr", "fahr-abs", 1, True) == [], "fahr absorption failed!")
        mut = run(tdir / "deobf/deobf-fahr-absorption-mutated.cfr", "fahr-abs-mut", 1, False)
        require(len(mut) == 1, "Mutated absorption must produce counterexample")

    elif case == "td-rewrite-temporal":
        c = run(tdir / "deobf/rewrite-temporal-consistency.cfr", "consistency", 1, False)
        require(len(c) == 1 and decode_rewrite_temporal(c[0]) == (255, [1, 1, 1, 1]),
                "Temporal rewrite wrap-around consistency failed")
        require(run(tdir / "deobf/rewrite-temporal-equiv.cfr", "equiv", 1, True) == [],
                "Temporal rewrite value-preservation proof failed!")

    elif case == "td-t5-obf-equiv":
        c = run(tdir / "tests-equiv/t5-obf-int-consistency.cfr", "int-cons", 2, True)
        require(len(c) == 1 and _int_val(_prob_elems(c[0]), "rax") == 17, "t5_obf int consistency failed")
        require(run(tdir / "tests-equiv/t5-obf-int-equiv.cfr", "int-equiv", 1, True) == [], "t5_obf int equiv failed!")
        mut = run(tdir / "tests-equiv/t5-obf-int-mutated.cfr", "int-mut", 1, False)
        require(len(mut) == 1, "Mutated t5_obf must produce counterexample")
        if run.backend != "choco":
            require(run(tdir / "tests-equiv/t5-obf-bits32-equiv.cfr", "bits32-equiv", 1, True) == [],
                    "t5_obf 32-bit wrapping equiv failed!")

    elif case == "td-eval-aha-boundary":
        sols = run(tdir / "tests-equiv/aha-boundary-neg16.cfr", "enum", 8, True)
        got = {_bits_val(_prob_elems(s), "x", 16) for s in sols}
        require(len(sols) == 2 and got == {0x0000, 0x8000}, f"Expected unique boundary counterexamples 0 & 0x8000, got {got}")

    else:
        raise AssertionError(f"Unknown toy-decompiler case: {case}")
