"""Independent oracles, strict decoders, and workload checkers for Wave 7
(SSBE 3.17 surd, 22.2.1 regex factorization, 15.2.2 Rockey, 15.2.5 ASCII constant load,
19.2 megahash, 19.2.7 simple 64-bit hash, 12.3 driver8 & sequential 3-MOLS)."""
from __future__ import annotations

import importlib.util
import json
import random
from pathlib import Path

from harness.common import named, require
from harness.problems.latin_mates import transversals
from harness.problems.latin_squares import validate as validate_latin
from harness.problems.orthogonal_latin import validate_pair
from harness.problems.transversal_mates import decode as decode_transversal_cover
from harness.problems.transversal_mates import selection as select_transversals


# ---------------------------------------------------------------------------
# 1. SSBE 3.17 (equations/surd/surd.smt): x^y = 19487171
# ---------------------------------------------------------------------------

def surd_solutions(target: int) -> set[tuple[int, int]]:
    sols: set[tuple[int, int]] = set()
    for y in range(2, 8):
        x = round(target ** (1.0 / y))
        for cand in (max(0, x - 1), x, x + 1):
            if cand ** y == target and cand ** y < (1 << 32):
                sols.add((cand, y))
    return sols


def decode_surd(inst: dict) -> tuple[int, int, int]:
    roots = named(inst.get("elements", []))
    require("surd" in roots, "Missing surd root")
    se = named(roots["surd"].get("elements", []))
    for k in ("x", "y", "out"):
        require(k in se and type(se[k].get("value")) is int, f"Missing/bad {k}")
    return se["x"]["value"], se["y"]["value"], se["out"]["value"]


def check_surd(encoding: dict, root: Path, temporary, run) -> None:
    sdir = root / "surd"
    sols = run(sdir / "surd-19487171.cfr", "19487171", 4, True)
    got = {(x, y) for x, y, out in (decode_surd(s) for s in sols) if out == 19487171}
    require(got == surd_solutions(19487171) == {(11, 7)}, f"Expected {{(11,7)}}, got {got}")
    unsat = run(sdir / "surd-no-root-unsat.cfr", "no-root", 2, True)
    require(not unsat, "19487172 should have no integer root for y in 2..7")
    # 32-bit modular wraparound contrast: verifies spurious cube root mod 2^32 exists
    w_sols = run(sdir / "surd-mod32-wrap.cfr", "mod32-wrap", 2, True)
    require(len(w_sols) == 1, "Expected unique 32-bit modular cube root witness")
    roots = named(w_sols[0].get("elements", []))
    require("modCube" in roots, "Missing modCube")
    me = named(roots["modCube"].get("elements", []))
    require("x" in me and type(me["x"].get("value")) is int, "Missing modCube.x")
    x = me["x"]["value"]
    require(pow(x, 3, 1 << 32) == 19487171 and x ** 3 != 19487171, f"Bad modular cube root {x}")


# ---------------------------------------------------------------------------
# 2. SSBE 22.2.1: Regex backreference factorization ^(11+?)\1+$
# ---------------------------------------------------------------------------

