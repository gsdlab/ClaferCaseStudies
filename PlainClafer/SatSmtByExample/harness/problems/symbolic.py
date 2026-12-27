"""Independent oracles, strict decoders, and workload checker for Chapter 17 (Symbolic Execution)."""
from __future__ import annotations

from fractions import Fraction
import math
from pathlib import Path
from harness.common import bv_val, named, require

LCG_A = 1103515245
LCG_C = 12345
MASK32 = (1 << 32) - 1
CRC32_TAPS = {26, 23, 22, 16, 12, 11, 10, 8, 7, 5, 4, 2, 1}


# ---------------------------------------------------------------------------
# Independent reference semantics
# ---------------------------------------------------------------------------

def bswap32(x: int) -> int:
    x &= MASK32
    return (
        ((x & 0x000000FF) << 24)
        | ((x & 0x0000FF00) << 8)
        | ((x & 0x00FF0000) >> 8)
        | ((x & 0xFF000000) >> 24)
    )


def crc32_sym_1byte(byte_val: int) -> int:
    """Reference 4_CRC/1.py shift-register state packed with printed state i at bit i."""
    st = [1] * 32
    for n in range(8):
        bit = (byte_val >> n) & 1
        t = bit ^ st[31]
        nxt = [t]
        for i in range(1, 32):
            nxt.append(st[i - 1] ^ t if i in CRC32_TAPS else st[i - 1])
        st = nxt
    return sum((st[31 - i] << i) for i in range(32))


def lcg_outputs(seed: int, count: int = 4) -> list[int]:
    s = seed & MASK32
    out = []
    for _ in range(count):
        s = (s * LCG_A + LCG_C) & MASK32
        out.append((s >> 16) & 0x7FFF)
    return out


def tgif_classify(ts: int) -> tuple[int, int, int, str]:
    dayno = ts // 86400
    wday = (dayno + 4) % 7
    hour = (ts % 86400) // 3600
    if wday != 5:
        path = "notFriday"
    elif 18 <= hour <= 23:
        path = "partyTime"
    else:
        path = "fridayEarly"
    return dayno, wday, hour, path


def div_by_zero_bounded_solutions() -> set[tuple[int, int]]:
    return {
        (y, z)
        for y in range(-6, 11)
        for z in range(-2, 7)
        if 2 * y + 4 * z - 12 == 0
    }


def merge_sort_stable_6(values: list[int]) -> list[tuple[int, int]]:
    items = [(v, i) for i, v in enumerate(values)]

    def ms(arr: list[tuple[int, int]]) -> list[tuple[int, int]]:
        if len(arr) <= 1:
            return arr
        mid = len(arr) // 2
        left = ms(arr[:mid])
        right = ms(arr[mid:])
        out: list[tuple[int, int]] = []
        li = ri = 0
        while li < len(left) and ri < len(right):
            if left[li][0] <= right[ri][0]:
                out.append(left[li])
                li += 1
            else:
                out.append(right[ri])
                ri += 1
        out.extend(left[li:])
        out.extend(right[ri:])
        return out

    return ms(items)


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


def _real_val(elems: dict, name: str) -> float:
    require(name in elems, f"Missing real {name}")
    node = elems[name]
    v = node.get("value")
    require(not node.get("elements"), f"Unexpected children on real {name}")
    if isinstance(v, dict) and isinstance(v.get("exact"), str):
        raw = v["exact"].strip()
        if raw == "(root-obj (+ (* 2 (^ x 2)) (- 1)) 2)":
            return math.sqrt(0.5)
        if raw == "(root-obj (+ (* 2 (^ x 2)) (- 1)) 1)":
            return -math.sqrt(0.5)
        return float(Fraction(raw))
    if isinstance(v, dict) and isinstance(v.get("decimal"), str):
        return float(v["decimal"].rstrip("?"))
    if isinstance(v, (int, float)):
        return float(v)
    raise ValueError(f"Unsupported real encoding on {name}: {v!r}")


