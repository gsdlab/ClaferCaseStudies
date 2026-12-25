"""Independent oracles, strict decoders, and workload checker for Chapter 3 remaining items."""
from __future__ import annotations

from fractions import Fraction
import importlib.util
from pathlib import Path

from harness.common import named, require


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Independent reference semantics
# ---------------------------------------------------------------------------

def taocp_ex15_solutions() -> set[tuple[int, int]]:
    return {
        (a, b)
        for a in range(16)
        for b in range(16)
        if all(((((x + a) & 15) ^ b) - a) & 15 == ((((x - a) & 15) ^ b) + a) & 15 for x in range(16))
    }


def chekhov_cloth_ref() -> tuple[int, int]:
    # blue + black = 138, 5*blue + 3*black = 540 => 2*blue = 126 => blue = 63, black = 75
    return (63, 75)


SPREADSHEET_TEST1_REF = {
    "A0": 1, "A1": 0, "A2": 135, "A3": 82041,
    "B0": 123, "B1": 10, "B2": 12, "B3": 11,
    "C0": 667, "C1": 11, "C2": 1342, "C3": 83383,
}

LZCNT32_TABLE = [
    -1, 31,  8, 30, -1,  7, -1, -1, 29, -1, 26,  6, -1, -1,  2, -1,
    -1, 28, -1, -1, -1, 19, 25, -1,  5, -1, 17, -1, 23, 14,  1, -1,
     9, -1, -1, -1, 27, -1,  3, -1, -1, -1, 20, -1, 18, 24, 15, 10,
    -1, -1,  4, -1, 21, -1, 16, 11, -1, 22, -1, 12, 13, -1,  0, -1,
]


def knuth114a_solutions(root: Path, extra_clues: list[tuple[int, int, int]]) -> set[frozenset[tuple[int, int]]]:
    mod = _load_mod(root / "minesweeper/knuth114a_generate.py", "knuth114a_generate")
    grays = mod.GRAY_CELLS
    fixed = mod.FIXED_CELLS
    all_clues = list(mod.INTERIOR_CLUES) + list(extra_clues)
    valid = set()
    for mask in range(1 << len(grays)):
        vals = dict(fixed)
        mines = set()
        for bit, rc in enumerate(grays):
            bit_val = (mask >> bit) & 1
            vals[rc] = bit_val
            if bit_val:
                mines.add(rc)
        ok = True
        for r, c, total in all_clues:
            if vals[(r, c)] != 0:
                ok = False
                break
            s = 0
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 1 <= nr <= 25 and 1 <= nc <= 30:
                        s += vals[(nr, nc)]
            if s != total:
                ok = False
                break
        if ok:
            valid.add(frozenset(mines))
    return valid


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


def _real_val(elems: dict, name: str) -> Fraction:
    require(name in elems, f"Missing real {name}")
    val = elems[name].get("value")
    if isinstance(val, int):
        return Fraction(val)
    if isinstance(val, dict) and val.get("type") == "real":
        exact = str(val.get("exact", "")).strip()
        if exact.startswith("(- ") and exact.endswith(")"):
            inner = exact[3:-1].strip()
            if inner.startswith("(/ ") and inner.endswith(")"):
                parts = inner[3:-1].split()
                return -Fraction(int(parts[0]), int(parts[1]))
            return -Fraction(inner)
        if exact.startswith("(/ ") and exact.endswith(")"):
            parts = exact[3:-1].split()
            return Fraction(int(parts[0]), int(parts[1]))
        return Fraction(exact)
    if isinstance(val, str):
        return Fraction(val)
    require(False, f"Invalid real {name}: {val!r}")
    return Fraction(0)


def decode_sheet(inst: dict, cell_names: list[str]) -> dict[str, int]:
    e = _root_elems(inst, "Sheet")
    return {name: _int_val(e, name) for name in cell_names}


def decode_knuth_gray(inst: dict, grays: list[tuple[int, int]]) -> frozenset[tuple[int, int]]:
    e = _root_elems(inst, "Gray")
    return frozenset((r, c) for r, c in grays if _plain_bit(e, f"g_{r}_{c}"))