def expected_factor_pairs(n: int) -> set[tuple[int, int]]:
    return {(g, n // g) for g in range(2, n // 2 + 1) if n % g == 0}


def decode_factor(inst: dict, root_name: str = "match") -> tuple[int, int]:
    roots = named(inst.get("elements", []))
    require(root_name in roots, f"Missing {root_name}")
    me = named(roots[root_name].get("elements", []))
    for k in ("groupLen", "repeatCount"):
        require(k in me and type(me[k].get("value")) is int, f"Missing {k}")
    return me["groupLen"]["value"], me["repeatCount"]["value"]


def check_regex_factor(encoding: dict, root: Path, temporary, run) -> None:
    rdir = root / "regex-sat"
    for fname, n, rname in [
        ("factor-15.cfr", 15, "match"),
        ("factor-91.cfr", 91, "match"),
        ("factor-cells-15.cfr", 15, "match15"),
    ]:
        sols = run(rdir / fname, fname.removesuffix(".cfr"), 10, True)
        got = {decode_factor(s, rname) for s in sols}
        exp = expected_factor_pairs(n)
        require(got == exp, f"{fname}: got {got} != expected {exp}")
    unsat = run(rdir / "factor-prime-17-unsat.cfr", "prime-17", 2, True)
    require(not unsat, "Prime 17 must be UNSAT for ^(11+?)\\1+$")


# ---------------------------------------------------------------------------
# 3. SSBE 15.2.2 (synth/pgm/rockey): 4-register 16-bit CPU synthesis
# ---------------------------------------------------------------------------

ROCKEY_PAIRS_3 = [
    ((8803, 59946, 36002, 44743), (8803, 36004, 7857, 24691)),
    ((5814, 55512, 52155, 55813), (5814, 52403, 33817, 4038)),
    ((25206, 2097, 55906, 22705), (25206, 15047, 10849, 43702)),
    ((10044, 14647, 27923, 7325), (10044, 15265, 47177, 20508)),
    ((15267, 2690, 47355, 56073), (15267, 57514, 26193, 53395)),
]
ROCKEY_PAIRS_5 = [
    ((61876, 28737, 28636, 50362), (32, 46331, 50552, 33912)),
    ((46843, 43355, 39078, 24552), (8, 63155, 47506, 45202)),
    ((22425, 51432, 40836, 14260), (0, 65372, 34598, 34564)),
    ((44214, 45766, 19778, 59924), (2, 22738, 55204, 20608)),
    ((27348, 49060, 31736, 59576), (0, 22300, 11832, 1560)),
]
ROCKEY_PAIRS_6 = [
    ((4110, 35411, 54308, 47077), (32832, 50644, 36896, 60884)),
    ((12038, 7312, 39626, 47017), (18434, 56386, 2690, 64639)),
    ((48763, 27663, 12485, 20563), (10752, 31233, 8320, 31449)),
    ((33174, 38937, 54005, 38871), (4129, 46705, 4261, 48761)),
    ((46587, 36275, 6090, 63976), (258, 13634, 906, 48966)),
]


def eval_rockey_program(prog: list[tuple[int, int, int, bool, int, int]], regs: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    r = list(regs)
    for dst, op, s1, uc, s2, cv in prog:
        a = r[s1]
        b = cv if uc else r[s2]
        if op == 0:
            v = (a * b) & 0xFFFF
        elif op == 1:
            v = (a - b) & 0xFFFF
        elif op == 2:
            v = (a + b) & 0xFFFF
        elif op == 3:
            v = (a ^ b) & 0xFFFF
        elif op == 4:
            v = (a | b) & 0xFFFF
        elif op == 5:
            v = (a & b) & 0xFFFF
        else:
            raise ValueError(f"Invalid op {op}")
        r[dst] = v
    return (r[0], r[1], r[2], r[3])


def decode_rockey_program(inst: dict, steps: int) -> list[tuple[int, int, int, bool, int, int]]:
    roots = named(inst.get("elements", []))
    require("program" in roots, "Missing program")
    pe = named(roots["program"].get("elements", []))
    prog = []
    for s in range(steps):
        ik = f"i{s}"
        require(ik in pe, f"Missing instruction {ik}")
        ie = named(pe[ik].get("elements", []))
        for field in ("dst", "op", "src1", "src2", "constVal"):
            require(field in ie and type(ie[field].get("value")) is int, f"Missing {ik}.{field}")
        uc = "useConst" in ie
        if s == 0 or s == steps - 1:
            require(not uc, f"First/last Rockey step {s} cannot use constant")
        prog.append((
            ie["dst"]["value"],
            ie["op"]["value"],
            ie["src1"]["value"],
            uc,
            ie["src2"]["value"],
            ie["constVal"]["value"],
        ))
    return prog


def check_rockey(encoding: dict, root: Path, temporary, run) -> None:
    rdir = root / "synthesis/rockey"
    for fname, steps, pairs in [
        ("rockey-3step.cfr", 3, ROCKEY_PAIRS_3),
        ("rockey-4step-nop-witness.cfr", 4, ROCKEY_PAIRS_3),
        ("rockey-5step-witness.cfr", 5, ROCKEY_PAIRS_5),
        ("rockey-6step-witness.cfr", 6, ROCKEY_PAIRS_6),
    ]:
        sols = run(rdir / fname, fname.removesuffix(".cfr"), 1, False)
        require(len(sols) == 1, f"Expected Rockey program for {fname}")
        prog = decode_rockey_program(sols[0], steps)
        for inp, exp_out in pairs:
            got_out = eval_rockey_program(prog, inp)
            require(got_out == exp_out, f"{fname}: prog {prog} failed on {inp}: {got_out} != {exp_out}")
    unsat = run(rdir / "rockey-2step-unsat.cfr", "2step-unsat", 2, True)
    require(not unsat, "2-step Rockey program must be UNSAT for 3-step I/O pairs")


# ---------------------------------------------------------------------------
# 4. SSBE 15.2.5 (synth/pgm/load/load_const.py): Universal ASCII constant load
# ---------------------------------------------------------------------------

def eval_ascii_prog(prog: list[tuple[str, int]], eax: int) -> int:
    for op, imm in prog:
        if op == "AND":
            eax = (eax & imm) & 0xFFFFFFFF
        elif op == "XOR":
            eax = (eax ^ imm) & 0xFFFFFFFF
        elif op == "SUB":
            eax = (eax - imm) & 0xFFFFFFFF
        else:
            raise ValueError(f"Unknown op {op}")
    return eax


def verify_ascii_universal(prog: list[tuple[str, int]], target: int, alphanumeric: bool) -> None:
    # 1. Verify every byte of every immediate is legal ASCII (or alphanumeric)
    for op, imm in prog:
        for shift in (0, 8, 16, 24):
            b = (imm >> shift) & 0xFF
            if alphanumeric:
                ok = (48 <= b <= 57) or (65 <= b <= 90) or (97 <= b <= 122)
            else:
                ok = 0x21 <= b <= 0x7E
            require(ok, f"Illegal byte 0x{b:02x} in {op} 0x{imm:08x}")
    # 2. Independent exact known-bit abstract interpretation proving universality over ALL 2^32 inputs
    known = 0
    val = 0
    for op, imm in prog:
        if op == "AND":
            known = known | (~imm & 0xFFFFFFFF)
            val = val & imm
        elif op == "XOR":
            val = (val ^ imm) & known
        elif op == "SUB":
            nk = 0
            nv = 0
            bk = True
            bv = 0
            for j in range(32):
                pk = bool((known >> j) & 1)
                pv = (val >> j) & 1
                ib = (imm >> j) & 1
                if pk and bk:
                    nk |= (1 << j)
                    diff = pv ^ ib ^ bv
                    if diff:
                        nv |= (1 << j)
                    bout = (1 if (not pv and ib) or (not pv and bv) or (ib and bv) else 0)
                    bk = True
                    bv = bout
                elif pk and (not pv) and ib:
                    bk = True
                    bv = 1
                elif pk and pv and (not ib):
                    bk = True
                    bv = 0
                else:
                    bk = False
                    bv = 0
            known, val = nk, nv
    require(known == 0xFFFFFFFF and val == target, f"Program not universal for 0x{target:08x}: known=0x{known:08x} val=0x{val:08x}")
    # 3. Cross-check concrete evaluation on edge + deterministic random 32-bit inputs
    rng = random.Random(42)
    probes = [0, 1, 0xFFFFFFFF, 0x80000000, 0x55555555, 0xAAAAAAAA] + [rng.randint(0, 0xFFFFFFFF) for _ in range(200)]
    for x in probes:
        require(eval_ascii_prog(prog, x) == target, f"Concrete mismatch on input 0x{x:08x}")


def decode_ascii_prog(inst: dict, steps: int) -> list[tuple[str, int]]:
    roots = named(inst.get("elements", []))
    op_map = {"opAnd": "AND", "opXor": "XOR", "opSub": "SUB"}
    prog = []
    for s in range(steps):
        sk = f"s{s}"
        require(sk in roots, f"Missing step {sk}")
        se = named(roots[sk].get("elements", []))
        require("op" in se, f"Missing {sk}.op")
        oe = named(se["op"].get("elements", []))
        require(len(oe) == 1 and next(iter(oe)) in op_map, f"Bad op in {sk}")
        op = op_map[next(iter(oe))]
        imm = 0
        for bi in range(4):
            bk = f"byte{bi}"
            require(bk in se, f"Missing {sk}.{bk}")
            be = named(se[bk].get("elements", []))
            bval = sum((1 << k) for k in range(8) if f"b{k}" in be)
            imm |= bval << (8 * bi)
        prog.append((op, imm))
    return prog


def check_ascii_load(encoding: dict, root: Path, temporary, run) -> None:
    adir = root / "synthesis/ascii-load"
    for fname, steps, target, alnum in [
        ("load-0badf00d-4step.cfr", 4, 0x0BADF00D, False),
        ("load-12345678-4step.cfr", 4, 0x12345678, False),
        ("load-f3c37766-5step-witness.cfr", 5, 0xF3C37766, False),
        ("load-alnum-0-2step.cfr", 2, 0x00000000, True),
    ]:
        sols = run(adir / fname, fname.removesuffix(".cfr"), 1, False)
        require(len(sols) == 1, f"Expected ASCII loader for {fname}")
        prog = decode_ascii_prog(sols[0], steps)
        verify_ascii_universal(prog, target, alnum)
    for unsat_f in ("load-0badf00d-3step-unsat.cfr", "load-alnum-0-8step-book-unsat.cfr"):
        unsat = run(adir / unsat_f, unsat_f.removesuffix(".cfr"), 2, True)
        require(not unsat, f"{unsat_f} must be UNSAT")


# ---------------------------------------------------------------------------
# 5. SSBE 19.2 (crypto/1.c): 4-round 128-bit megahash collision & rank-87 UNSAT
# ---------------------------------------------------------------------------

def eval_megahash(buf: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    consts = (0x12345678, 0xABCDEF01, 0x23456789, 0x0ABCDEF0)
    b = list(buf)
    for _ in range(4):
        t0 = b[0] ^ consts[0] ^ b[1]
        t1 = b[1] ^ consts[1] ^ b[2]
        t2 = b[2] ^ consts[2] ^ b[3]
        t3 = b[3] ^ consts[3] ^ b[0]
        b = [
            ((t0 << 1) | (t0 >> 31)) & 0xFFFFFFFF,
            ((t1 >> 2) | (t1 << 30)) & 0xFFFFFFFF,
            ((t2 << 3) | (t2 >> 29)) & 0xFFFFFFFF,
            ((t3 >> 4) | (t3 << 28)) & 0xFFFFFFFF,
        ]
    return (b[0], b[1], b[2], b[3])


def decode_megahash_state(inst: dict, rnd: str) -> tuple[int, int, int, int]:
    roots = named(inst.get("elements", []))
    require(rnd in roots, f"Missing round {rnd}")
    re_el = named(roots[rnd].get("elements", []))
    words = []
    for w in range(4):
        wk = f"w{w}"
        require(wk in re_el, f"Missing {rnd}.{wk}")
        we = named(re_el[wk].get("elements", []))
        words.append(sum((1 << b) for b in range(32) if f"b{b}" in we))
    return (words[0], words[1], words[2], words[3])


def check_megahash(encoding: dict, root: Path, temporary, run) -> None:
    mdir = root / "crypto/megahash"
    sample_in = (0x11223344, 0x55667788, 0x99AABBCC, 0xDDEEFF00)
    sample_dig = eval_megahash(sample_in)
    sols = run(mdir / "megahash-4round-collision.cfr", "collision", 1, False)
    require(len(sols) == 1, "Expected megahash colliding preimage")
    r0 = decode_megahash_state(sols[0], "r0")
    r4 = decode_megahash_state(sols[0], "r4")
    require(r0 != sample_in and r4 == sample_dig and eval_megahash(r0) == sample_dig,
            f"Bad megahash collision: r0={r0} r4={r4}")
    unsat = run(mdir / "megahash-4round-book-unsat.cfr", "book-unsat", 2, True)
    require(not unsat, "Book hardcoded megahash target must be UNSAT (GF(2) rank 87/128)")


# ---------------------------------------------------------------------------
# 6. SSBE 19.2.7 (crypto/hash/1.py..5.py): 64-bit simple hash inversion
# ---------------------------------------------------------------------------

HASH_C1 = 0x5D7E0D1F2E0F1F84
HASH_C2 = 0x388D76AEE8CB1500
HASH_C3 = 0xD2E9EE7E83C4285B
HASH_TARGET = 10816636949158156260
HASH_EXPECTED_16 = frozenset({
    1234567890,
    1364123924608584563,
    1906652839273745429,
    3096040143925676201,
    4611686019661955794,
    5975809943035972467,
    6518338857701133333,
    7707726162353064105,
    9223372038089343698,
    10587495961463360371,
    11130024876128521237,
    12319412180780452009,
    13835058056516731602,
    15199181979890748275,
    15741710894555909141,
    16931098199207839913,
})


def eval_simple_hash64(inp: int) -> int:
    m = (1 << 64) - 1
    i1 = (inp * HASH_C1) & m
    r1 = i1 & 0xF
    i2 = ((i1 >> r1) | (i1 << (64 - r1))) & m if r1 else i1
    i3 = i2 ^ HASH_C2
    r3 = i3 & 0xF
    i4 = ((i3 << r3) | (i3 >> (64 - r3))) & m if r3 else i3
    i5 = (i4 + HASH_C3) & m
    r5 = i5 % 60
    return ((i5 << r5) | (i5 >> (64 - r5))) & m if r5 else i5


def decode_simple_hash(inst: dict) -> tuple[int, int]:
    roots = named(inst.get("elements", []))
    require("hash" in roots, "Missing hash root")
    he = named(roots["hash"].get("elements", []))
    out = []
    for wk in ("inpW", "outW"):
        require(wk in he, f"Missing hash.{wk}")
        we = named(he[wk].get("elements", []))
        out.append(sum((1 << b) for b in range(64) if f"b{b}" in we))
    return out[0], out[1]


def check_simple_hash(encoding: dict, root: Path, temporary, run) -> None:
    hdir = root / "crypto/simple-hash"
    sols16 = run(hdir / "hash-preimage-all16.cfr", "all16", 20, True)
    got16 = set()
    for s in sols16:
        inp, out = decode_simple_hash(s)
        require(out == HASH_TARGET and eval_simple_hash64(inp) == HASH_TARGET, f"Bad hash preimage {inp}")
        got16.add(inp)
    require(got16 == HASH_EXPECTED_16, f"Expected exact 16 preimages, got {len(got16)}")
    for fname, pred in [
        ("hash-low32-fixed.cfr", lambda i, o: (i & 0xFFFFFFFF) == (o & 0xFFFFFFFF)),
        ("hash-low32-1234.cfr", lambda i, o: (i & 0xFFFFFFFF) == (o & 0xFFFFFFFF) and (o & 0xFFFF) == 0x1234),
    ]:
        sols = run(hdir / fname, fname.removesuffix(".cfr"), 1, False)
        require(len(sols) == 1, f"Expected witness for {fname}")
        inp, out = decode_simple_hash(sols[0])
        require(eval_simple_hash64(inp) == out and pred(inp, out), f"{fname}: bad witness ({hex(inp)}, {hex(out)})")


# ---------------------------------------------------------------------------
# 7 & 8. SSBE 12.3: transversal-driver8 and transversal-three-seq
# ---------------------------------------------------------------------------

def _load_mols3_squares(root: Path, order: int) -> tuple[list[list[int]], list[list[int]], list[list[int]]]:
    spec = importlib.util.spec_from_file_location("_w7_mols3", root / "orthogonal-latin/generate_mols3.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    raw = mod.BOOK_3MOLS7 if order == 7 else mod.BOOK_3MOLS8
    return tuple([[int(s[r * order + c]) for c in range(order)] for r in range(order)] for s in raw)  # type: ignore


def _common_transversals(sq1: list[list[int]], sq2: list[list[int]]) -> list[tuple[int, tuple[int, ...]]]:
    n = len(sq1)
    return [(k, cols) for k, cols in transversals(sq1) if len({sq2[r][c] for r, c in enumerate(cols)}) == n]


def check_transversal_driver8(encoding: dict, root: Path, temporary, run) -> None:
    inst8 = json.loads((root / "orthogonal-latin/instances.json").read_text())["witnesses"]["8"]
    sq1 = validate_latin(inst8["first"])
    pub_mate = validate_latin(inst8["mate"])
    cands = transversals(sq1)
    rows = run(root / "transversal-mates/driver8-cover.cfr", "driver8", 16, True)
    mates = {decode_transversal_cover(sq1, cands, select_transversals(r, len(cands), 8)) for r in rows}
    require(len(mates) >= 1 and pub_mate in mates, f"Published 2-MOLS8 mate missing from exact cover ({len(mates)} found)")


def check_transversal_three_seq(encoding: dict, root: Path, temporary, run) -> None:
    tdir = root / "transversal-mates"
    # Order 3: Stage 2 yields unique normalized mate, Stage 3 has 0 common transversals (proves no 3-MOLS(3))
    s3_1 = validate_latin([[(r + c) % 3 for c in range(3)] for r in range(3)])
    s3_cands = transversals(s3_1)
    r3 = run(tdir / "seq3-order3-stage2.cfr", "o3-s2", 4, True)
    m3 = {decode_transversal_cover(s3_1, s3_cands, select_transversals(r, len(s3_cands), 3)) for r in r3}
    require(len(m3) == 1, f"Expected unique normalized Z_3 mate, got {len(m3)}")
    s3_2 = next(iter(m3))
    require(len(_common_transversals(s3_1, s3_2)) == 0, "Order-3 orthogonal pair cannot have common transversals")

    # Order 4: Stage 2 (2 mates) and Stage 3 (unique 3rd square)
    s4_1 = validate_latin([[r ^ c for c in range(4)] for r in range(4)])
    gf4_mul2 = [0, 2, 3, 1]
    s4_2 = validate_latin([[r ^ gf4_mul2[c] for c in range(4)] for r in range(4)])
    c4_s2 = transversals(s4_1)
    r4_2 = run(tdir / "seq3-order4-stage2.cfr", "o4-s2", 8, True)
    m4_2 = {decode_transversal_cover(s4_1, c4_s2, select_transversals(r, len(c4_s2), 4)) for r in r4_2}
    require(len(m4_2) == 2 and s4_2 in m4_2, f"Order-4 Stage 2 expected 2 mates, got {len(m4_2)}")
    c4_s3 = _common_transversals(s4_1, s4_2)
    r4_3 = run(tdir / "seq3-order4-stage3.cfr", "o4-s3", 4, True)
    m4_3 = {decode_transversal_cover(s4_1, c4_s3, select_transversals(r, len(c4_s3), 4)) for r in r4_3}
    require(len(m4_3) == 1, f"Order-4 Stage 3 expected 1 third mate, got {len(m4_3)}")
    for sq3 in m4_3:
        validate_pair(s4_2, sq3)

    # Order 5: Stage 2 & Stage 3
    s5_1 = validate_latin([[(r + c) % 5 for c in range(5)] for r in range(5)])
    s5_2 = validate_latin([[(r + 2 * c) % 5 for c in range(5)] for r in range(5)])
    c5_s2 = transversals(s5_1)
    r5_2 = run(tdir / "seq3-order5-stage2.cfr", "o5-s2", 10, True)
    m5_2 = {decode_transversal_cover(s5_1, c5_s2, select_transversals(r, len(c5_s2), 5)) for r in r5_2}
    require(s5_2 in m5_2, "Order-5 Stage 2 missed canonical Z_5 mate")
    c5_s3 = _common_transversals(s5_1, s5_2)
    r5_3 = run(tdir / "seq3-order5-stage3.cfr", "o5-s3", 10, True)
    m5_3 = {decode_transversal_cover(s5_1, c5_s3, select_transversals(r, len(c5_s3), 5)) for r in r5_3}
    require(len(m5_3) >= 2, f"Order-5 Stage 3 expected >=2 third mates, got {len(m5_3)}")
    for sq3 in m5_3:
        validate_pair(s5_2, sq3)

    # Order 7 & Order 8: Stage 3 on published 3-MOLS7 / 3-MOLS8 pairs
    for ord_n in (7, 8):
        p1, p2, p3 = _load_mols3_squares(root, ord_n)
        p1v, p2v, p3v = validate_latin(p1), validate_latin(p2), validate_latin(p3)
        ct = _common_transversals(p1v, p2v)
        rows = run(tdir / f"seq3-order{ord_n}-stage3.cfr", f"o{ord_n}-s3", 16, True)
        m3s = {decode_transversal_cover(p1v, ct, select_transversals(r, len(ct), ord_n)) for r in rows}
        require(p3v in m3s, f"Published 3-MOLS{ord_n} third square missing from Stage 3 exact cover")
        for sq3 in m3s:
            validate_pair(p2v, sq3)


CASES = {
    "surd-19487171": check_surd,
    "regex-backref-factor": check_regex_factor,
    "synth-rockey-io": check_rockey,
    "synth-ascii-const-load": check_ascii_load,
    "crypto-megahash-4round": check_megahash,
    "crypto-simple-hash": check_simple_hash,
    "transversal-driver8": check_transversal_driver8,
    "transversal-three-seq": check_transversal_three_seq,
}


def check_case(encoding: dict, root: Path, temporary, run) -> None:
    cid = encoding["id"]
    require(cid in CASES, f"Unknown Wave 7 case: {cid}")
    CASES[cid](encoding, root, temporary, run)
