"""Independent oracles, strict decoders, and workload checker for Chapter 13 (CRC)."""
from __future__ import annotations

from pathlib import Path
from harness.common import named, require

POLY64_ECMA = 0xC96C5795D7870F42
MASK64 = (1 << 64) - 1
HEAD_BYTES = b"Hello, world!.. "
TAIL_BYTES = b" ... and goodbye"


# ---------------------------------------------------------------------------
# Independent reference semantics
# ---------------------------------------------------------------------------

def bitrev(width: int, value: int) -> int:
    out = 0
    for i in range(width):
        if (value >> i) & 1:
            out |= 1 << (width - 1 - i)
    return out


def crc64_ecma(data: bytes) -> int:
    """Reference CRC-64-ECMA from CRC/KLEE/klee_CRC64.c."""
    crc = MASK64
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc >> 1) ^ POLY64_ECMA) if (crc & 1) else (crc >> 1)
    return crc ^ MASK64


def crc_param(
    width: int,
    poly: int,
    data: bytes,
    *,
    init_ones: bool,
    reflect_in: bool,
    xor_out: bool,
    reflect_out: bool,
) -> int:
    """Reference parameterized CRC matching CRC/cracker/CRC_cracker.py."""
    mask = (1 << width) - 1
    state = mask if init_ones else 0
    for b in data:
        inp = b if reflect_in else bitrev(8, b)
        state ^= inp
        for _ in range(8):
            state = ((state >> 1) ^ poly) if (state & 1) else (state >> 1)
    if xor_out:
        state ^= mask
    if not reflect_out:
        state = bitrev(width, state)
    return state & mask


# Exact expected solution sets verified independently against CRC_cracker.py
EXPECTED_CRC16_TIED = {
    (0xA001, False, True, False, True),
}

EXPECTED_CRC16_MODBUS = {
    (0xA001, True, True, False, True),
}

# Book p. 363 printed 9 solutions caused by untied per-sample init/XORout/ReflectOut:
# (poly, reflect_in, (init0, init1), (xor0, xor1), (refout0, refout1))
EXPECTED_CRC16_SOURCE_UNTIED_POLYS = {
    0x96BC, 0x7CFC, 0x5814, 0x6182, 0xA287, 0x726B, 0x41C1, 0xE83D, 0xA001,
}

EXPECTED_CRC32_TIED = {
    (0xEDB88320, True, True, True, True),
}

EXPECTED_CRC64_JONES = {
    (0x95AC9329AC4BC9B5, False, True, False, True),
    (0x9E91AC0C130E1B5E, False, False, False, False),
}

EXPECTED_CRC64_XZ = {
    (0xC96C5795D7870F42, True, True, True, True),
    (0x4724328CB282FAC1, True, True, True, True),
}

EXPECTED_CRC64_ISO_2SAMPLE = {
    (0xD800000000000000, False, True, False, True),
    (0x0000000000000D80, False, False, False, False),
}

# Book p. 364 all 21 solutions for 1-sample CRC-64-ISO (["\x01"] -> [0x01B0000000000000])
EXPECTED_CRC64_ISO_1SAMPLE = {
    (0xD800000000000000, False, True, False, True),
    (0xFE4FFFFFFFFFFFFF, False, False, True, True),
    (0xFFFFFFFFFFFFF27F, False, False, True, False),
    (0x0000000000000D80, False, False, False, False),
    (0x01B0000000000000, False, False, False, True),
    (0xA7FFFFFFFFFFFFBF, True, False, False, True),
    (0x000000000006C000, False, True, False, False),
    (0x00B40B40B40B4816, True, True, False, False),
    (0xE73CF3CF3CF3CF3C, True, False, True, True),
    (0x53FFFFFFFFFFFFFF, True, True, False, True),
    (0x7FFFFFFFFFF93FBF, True, False, False, False),
    (0xCC2055DC9E9BC60F, True, False, True, True),
    (0x3FFFFFFFFFFC9FFF, True, True, False, False),
    (0x9FD82E25ACC7FCF3, True, False, True, False),
    (0x0367A57106CF7678, True, False, False, False),
    (0x092492492492E924, True, True, False, False),
    (0x1D24924924924924, True, True, False, True),
    (0x00000000000031BA, False, True, False, False),
    (0x0153225B1D0D61AF, True, False, False, False),
    (0x0461861861861861, True, True, False, True),
    (0x030C30C30C30F861, True, True, False, False),
}