def decode_xor_swap_static(inst: dict) -> tuple[int, int, int, int]:
    elems = _prob_elems(inst)
    x = _bits_val(elems, "x", 32)
    y = _bits_val(elems, "y", 32)
    nx = _bits_val(elems, "nx", 32)
    ny = _bits_val(elems, "ny", 32)
    require(nx == y and ny == x, "Decoded XOR swap did not exchange inputs")
    return x, y, nx, ny


def decode_xor_swap_temporal(trace: dict) -> tuple[int, int]:
    states = trace.get("states", [])
    require(len(states) >= 4, f"Expected >= 4 ticks in XOR swap trace, got {len(states)}")
    r0 = named(states[0].get("elements", []))
    init = named(r0["Init"].get("elements", []))
    x0 = _bits_val(init, "x", 8)
    y0 = _bits_val(init, "y", 8)
    expected_steps = [
        (x0, y0),
        (x0 ^ y0, y0),
        (x0 ^ y0, x0),
        (y0, x0),
    ]
    for t, (ex, ey) in enumerate(expected_steps):
        rt = named(states[t].get("elements", []))
        tick_elems = named(rt["tick"].get("elements", []))
        require(set(tick_elems) == {f"t{t}"}, f"Expected tick t{t}, got {set(tick_elems)}")
        reg = named(rt["Reg"].get("elements", []))
        gx = _bits_val(reg, "x", 8)
        gy = _bits_val(reg, "y", 8)
        require((gx, gy) == (ex, ey), f"Temporal XOR swap mismatch at tick {t}: got {(gx, gy)} expected {(ex, ey)}")
    return x0, y0


def decode_endian_swap(inst: dict) -> tuple[int, int]:
    elems = _prob_elems(inst)
    x = _bits_val(elems, "in", 32)
    o = _bits_val(elems, "out", 32)
    return x, o


def decode_fft4(inst: dict) -> list[complex]:
    elems = _prob_elems(inst)
    xs = [complex(_real_val(elems, f"xr{j}"), _real_val(elems, f"xi{j}")) for j in range(4)]
    fs = [complex(_real_val(elems, f"fr{k}"), _real_val(elems, f"fi{k}")) for k in range(4)]
    ds = [complex(_real_val(elems, f"dr{k}"), _real_val(elems, f"di{k}")) for k in range(4)]
    for k in range(4):
        ref = sum(xs[j] * ((-1j) ** (j * k)) for j in range(4))
        require(abs(ds[k] - ref) < 1e-6, f"Direct DFT4 mismatch at k={k}: {ds[k]} vs {ref}")
    return fs


def decode_fft8(inst: dict) -> list[complex]:
    elems = _prob_elems(inst)
    inv_s2 = _real_val(elems, "invSqrt2")
    require(abs(inv_s2 - math.sqrt(0.5)) < 1e-4, f"invSqrt2 out of tolerance: {inv_s2}")
    xs = [_real_val(elems, f"x{j}") for j in range(8)]
    fs = [complex(_real_val(elems, f"f{k}r"), _real_val(elems, f"f{k}i")) for k in range(8)]
    ds = [complex(_real_val(elems, f"d{k}r"), _real_val(elems, f"d{k}i")) for k in range(8)]
    for k in range(8):
        ref = sum(xs[j] * complex(math.cos(-2 * math.pi * j * k / 8), math.sin(-2 * math.pi * j * k / 8)) for j in range(8))
        require(abs(ds[k] - ref) < 1e-3, f"Direct DFT8 mismatch at k={k}: {ds[k]} vs {ref}")
    return fs


def decode_lcg_seed(inst: dict, expected_outputs: list[int]) -> int:
    elems = _prob_elems(inst)
    seed = bv_val(elems, "x", 31)
    got = lcg_outputs(seed, len(expected_outputs))
    require(got == expected_outputs, f"Decoded LCG seed {seed} gave {got} != {expected_outputs}")
    return seed