def decode_blackbox_board(inst: dict, n: int = 4) -> frozenset[tuple[int, int]]:
    e = _root_elems(inst, "Board")
    return frozenset((r, c) for r in range(n) for c in range(n) if _plain_bit(e, f"a_{r}_{c}"))


def decode_blackbox_temporal(trace: dict) -> list[tuple[str, str, int, int]]:
    states = trace.get("states", [])
    require(len(states) >= 2, f"Expected >= 2 temporal states, got {len(states)}")
    out = []
    for st in states:
        r_el = _root_elems(st, "Ray")
        mode_el = named(r_el["mode"].get("elements", []))
        dir_el = named(r_el["dir"].get("elements", []))
        require(len(mode_el) == 1 and len(dir_el) == 1, f"Ray mode/dir must be xor: {mode_el}, {dir_el}")
        mode = next(iter(mode_el))
        direction = next(iter(dir_el))
        out.append((mode, direction, _int_val(r_el, "r"), _int_val(r_el, "c")))
    return out


# ---------------------------------------------------------------------------
# Workload Dispatcher
# ---------------------------------------------------------------------------

def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["eq_extra_case"]

    if case == "eq-xkcd-bv16":
        sols = run(root / "menu/smt-bv16.cfr", "bv16", 8, True)
        got = set()
        for s in sols:
            e = _root_elems(s, "Order")
            tup = tuple(_int_val(e, k) for k in ("a", "b", "c", "d", "e", "f"))
            require(all(0 <= v < 16 for v in tup), f"Out-of-range XKCD tuple {tup}")
            require(
                215 * tup[0] + 275 * tup[1] + 335 * tup[2] + 355 * tup[3] + 420 * tup[4] + 580 * tup[5] == 1505,
                f"Invalid XKCD sum for {tup}",
            )
            got.add(tup)
        require(len(sols) == 2 and got == {(7, 0, 0, 0, 0, 0), (1, 0, 0, 2, 0, 1)},
                f"XKCD BV16 mismatch: {got}")

    elif case == "eq-modinv-16":
        mdir = root / "modinv"
        unm = run(mdir / "modinv-16-source-unmasked.cfr", "src-unmasked", 8, True)
        got_u = {_word(_root_elems(x, "Problem"), "m", 16) for x in unm}
        require(len(unm) == 2 and got_u == {0x2AAB, 0xAAAB}, f"Unmasked 16-bit modinv mismatch: {got_u}")
        msk = run(mdir / "modinv-16-source-masked.cfr", "src-masked", 4, True)
        got_m = {_word(_root_elems(x, "Problem"), "m", 16) for x in msk}
        require(len(msk) == 1 and got_m == {0x2AAB}, f"Masked modinv.smt mismatch: {got_m}")
        # Verify the discrepancy explicitly: 3 * 0x2AAB == 0x8001 != 1 (mod 2^16)
        require(((3 * 0x2AAB) & 0xFFFF) == 0x8001, "Expected 3 * 0x2AAB == 0x8001 mod 2^16")
        true_inv = run(mdir / "modinv-16-true-inv3.cfr", "true-inv3", 4, True)
        got_t = {_word(_root_elems(x, "Problem"), "m", 16) for x in true_inv}
        require(len(true_inv) == 1 and got_t == {0xAAAB} and ((3 * 0xAAAB) & 0xFFFF) == 1,
                f"True 16-bit inverse of 3 mismatch: {got_t}")
        require(run(mdir / "modinv-16-div10-unsat.cfr", "div10-unsat", 1, True) == [],
                "10 mod 2^16 must have no inverse!")

    elif case == "eq-modinv-32":
        mdir = root / "modinv"
        s32 = run(mdir / "modinv-32-div3-lia.cfr", "div3-lia", 4, True)
        got = set()
        for x in s32:
            e = _root_elems(x, "Problem")
            m = (_int_val(e, "mHi") << 16) | _int_val(e, "mLo")
            require(((57266229 * m) & 0xFFFFFFFF) == 0x1234567 and ((3 * m) & 0xFFFFFFFF) == 1,
                    f"Invalid 32-bit inverse {hex(m)}")
            got.add(m)
        require(len(s32) == 1 and got == {0xAAAAAAAB}, f"32-bit modinv mismatch: {[hex(v) for v in got]}")
        require(run(mdir / "modinv-32-div10-unsat-lia.cfr", "div10-unsat", 1, True) == [],
                "10 mod 2^32 must have no inverse!")

    elif case == "eq-klee-paths":
        sdir = root / "school-equations"
        for tag, pred in (
            ("ret1", lambda c, s, t: c + c != 10),
            ("ret2", lambda c, s, t: c + c == 10 and c * s + s != 12),
            ("ret3", lambda c, s, t: c + c == 10 and c * s + s == 12 and c * s - t * c != c),
        ):
            w = run(sdir / f"klee-eq1-{tag}.cfr", tag, 1, False)
            require(len(w) == 1, f"klee_eq1 path {tag} should be reachable")
            e = _root_elems(w[0], "Run")
            c, s, t = _int_val(e, "circle"), _int_val(e, "square"), _int_val(e, "triangle")
            require(pred(c, s, t), f"klee_eq1 {tag} witness {(c, s, t)} violates path condition")
        af = run(sdir / "klee-eq1-assert.cfr", "assertFail", 4, True)
        require(len(af) == 1, f"klee_eq1 assertFail should be unique, got {len(af)}")
        e = _root_elems(af[0], "Run")
        require((_int_val(e, "circle"), _int_val(e, "square"), _int_val(e, "triangle")) == (5, 2, 1),
                "klee_eq1 assertFail must uniquely yield (5, 2, 1)")
        a2 = run(sdir / "klee-eq2-assume.cfr", "assume", 4, True)
        require(len(a2) == 1, f"klee_eq2 assume should be unique, got {len(a2)}")
        e2 = _root_elems(a2[0], "Run")
        require((_int_val(e2, "circle"), _int_val(e2, "square"), _int_val(e2, "triangle")) == (5, 2, 1),
                "klee_eq2 assume must uniquely yield (5, 2, 1)")

    elif case == "eq-knuth-114a":
        mdir = root / "minesweeper"
        mod = _load_mod(mdir / "knuth114a_generate.py", "knuth114a_generate")
        grays = mod.GRAY_CELLS
        # Stage 1: gamma alone -> 28 completions + forcing proof
        s1 = run(mdir / "knuth114a-stage1.cfr", "stage1", 40, True)
        got1 = {decode_knuth_gray(x, grays) for x in s1}
        exp1 = knuth114a_solutions(root, [])
        require(len(s1) == 28 and got1 == exp1, f"Knuth 114a Stage 1 expected 28, got {len(s1)}")
        require(run(mdir / "knuth114a-stage1-force-check.cfr", "stage1-force", 1, True) == [],
                "Knuth 114a Stage 1 forcing check failed!")
        # Stage 2: reveal n[7,23]=5, n[7,25]=5 -> 8 completions + forcing proof
        s2 = run(mdir / "knuth114a-stage2.cfr", "stage2", 16, True)
        got2 = {decode_knuth_gray(x, grays) for x in s2}
        exp2 = knuth114a_solutions(root, [(7, 23, 5), (7, 25, 5)])
        require(len(s2) == 8 and got2 == exp2, f"Knuth 114a Stage 2 expected 8, got {len(s2)}")
        require(run(mdir / "knuth114a-stage2-force-check.cfr", "stage2-force", 1, True) == [],
                "Knuth 114a Stage 2 forcing check failed!")
        # Stage 3: reveal n[4,24]=2, n[5,24]=2 -> unique completion with mines {(2,23),(6,24),(7,24)}
        s3 = run(mdir / "knuth114a-stage3.cfr", "stage3", 4, True)
        got3 = {decode_knuth_gray(x, grays) for x in s3}
        require(len(s3) == 1 and got3 == {frozenset({(2, 23), (6, 24), (7, 24)})},
                f"Knuth 114a Stage 3 unique completion mismatch: {got3}")

    elif case == "eq-spreadsheet-test1":
        sdir = root / "spreadsheet"
        sols = run(sdir / "test1.cfr", "test1", 4, True)
        require(len(sols) == 1, f"Spreadsheet test1 should be unique, got {len(sols)}")
        got = decode_sheet(sols[0], list(SPREADSHEET_TEST1_REF.keys()))
        require(got == SPREADSHEET_TEST1_REF, f"Spreadsheet test1 mismatch: {got}")

    elif case == "eq-spreadsheet-circular":
        sdir = root / "spreadsheet"
        # 1. test_circular is UNSAT over Z
        require(run(sdir / "circular-unsat.cfr", "circ-unsat", 1, True) == [], "test_circular must be UNSAT over Z")
        # 2. Declarative conflict diagnosis: dropping 1 cell must drop C0 or C1; keeping both C0 & C1 is UNSAT
        d1 = run(sdir / "circular-diag-one.cfr", "diag-one", 1, False)
        require(len(d1) == 1, "Expected 1-drop diagnostic solution")
        e = _root_elems(d1[0], "Sheet")
        dropped = [k for k in e if k.startswith("drop_")]
        require(len(dropped) == 1 and dropped[0] in ("drop_C0", "drop_C1"),
                f"Expected drop_C0 or drop_C1, got {dropped}")
        require(run(sdir / "circular-diag-keep-c0c1-unsat.cfr", "keep-c0c1", 1, True) == [],
                "Keeping both C0 and C1 must remain UNSAT!")
        # 3. test_circular2: consistent cycle matching both printed solutions
        r1 = run(sdir / "circular2-res1.cfr", "circ2-res1", 4, True)
        require(len(r1) == 1, "test_circular2 res1 should be unique for C0=0")
        sh1 = decode_sheet(r1[0], list(SPREADSHEET_TEST1_REF.keys()))
        require((sh1["C0"], sh1["C1"], sh1["C3"]) == (0, -123, 245), f"circ2-res1 mismatch: {sh1}")
        r2 = run(sdir / "circular2-res2.cfr", "circ2-res2", 4, True)
        require(len(r2) == 1, "test_circular2 res2 should be unique for C0=-1")
        sh2 = decode_sheet(r2[0], list(SPREADSHEET_TEST1_REF.keys()))
        require((sh2["C0"], sh2["C1"], sh2["C3"]) == (-1, -124, 245), f"circ2-res2 mismatch: {sh2}")

    elif case == "eq-spreadsheet-circular-real":
        sdir = root / "spreadsheet"
        sols = run(sdir / "circular-real.cfr", "circ-real", 4, True)
        require(len(sols) == 1, f"test_circular over R must be unique, got {len(sols)}")
        e = _root_elems(sols[0], "Sheet")
        require(_real_val(e, "C0") == Fraction(-123, 122) and _real_val(e, "C1") == Fraction(-15129, 122),
                f"Real circular solution mismatch: C0={_real_val(e, 'C0')} C1={_real_val(e, 'C1')}")

    elif case == "eq-spreadsheet-dag56":
        sdir = root / "spreadsheet"
        mod = _load_mod(sdir / "generate.py", "spreadsheet_generate")
        _, expected = mod.build_dag_spreadsheet(7, 8, seed=2026)
        sols = run(sdir / "dag-56.cfr", "dag56", 4, True)
        require(len(sols) == 1, f"DAG 56 spreadsheet must be unique, got {len(sols)}")
        got = decode_sheet(sols[0], list(expected.keys()))
        require(got == expected, "DAG 56 spreadsheet evaluation mismatch")

    elif case == "eq-blackbox-4x4":
        sols = run(root / "tomography/black-box-4x4.cfr", "bb4x4", 4, True)
        got = {decode_blackbox_board(x, 4) for x in sols}
        require(len(sols) == 1 and got == {frozenset({(1, 1), (1, 3)})},
                f"Black Box 4x4 unique reconstruction mismatch: {got}")

    elif case == "eq-blackbox-8x8-temporal":
        tdir = root / "tomography"
        u = run(tdir / "black-box-8x8-uturn.cfr", "uturn", 1, False)
        require(len(u) == 1, "Expected 8x8 U-turn reflection trace")
        st_u = decode_blackbox_temporal(u[0])
        require(st_u[0] == ("moving", "south", 0, 3) and st_u[1] == ("moving", "north", 0, 3) and st_u[2][0] == "exited",
                f"Unexpected 8x8 U-turn trace: {st_u[:4]}")
        h = run(tdir / "black-box-8x8-hit.cfr", "hit", 1, False)
        require(len(h) == 1, "Expected 8x8 hit trace")
        st_h = decode_blackbox_temporal(h[0])
        require(st_h[0] == ("moving", "east", 1, 0) and st_h[1] == ("moving", "east", 1, 1) and st_h[2][0] == "hit",
                f"Unexpected 8x8 hit trace: {st_h[:4]}")
        d = run(tdir / "black-box-8x8-deflect.cfr", "deflect", 1, False)
        require(len(d) == 1, "Expected 8x8 deflection trace")
        st_d = decode_blackbox_temporal(d[0])
        # Path: (3,7)west -> (3,6)west -> deflect north at (3,6) -> (2,6)north -> (1,6)north -> (0,6)north -> exited
        expected_prefix = [
            ("moving", "west", 3, 7),
            ("moving", "west", 3, 6),
            ("moving", "north", 3, 6),
            ("moving", "north", 2, 6),
            ("moving", "north", 1, 6),
            ("moving", "north", 0, 6),
        ]
        require(st_d[:6] == expected_prefix and st_d[6][0] == "exited",
                f"Unexpected 8x8 deflection trace: {st_d[:7]}")

    elif case == "eq-taocp-ex15":
        tdir = root / "taocp-ex15"
        sols = run(tdir / "ex15-4bit.cfr", "ex15-4bit", 140, True)
        got = {(_word(_root_elems(s, "Problem"), "a", 4), _word(_root_elems(s, "Problem"), "b", 4)) for s in sols}
        expected = taocp_ex15_solutions()
        require(len(sols) == 128 and got == expected, f"TAOCP Ex 15 expected 128 solutions, got {len(sols)}")
        require(run(tdir / "ex15-closed-form-equiv.cfr", "closed-form", 1, True) == [],
                "TAOCP Ex 15 closed-form equivalence failed!")

    elif case == "eq-leading32":
        ddir = root / "de-bruijn"
        c_sat = run(ddir / "leading32-sat-consistency.cfr", "sat-cons", 1, False)
        require(len(c_sat) == 1 and _word(_root_elems(c_sat[0], "Problem"), "sat", 32) == 0x0001FFFF,
                "leading32 saturation consistency witness mismatch")
        require(run(ddir / "leading32-sat-equiv.cfr", "sat-equiv", 1, True) == [],
                "leading32 5-step shift-OR saturation != prefix-OR!")
        for tag, exp_clz in (("zero", -1), ("15", 15), ("0", 0)):
            c = run(ddir / f"leading32-lookup-consistency-{tag}.cfr", f"cons-{tag}", 1, False)
            require(len(c) == 1, f"Missing leading32 lookup witness {tag}")
            idx = _word(_root_elems(c[0], "Problem"), "idx", 6)
            require(LZCNT32_TABLE[idx] == exp_clz, f"leading32 {tag} idx={idx} gave {LZCNT32_TABLE[idx]} != {exp_clz}")
        require(run(ddir / "leading32-lookup-equiv.cfr", "lookup-equiv", 1, True) == [],
                "leading32 multiply-and-table failed on some monotone saturated word!")

    elif case == "eq-chekhov-cloth":
        sols = run(root / "chekhov-cloth/cloth.cfr", "cloth", 4, True)
        require(len(sols) == 1, f"Chekhov cloth should be unique, got {len(sols)}")
        e = _root_elems(sols[0], "Merchant")
        got = (_int_val(e, "blue"), _int_val(e, "black"))
        require(got == chekhov_cloth_ref() == (63, 75), f"Chekhov cloth mismatch: {got}")

    else:
        raise AssertionError(f"Unknown eq_extra case: {case}")