EXPECTED_CRC64_ECMA182 = {
    (0xC96C5795D7870F42, False, False, False, False),
}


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
    val = 0
    for k in range(width):
        if _plain_bit(elems, f"{prefix}{k}"):
            val |= 1 << k
    return val


def decode_crc64_buffer(
    inst: dict,
    *,
    length: int,
    mode: str,
    fixed_prefix: bytes = b"",
    fixed_suffix: bytes = b"",
) -> bytes:
    elems = _prob_elems(inst)
    sym_start = len(fixed_prefix)
    sym_end = length - len(fixed_suffix)
    buf = bytearray(fixed_prefix)
    for pos in range(sym_start, sym_end):
        if mode == "lower":
            lo5 = sum((1 << b) for b in range(5) if _plain_bit(elems, f"c{pos}_{b}"))
            require(1 <= lo5 <= 26, f"Decoded lowercase index out of range at pos {pos}: {lo5}")
            buf.append(0x60 | lo5)
        elif mode == "hex":
            is_alpha = _plain_bit(elems, f"c{pos}_6")
            lo4 = sum((1 << b) for b in range(4) if _plain_bit(elems, f"c{pos}_{b}"))
            if is_alpha:
                require(1 <= lo4 <= 6, f"Decoded hex letter out of range at pos {pos}: {lo4}")
                buf.append(0x60 | lo4)
            else:
                require(0 <= lo4 <= 9, f"Decoded hex digit out of range at pos {pos}: {lo4}")
                buf.append(0x30 | lo4)
        elif mode == "any":
            buf.append(sum((1 << b) for b in range(8) if _plain_bit(elems, f"c{pos}_{b}")))
        else:
            raise ValueError(f"Unknown mode: {mode}")
    buf.extend(fixed_suffix)
    require(len(buf) == length, "Decoded CRC64 buffer has wrong length")
    return bytes(buf)


def decode_cracker_tied(
    inst: dict, width: int, samples: list[bytes], must_be: list[int]
) -> tuple[int, bool, bool, bool, bool]:
    elems = _prob_elems(inst)
    poly = _bits_val(elems, "p", width)
    init_ones = _plain_bit(elems, "initOnes")
    reflect_in = _plain_bit(elems, "reflectIn")
    xor_out = _plain_bit(elems, "xorOut")
    reflect_out = _plain_bit(elems, "reflectOut")
    for sample, target in zip(samples, must_be):
        got = crc_param(
            width,
            poly,
            sample,
            init_ones=init_ones,
            reflect_in=reflect_in,
            xor_out=xor_out,
            reflect_out=reflect_out,
        )
        require(
            got == target,
            f"Decoded CRC-{width} poly={hex(poly)} gives {hex(got)} != {hex(target)} on {sample!r}",
        )
    return (poly, init_ones, reflect_in, xor_out, reflect_out)


def decode_cracker_untied(
    inst: dict, width: int, samples: list[bytes], must_be: list[int]
) -> tuple[int, bool, tuple[bool, ...], tuple[bool, ...], tuple[bool, ...]]:
    elems = _prob_elems(inst)
    poly = _bits_val(elems, "p", width)
    reflect_in = _plain_bit(elems, "reflectIn")
    inits = tuple(_plain_bit(elems, f"initOnes{si}") for si in range(len(samples)))
    xors = tuple(_plain_bit(elems, f"xorOut{si}") for si in range(len(samples)))
    refs = tuple(_plain_bit(elems, f"reflectOut{si}") for si in range(len(samples)))
    for si, (sample, target) in enumerate(zip(samples, must_be)):
        got = crc_param(
            width,
            poly,
            sample,
            init_ones=inits[si],
            reflect_in=reflect_in,
            xor_out=xors[si],
            reflect_out=refs[si],
        )
        require(
            got == target,
            f"Decoded untied CRC-{width} sample {si} poly={hex(poly)} gives {hex(got)} != {hex(target)}",
        )
    return (poly, reflect_in, inits, xors, refs)