def decode_tgif(inst: dict, has_path: bool) -> tuple[int, int, int, int | None, str | None]:
    elems = _prob_elems(inst)
    ts = _int_val(elems, "ts")
    dayno = _int_val(elems, "dayno")
    wday = _int_val(elems, "wday")
    require(0 <= ts <= MASK32, "Timestamp out of uint32 range")
    exp_d, exp_w, exp_h, exp_p = tgif_classify(ts)
    require(dayno == exp_d and wday == exp_w, f"TGIF day/wday mismatch for ts={ts}")
    if has_path:
        hour = _int_val(elems, "hour")
        p_sub = named(elems["path"].get("elements", []))
        require(len(p_sub) == 1, "Expected single path branch")
        pname = next(iter(p_sub))
        require(hour == exp_h and pname == exp_p, f"TGIF path/hour mismatch for ts={ts}: got {(hour, pname)} expected {(exp_h, exp_p)}")
        return ts, dayno, wday, hour, pname
    return ts, dayno, wday, None, None


def decode_div_by_zero(inst: dict) -> tuple[int, int]:
    elems = _prob_elems(inst)
    y = _int_val(elems, "y")
    z = _int_val(elems, "z")
    require(2 * y + 4 * z - 12 == 0, f"Decoded (y={y}, z={z}) does not zero denominator")
    return y, z


def decode_merge_sort_6(inst: dict) -> tuple[list[int], list[tuple[int, int]]]:
    elems = _prob_elems(inst)
    inputs = [_int_val(elems, f"a{i}") for i in range(6)]
    outputs = [(_int_val(elems, f"ov{t}"), _int_val(elems, f"oid{t}")) for t in range(6)]
    expected = merge_sort_stable_6(inputs)
    require(outputs == expected, f"Merge sort mismatch on {inputs}: got {outputs} expected {expected}")
    return inputs, outputs


# ---------------------------------------------------------------------------
# Workload Dispatcher
# ---------------------------------------------------------------------------

def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["sym_case"]
    sdir = root / "symbolic"

    if case == "sym-xor-swap":
        c = run(sdir / "xor-swap/xor-swap-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected unique XOR swap consistency instance")
        require(decode_xor_swap_static(c[0]) == (0x12345678, 0x9ABCDEF0, 0x9ABCDEF0, 0x12345678),
                "XOR swap consistency values mismatch")
        require(run(sdir / "xor-swap/xor-swap-equiv.cfr", "equiv", 1, True) == [],
                "XOR swap equivalence counterexample!")
        require(run(sdir / "xor-swap/xor-swap-alias-bug.cfr", "alias", 1, True) == [],
                "Aliased XOR swap preserved nonzero register!")

    elif case == "sym-xor-swap-temporal":
        c = run(sdir / "xor-swap/xor-swap-temporal-consistency.cfr", "consistency", 1, False)
        require(len(c) == 1, "Expected temporal XOR swap consistency trace")
        require(decode_xor_swap_temporal(c[0]) == (0x5A, 0xC3), "Temporal XOR swap consistency mismatch")
        require(run(sdir / "xor-swap/xor-swap-temporal-equiv.cfr", "equiv", 1, True) == [],
                "Temporal XOR swap equivalence failed!")

    elif case == "sym-endian-swap":
        c = run(sdir / "endian-swap/endian-swap-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected unique endian-swap consistency instance")
        require(decode_endian_swap(c[0]) == (0x12345678, 0x78563412), "Endian swap consistency mismatch")
        require(run(sdir / "endian-swap/endian-swap-equiv.cfr", "equiv", 1, True) == [],
                "Endian swap equivalence counterexample!")
        mut = run(sdir / "endian-swap/endian-swap-mutated.cfr", "mutated", 1, False)
        require(len(mut) == 1, "Mutated endian swap must yield counterexample")
        x, o = decode_endian_swap(mut[0])
        require(o != bswap32(x), "Mutated endian swap witness did not disagree with bswap32")

    elif case == "sym-fft-4-real":
        c = run(sdir / "fft/fft4-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected unique FFT4 consistency instance")
        fs = decode_fft4(c[0])
        expected = [10 + 0j, -2 + 2j, -2 + 0j, -2 - 2j]
        require(all(abs(a - b) < 1e-6 for a, b in zip(fs, expected)), f"FFT4 consistency mismatch: {fs}")
        require(run(sdir / "fft/fft4-equiv.cfr", "equiv", 1, True) == [], "FFT4 != DFT4!")
        require(run(sdir / "fft/fft4-roundtrip.cfr", "roundtrip", 1, True) == [], "IFFT4(FFT4(x)) != 4*x!")
        mut = run(sdir / "fft/fft4-mutated.cfr", "mutated", 1, False)
        require(len(mut) == 1, "Mutated FFT4 must yield counterexample")

    elif case == "sym-fft-8-real":
        c = run(sdir / "fft/fft8-consistency.cfr", "consistency", 1, False)
        require(len(c) == 1, "Expected FFT8 impulse consistency instance")
        fs = decode_fft8(c[0])
        for k in range(8):
            ref = complex(math.cos(-2 * math.pi * k / 8), math.sin(-2 * math.pi * k / 8))
            require(abs(fs[k] - ref) < 1e-3, f"FFT8 impulse mismatch at k={k}: {fs[k]} vs {ref}")
        require(run(sdir / "fft/fft8-equiv.cfr", "equiv", 1, True) == [], "FFT8 != DFT8!")
        mut = run(sdir / "fft/fft8-mutated.cfr", "mutated", 1, False)
        require(len(mut) == 1, "Mutated FFT8 must yield counterexample")

    elif case == "sym-crc32-sensitivity":
        c = run(sdir / "crc32-sym/crc32-sym-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected unique CRC32 symbolic consistency instance")
        out_val = _bits_val(_prob_elems(c[0]), "out", 32)
        require(out_val == crc32_sym_1byte(0), f"CRC32(0x00) mismatch: {hex(out_val)} != {hex(crc32_sym_1byte(0))}")
        require(run(sdir / "crc32-sym/crc32-sym-diff-equiv.cfr", "equiv", 1, True) == [],
                "4_CRC 1byte_tbl.txt sensitivity proof failed!")
        mut = run(sdir / "crc32-sym/crc32-sym-diff-mutated.cfr", "mutated", 1, False)
        require(len(mut) == 1, "Mutated 1byte_tbl.txt must produce counterexample")

    elif case == "sym-lcg-seed":
        s2 = run(sdir / "lcg/lcg-2outputs.cfr", "two-outputs", 8, True)
        seeds2 = {decode_lcg_seed(x, [4583, 16304]) for x in s2}
        require(len(s2) == 2 and seeds2 == {11223344, 1874369009},
                f"Expected exact 2 31-bit seeds for (4583, 16304), got {seeds2}")
        s3 = run(sdir / "lcg/lcg-3outputs.cfr", "three-outputs", 4, True)
        seeds3 = {decode_lcg_seed(x, [4583, 16304, 14440]) for x in s3}
        require(len(s3) == 1 and seeds3 == {11223344},
                f"Expected unique 31-bit seed 11223344 for 3 outputs, got {seeds3}")
        require(run(sdir / "lcg/lcg-bit31-invariance.cfr", "bit31-invariance", 1, True) == [],
                "LCG bit-31 unobservability failed!")

    elif case == "sym-tgif-friday":
        m = run(sdir / "tgif/tgif1-friday-min.cfr", "friday-min", 4, True)
        require(len(m) == 1 and decode_tgif(m[0], False) == (86400, 1, 5, None, None),
                "Minimal Friday timestamp must be unique 86400")
        require(run(sdir / "tgif/tgif1-friday-below-min.cfr", "below-min", 1, True) == [],
                "No positive Friday timestamp exists below 86400")
        nf = run(sdir / "tgif/tgif1-not-friday.cfr", "not-friday", 2, True)
        require(len(nf) == 1 and decode_tgif(nf[0], False) == (0, 0, 4, None, None),
                "Expected Thursday epoch witness 0")
        for label, fname, ts_exp in (
            ("witness-cbmc", "tgif1-witness-cbmc.cfr", 2977521920),
            ("witness-klee", "tgif1-witness-klee.cfr", 3359753856),
        ):
            w = run(sdir / "tgif" / fname, label, 2, True)
            require(len(w) == 1 and decode_tgif(w[0], False)[0] == ts_exp, f"TGIF1 {label} mismatch")

    elif case == "sym-tgif-party":
        m = run(sdir / "tgif/tgif2-party-min.cfr", "party-min", 4, True)
        require(len(m) == 1 and decode_tgif(m[0], True) == (151200, 1, 5, 18, "partyTime"),
                "Minimal partyTime timestamp must be unique 151200")
        require(run(sdir / "tgif/tgif2-party-below-min.cfr", "below-min", 1, True) == [],
                "No partyTime timestamp exists below 151200")
        p1 = run(sdir / "tgif/tgif2-path-notfriday.cfr", "notfriday", 2, True)
        require(len(p1) == 1 and decode_tgif(p1[0], True) == (0, 0, 4, 0, "notFriday"), "notFriday witness failed")
        p2 = run(sdir / "tgif/tgif2-path-fridayearly.cfr", "fridayearly", 2, True)
        require(len(p2) == 1 and decode_tgif(p2[0], True) == (86400, 1, 5, 0, "fridayEarly"), "fridayEarly witness failed")
        for label, fname, ts_exp in (
            ("witness-z3", "tgif2-witness-z3.cfr", 154799),
            ("witness-klee", "tgif2-witness-klee.cfr", 159744),
            ("witness-cbmc", "tgif2-witness-cbmc.cfr", 165600),
        ):
            w = run(sdir / "tgif" / fname, label, 2, True)
            require(len(w) == 1 and decode_tgif(w[0], True)[0] == ts_exp, f"TGIF2 {label} mismatch")

    elif case == "sym-div-by-zero":
        sols = run(sdir / "div-by-zero/div-by-zero-bounded.cfr", "bounded", 32, True)
        got = {decode_div_by_zero(x) for x in sols}
        expected = div_by_zero_bounded_solutions()
        require(len(sols) == len(expected) and got == expected and (0, 3) in got,
                f"div-by-zero mismatch: got {got} expected {expected}")
        require(run(sdir / "div-by-zero/div-by-zero-odd-y-unsat.cfr", "odd-y", 1, True) == [],
                "Odd y cannot satisfy 2y + 4z = 12")

    elif case == "sym-merge-sort":
        c = run(sdir / "merge-sort/merge-sort-concrete.cfr", "concrete", 2, True)
        require(len(c) == 1, "Expected unique concrete merge-sort execution")
        ins, outs = decode_merge_sort_6(c[0])
        require(ins == [22, 7, 2, 1, 8, 4] and outs == [(1, 3), (2, 2), (4, 5), (7, 1), (8, 4), (22, 0)],
                f"Concrete merge-sort mismatch: {outs}")
        sp = run(sdir / "merge-sort/merge-sort-synth-perm.cfr", "synth-perm", 4, True)
        require(len(sp) == 1, f"Expected unique 1..6 input for result.txt permutation, got {len(sp)}")
        s_ins, s_outs = decode_merge_sort_6(sp[0])
        require(s_ins == [6, 4, 2, 1, 5, 3] and [i for _, i in s_outs] == [3, 2, 5, 1, 4, 0],
                f"Synthesized permutation input mismatch: {s_ins}")
        require(run(sdir / "merge-sort/merge-sort-sorted-equiv.cfr", "sorted-equiv", 1, True) == [],
                "Merge sort produced unsorted or unstable output!")

    else:
        raise AssertionError(f"Unknown symbolic execution case: {case}")