def decode_cracker_16_temporal(
    trace: dict, samples: list[int], must_be: list[int]
) -> tuple[int, bool, bool, bool, bool]:
    states = trace.get("states", [])
    require(len(states) >= 9, f"Expected >= 9 LFSR ticks, got {len(states)}")
    r0 = named(states[0].get("elements", []))
    require("Poly" in r0, "Missing Poly in temporal trace")
    poly = _bits_val(named(r0["Poly"].get("elements", [])), "p", 16)
    init_ones = _plain_bit(r0, "initOnes")
    reflect_in = _plain_bit(r0, "reflectIn")
    xor_out = _plain_bit(r0, "xorOut")
    reflect_out = _plain_bit(r0, "reflectOut")

    # Verify every single LFSR tick 0..8 against exact shift/XOR reference semantics
    cur = []
    for byte in samples:
        st = (0xFFFF if init_ones else 0) ^ (byte if reflect_in else bitrev(8, byte))
        cur.append(st)
    for t in range(9):
        rt = named(states[t].get("elements", []))
        tick_elems = named(rt["tick"].get("elements", []))
        require(set(tick_elems) == {f"t{t}"}, f"Expected tick t{t}, got {set(tick_elems)}")
        for si in range(len(samples)):
            s_val = _bits_val(named(rt[f"S{si}"].get("elements", [])), "b", 16)
            require(
                s_val == cur[si],
                f"LFSR S{si} mismatch at tick {t}: got {hex(s_val)} expected {hex(cur[si])}",
            )
        if t < 8:
            cur = [((v >> 1) ^ poly) if (v & 1) else (v >> 1) for v in cur]

    for byte, target in zip(samples, must_be):
        got = crc_param(
            16,
            poly,
            bytes([byte]),
            init_ones=init_ones,
            reflect_in=reflect_in,
            xor_out=xor_out,
            reflect_out=reflect_out,
        )
        require(got == target, "Temporal CRC-16 parameters disagree with target")
    return (poly, init_ones, reflect_in, xor_out, reflect_out)


# ---------------------------------------------------------------------------
# Workload Dispatcher
# ---------------------------------------------------------------------------

def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["crc_case"]
    cdir = root / "crc"

    if case == "crc64-alter-1":
        w = run(cdir / "crc64/crc64-alter-1-witness.cfr", "witness", 2, True)
        require(len(w) == 1, f"Expected unique alter-1 witness, got {len(w)}")
        wb = decode_crc64_buffer(w[0], length=46, mode="lower", fixed_prefix=HEAD_BYTES, fixed_suffix=TAIL_BYTES)
        require(wb == HEAD_BYTES + b"xnzhtcktymchxy" + TAIL_BYTES and crc64_ecma(wb) == 0x12345678ABCDEF12,
                "Published alter-1 witness mismatch")
        f = run(cdir / "crc64/crc64-alter-1-free.cfr", "free", 1, False)
        require(len(f) == 1, "Expected synthesized alter-1 buffer")
        fb = decode_crc64_buffer(f[0], length=46, mode="lower", fixed_prefix=HEAD_BYTES, fixed_suffix=TAIL_BYTES)
        require(crc64_ecma(fb) == 0x12345678ABCDEF12, f"Synthesized alter-1 CRC mismatch: {hex(crc64_ecma(fb))}")
        require(run(cdir / "crc64/crc64-alter-1-mutated.cfr", "mutated", 1, True) == [],
                "Mutated alter-1 witness should be UNSAT")

    elif case == "crc64-alter-2-fixed-point":
        w = run(cdir / "crc64/crc64-alter-2-witness.cfr", "witness", 2, True)
        require(len(w) == 1, f"Expected unique alter-2 witness, got {len(w)}")
        wb = decode_crc64_buffer(w[0], length=46, mode="any", fixed_prefix=HEAD_BYTES, fixed_suffix=TAIL_BYTES)
        mid_w = int.from_bytes(wb[16:24], "little")
        require(mid_w == 0xEF58D2051498C60D and crc64_ecma(wb) == mid_w,
                "Published alter-2 fixed-point witness mismatch")
        f = run(cdir / "crc64/crc64-alter-2-free.cfr", "free", 1, False)
        require(len(f) == 1, "Expected synthesized alter-2 fixed-point buffer")
        fb = decode_crc64_buffer(f[0], length=46, mode="any", fixed_prefix=HEAD_BYTES, fixed_suffix=TAIL_BYTES)
        mid_f = int.from_bytes(fb[16:24], "little")
        require(crc64_ecma(fb) == mid_f, f"Synthesized alter-2 fixed-point failed: {hex(crc64_ecma(fb))} != {hex(mid_f)}")
        require(run(cdir / "crc64/crc64-alter-2-mutated.cfr", "mutated", 1, True) == [],
                "Mutated alter-2 witness should be UNSAT")

    elif case == "crc64-recover-undisciplined":
        sols = run(cdir / "crc64/crc64-undisciplined-unique.cfr", "unique", 2, True)
        require(len(sols) == 1, f"Expected unique 'undisciplined' recovery, got {len(sols)}")
        got = decode_crc64_buffer(sols[0], length=13, mode="lower")
        require(got == b"undisciplined" and crc64_ecma(got) == 0x811265A32D6AC13A,
                f"Unexpected recovered string: {got!r}")
        require(run(cdir / "crc64/crc64-undisciplined-mutated.cfr", "mutated", 1, True) == [],
                "Mutated 'undisciplinee' should be UNSAT")

    elif case == "crc64-zero-14lower":
        w = run(cdir / "crc64/crc64-zero-14lower-witness.cfr", "witness", 2, True)
        require(len(w) == 1, f"Expected unique zero-14lower witness, got {len(w)}")
        wb = decode_crc64_buffer(w[0], length=14, mode="lower")
        require(wb == b"adnwsskbroggni" and crc64_ecma(wb) == 0, "Published zero-14lower witness mismatch")
        f = run(cdir / "crc64/crc64-zero-14lower-free.cfr", "free", 1, False)
        require(len(f) == 1, "Expected synthesized zero-14lower string")
        fb = decode_crc64_buffer(f[0], length=14, mode="lower")
        require(crc64_ecma(fb) == 0, f"Synthesized zero-14lower CRC != 0: {hex(crc64_ecma(fb))}")
        require(run(cdir / "crc64/crc64-zero-14lower-mutated.cfr", "mutated", 1, True) == [],
                "Mutated zero-14lower witness should be UNSAT")

    elif case == "crc64-zero-16hex-witness":
        w = run(cdir / "crc64/crc64-zero-16hex-witness.cfr", "witness", 2, True)
        require(len(w) == 1, "Expected unique 16-hex published witness")
        wb = decode_crc64_buffer(w[0], length=16, mode="hex")
        require(wb == b"8493a5648600c495" and crc64_ecma(wb) == 0, "Published 16-hex witness mismatch")
        s = run(cdir / "crc64/crc64-zero-16hex-suffix.cfr", "suffix", 2, True)
        require(len(s) == 1, f"Expected unique 8-hex suffix recovery, got {len(s)}")
        sb = decode_crc64_buffer(s[0], length=16, mode="hex")
        require(sb == b"8493a5648600c495" and crc64_ecma(sb) == 0, f"Unexpected 8-hex suffix: {sb!r}")
        require(run(cdir / "crc64/crc64-zero-16hex-mutated.cfr", "mutated", 1, True) == [],
                "Mutated 16-hex witness should be UNSAT")

    elif case == "crc64-zero-16hex-free":
        f = run(cdir / "crc64/crc64-zero-16hex-free.cfr", "free", 1, False)
        require(len(f) == 1, "Expected synthesized 16-hex string")
        fb = decode_crc64_buffer(f[0], length=16, mode="hex")
        require(crc64_ecma(fb) == 0, f"Synthesized 16-hex CRC != 0: {hex(crc64_ecma(fb))}")

    elif case == "crc-cracker-16-tied":
        sols = run(cdir / "cracker/crc-cracker-16-tied.cfr", "enum", 8, True)
        got = {decode_cracker_tied(x, 16, [b"\x01", b"\x02"], [0xC0C1, 0xC181]) for x in sols}
        require(len(sols) == 1 and got == EXPECTED_CRC16_TIED, f"CRC-16 tied mismatch: {got}")

    elif case == "crc-cracker-16-source-untied":
        sols = run(cdir / "cracker/crc-cracker-16-source-untied.cfr", "enum", 16, True)
        decoded = [decode_cracker_untied(x, 16, [b"\x01", b"\x02"], [0xC0C1, 0xC181]) for x in sols]
        polys = {row[0] for row in decoded}
        require(len(sols) == 9 and polys == EXPECTED_CRC16_SOURCE_UNTIED_POLYS,
                f"CRC-16 source-untied expected 9 polys, got {len(sols)}: {[hex(p) for p in polys]}")
        tied_count = sum(1 for _, _, inits, xors, refs in decoded
                         if inits[0] == inits[1] and xors[0] == xors[1] and refs[0] == refs[1])
        require(tied_count == 1, f"Expected exactly 1 consistently tied solution among 9, got {tied_count}")

    elif case == "crc-cracker-16-temporal":
        sols = run(cdir / "cracker/crc-cracker-16-temporal.cfr", "enum", 4, True)
        got = {decode_cracker_16_temporal(x, [1, 2], [0xC0C1, 0xC181]) for x in sols}
        require(len(sols) == 1 and got == EXPECTED_CRC16_TIED, f"Temporal CRC-16 mismatch: {got}")

    elif case == "crc-cracker-16-modbus":
        sols = run(cdir / "cracker/crc-cracker-16-modbus.cfr", "enum", 8, True)
        got = {decode_cracker_tied(x, 16, [b"\x01", b"\x02"], [0x807E, 0x813E]) for x in sols}
        require(len(sols) == 1 and got == EXPECTED_CRC16_MODBUS, f"CRC-16 Modbus mismatch: {got}")

    elif case == "crc-cracker-32":
        sols = run(cdir / "cracker/crc-cracker-32.cfr", "enum", 8, True)
        got = {decode_cracker_tied(x, 32, [b"\x01", b"\x02"], [0xA505DF1B, 0x3C0C8EA1]) for x in sols}
        require(len(sols) == 1 and got == EXPECTED_CRC32_TIED, f"CRC-32 mismatch: {got}")

    elif case == "crc-cracker-32-text":
        sols = run(cdir / "cracker/crc-cracker-32-text.cfr", "enum", 8, True)
        got = {decode_cracker_tied(x, 32, [b"0", b"1"], [0xF4DBDF21, 0x83DCEFB7]) for x in sols}
        require(len(sols) == 1 and got == EXPECTED_CRC32_TIED, f"CRC-32 text mismatch: {got}")

    elif case == "crc-cracker-64-jones":
        sols = run(cdir / "cracker/crc-cracker-64-jones.cfr", "enum", 8, True)
        got = {decode_cracker_tied(x, 64, [b"\x01", b"\x02"], [0x7AD870C830358979, 0xF5B0E190606B12F2]) for x in sols}
        require(len(sols) == 2 and got == EXPECTED_CRC64_JONES, f"CRC-64-Jones mismatch: {got}")

    elif case == "crc-cracker-64-xz":
        sols = run(cdir / "cracker/crc-cracker-64-xz.cfr", "enum", 8, True)
        got = {decode_cracker_tied(x, 64, [b"\x01", b"\x02"], [0xAC83EDCD67C06036, 0xEB299724CC279F02]) for x in sols}
        require(len(sols) == 2 and got == EXPECTED_CRC64_XZ, f"CRC-64-XZ mismatch: {got}")

    elif case == "crc-cracker-64-iso-2sample":
        sols = run(cdir / "cracker/crc-cracker-64-iso-2sample.cfr", "enum", 8, True)
        got = {decode_cracker_tied(x, 64, [b"\x01", b"\x02"], [0x01B0000000000000, 0x0360000000000000]) for x in sols}
        require(len(sols) == 2 and got == EXPECTED_CRC64_ISO_2SAMPLE, f"CRC-64-ISO 2-sample mismatch: {got}")

    elif case == "crc-cracker-64-iso-1sample":
        sols = run(cdir / "cracker/crc-cracker-64-iso-1sample.cfr", "enum", 32, True)
        got = {decode_cracker_tied(x, 64, [b"\x01"], [0x01B0000000000000]) for x in sols}
        require(len(sols) == 21 and got == EXPECTED_CRC64_ISO_1SAMPLE,
                f"CRC-64-ISO 1-sample expected 21 solutions, got {len(sols)}")

    elif case == "crc-cracker-64-ecma182":
        sols = run(cdir / "cracker/crc-cracker-64-ecma182.cfr", "enum", 8, True)
        got = {decode_cracker_tied(x, 64, [b"\x01", b"\x02"], [0x42F0E1EBA9EA3693, 0x85E1C3D753D46D26]) for x in sols}
        require(len(sols) == 1 and got == EXPECTED_CRC64_ECMA182, f"CRC-64-ECMA-182 mismatch: {got}")

    else:
        raise AssertionError(f"Unknown CRC case: {case}")
