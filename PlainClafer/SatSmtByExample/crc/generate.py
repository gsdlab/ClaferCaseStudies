"""Generate native bv<N> + indexed-sequence Clafer models for Chapter 13 (CRC)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
POLY64_ECMA = 0xC96C5795D7870F42
HEAD_BYTES = b"Hello, world!.. "
TAIL_BYTES = b" ... and goodbye"

# Published KLEE / CBMC witnesses from CRC/KLEE/ and CRC/CBMC/
WITNESS_ALTER1 = HEAD_BYTES + b"xnzhtcktymchxy" + TAIL_BYTES
WITNESS_ALTER1_MUT = HEAD_BYTES + b"xnzhtcktymchxz" + TAIL_BYTES
WITNESS_ALTER2 = (
    HEAD_BYTES
    + b"\r\xc6\x98\x14\x05\xd2X\xef\xc2^\r\x01\x1b\xc9"
    + TAIL_BYTES
)
WITNESS_ALTER2_MUT = (
    HEAD_BYTES
    + b"\x0c\xc6\x98\x14\x05\xd2X\xef\xc2^\r\x01\x1b\xc9"
    + TAIL_BYTES
)
WITNESS_UNDISC_MUT = b"undisciplinee"
WITNESS_ZERO14 = b"adnwsskbroggni"
WITNESS_ZERO14_MUT = b"adnwsskbroggnj"
WITNESS_HEX16 = b"8493a5648600c495"
WITNESS_HEX16_MUT = b"8493a5648600c496"


def bitrev(width: int, value: int) -> int:
    out = 0
    for i in range(width):
        if (value >> i) & 1:
            out |= 1 << (width - 1 - i)
    return out


def _crc64_ecma_step_const(crc: int, data: bytes) -> int:
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc >> 1) ^ POLY64_ECMA) if (crc & 1) else (crc >> 1)
    return crc


def _crc64_ecma_model(
    *,
    header: str,
    length: int,
    mode: str,
    target: int | None = None,
    fixed_prefix: bytes = b"",
    fixed_suffix: bytes = b"",
    self_ref_offset: int | None = None,
    fix_bytes: dict[int, int] | None = None,
) -> str:
    """Emit concise native bv64/bv8 + indexed-sequence CRC-64-ECMA model."""
    sym_start = len(fixed_prefix)
    sym_end = length - len(fixed_suffix)
    fix_map = fix_bytes or {}
    lines = [
        f"// {header}",
        "Problem",
        f"    c[{length}] -> bv8",
    ]
    for i, b in enumerate(fixed_prefix):
        lines.append(f"    [ c[{i}] = 0x{b:02X} ]")
    for i, b in enumerate(fixed_suffix):
        lines.append(f"    [ c[{sym_end + i}] = 0x{b:02X} ]")

    if mode == "lower":
        lines += [
            f"    for i in {sym_start}..{sym_end - 1}",
            "        [ c[i] >= 0x61 && c[i] <= 0x7A ]",
        ]
    elif mode == "hex":
        lines += [
            f"    for i in {sym_start}..{sym_end - 1}",
            "        [ (c[i] >= 0x30 && c[i] <= 0x39) || (c[i] >= 0x61 && c[i] <= 0x66) ]",
        ]
    elif mode != "any":
        raise ValueError(f"Unknown CRC64 mode: {mode}")

    for pos in sorted(fix_map):
        lines.append(f"    [ c[{pos}] = 0x{fix_map[pos]:02X} ]")

    # Pre-fold any constant leading prefix so only remaining bytes enter the LFSR state array
    init_crc = _crc64_ecma_step_const(0xFFFFFFFFFFFFFFFF, fixed_prefix)
    rem_bytes = length - sym_start
    poly_hex = f"0x{POLY64_ECMA:016X}"
    step = " ".join(
        f"let x{k + 1} = (x{k} >>> 1) ^ ((-(x{k} & 1)) & {poly_hex}) in"
        for k in range(7)
    )
    lines += [
        f"    s[{rem_bytes + 1}] -> bv64",
        f"    [ s[0] = 0x{init_crc:016X} ]",
        f"    for pos in 0..{rem_bytes - 1}",
        f"        [ let x0 = s[pos] ^ zext(c[pos + {sym_start}], 64) in {step} s[pos + 1] = (x7 >>> 1) ^ ((-(x7 & 1)) & {poly_hex}) ]",
    ]

    if self_ref_offset is not None:
        cat_args = ", ".join(f"c[{self_ref_offset + k}]" for k in range(7, -1, -1))
        lines.append(f"    [ ~s[{rem_bytes}] = bvconcat({cat_args}) ]")
    else:
        assert target is not None
        lines.append(f"    [ ~s[{rem_bytes}] = 0x{target:016X} ]")

    return "\n".join(lines) + "\n"


def _bv_hex(width: int, val: int) -> str:
    return f"bv{width}(0x{val:0{width // 4}X})"


def _crc_cracker_static_model(
    *,
    header: str,
    width: int,
    samples: list[bytes],
    must_be: list[int],
    tied: bool = True,
) -> str:
    """Emit concise native bv<W> + indexed-sequence CRC parameter cracker (§13.3)."""
    all_ones = (1 << width) - 1
    lines = [
        f"// {header}",
        "Problem",
        f"    poly -> bv{width}",
        "    reflectIn ?",
    ]
    if tied:
        lines += ["    initOnes ?", "    xorOut ?", "    reflectOut ?"]
    else:
        for si in range(len(samples)):
            lines += [f"    initOnes{si} ?", f"    xorOut{si} ?", f"    reflectOut{si} ?"]

    for si, (sample, target) in enumerate(zip(samples, must_be)):
        init_var = "initOnes" if tied else f"initOnes{si}"
        xor_var = "xorOut" if tied else f"xorOut{si}"
        ref_var = "reflectOut" if tied else f"reflectOut{si}"
        steps = len(sample) * 8
        lines.append(f"    s{si}[{steps + 1}] -> bv{width}")
        lines.append(f"    [ s{si}[0] = (if {init_var} then {_bv_hex(width, all_ones)} else bv{width}(0)) ]")
        for bi, byte in enumerate(sample):
            rev_b = bitrev(8, byte)
            base = bi * 8
            in_expr = (
                f"(if reflectIn then {_bv_hex(width, byte)} else {_bv_hex(width, rev_b)})"
                if byte != rev_b
                else _bv_hex(width, byte)
            )
            lines += [
                "    for r in 0..7",
                "        if r = 0",
                f"            [ let x = s{si}[{base}] ^ {in_expr} in s{si}[{base} + 1] = (x >>> 1) ^ ((-(x & 1)) & poly) ]",
                "        else",
                f"            [ s{si}[{base} + r + 1] = (s{si}[{base} + r] >>> 1) ^ ((-(s{si}[{base} + r] & 1)) & poly) ]",
            ]
        rev_t = bitrev(width, target)
        t_expr = (
            f"(if {ref_var} then {_bv_hex(width, target)} else {_bv_hex(width, rev_t)})"
            if target != rev_t
            else _bv_hex(width, target)
        )
        lines.append(
            f"    [ s{si}[{steps}] = {t_expr} ^ (if {xor_var} then {_bv_hex(width, all_ones)} else bv{width}(0)) ]"
        )

    return "\n".join(lines) + "\n"


def _crc_cracker_16_temporal_model(
    *,
    header: str,
    samples: list[int],
    must_be: list[int],
) -> str:
    """Emit temporal LFSR CRC-16 parameter cracker (--tl 9, ticks t0..t8) in native bv16."""
    lines = [
        f"// {header}",
        "final poly -> bv16",
        "final reflectIn ?",
        "final initOnes ?",
        "final xorOut ?",
        "final reflectOut ?",
        "xor tick",
        "    initial t0 --> t1",
        "    t1 --> t2",
        "    t2 --> t3",
        "    t3 --> t4",
        "    t4 --> t5",
        "    t5 --> t6",
        "    t6 --> t7",
        "    t7 --> t8",
        "    t8 --> t8",
        "abstract final Crc16Lane",
        "    s -> bv16",
        "    [ !tick.t8 => (let cur = s.dref in X (s = (cur >>> 1) ^ ((-(cur & 1)) & poly))) ]",
        "    [ tick.t8 => (let cur = s.dref in X (s = cur)) ]",
    ]
    for si, (byte, target) in enumerate(zip(samples, must_be)):
        rev_b = bitrev(8, byte)
        rev_t = bitrev(16, target)
        in_expr = f"(if reflectIn then bv16(0x{byte:04X}) else bv16(0x{rev_b:04X}))"
        t_expr = f"(if reflectOut then bv16(0x{target:04X}) else bv16(0x{rev_t:04X}))"
        lines += [
            f"final S{si} : Crc16Lane",
            f"    [ tick.t0 => s = (if initOnes then bv16(0xFFFF) else bv16(0)) ^ {in_expr} ]",
            f"    [ tick.t8 => s = {t_expr} ^ (if xorOut then bv16(0xFFFF) else bv16(0)) ]",
        ]
    return "\n".join(lines) + "\n"


def build_all() -> dict[Path, str]:
    files: dict[Path, str] = {}

    def add(rel: str, text: str) -> None:
        files[ROOT / rel] = text

    # §13.1.1 Buffer alteration case #1 (klee_CRC64.c)
    add(
        "crc64/crc64-alter-1-witness.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.1.1 klee_CRC64.c: published witness 'xnzhtcktymchxy' -> 0x12345678abcdef12",
            length=46,
            mode="lower",
            target=0x12345678ABCDEF12,
            fixed_prefix=HEAD_BYTES,
            fixed_suffix=TAIL_BYTES,
            fix_bytes={i: WITNESS_ALTER1[i] for i in range(16, 30)},
        ),
    )
    add(
        "crc64/crc64-alter-1-free.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.1.1 klee_CRC64.c: free synthesis of 14 lowercase middle bytes -> 0x12345678abcdef12",
            length=46,
            mode="lower",
            target=0x12345678ABCDEF12,
            fixed_prefix=HEAD_BYTES,
            fixed_suffix=TAIL_BYTES,
        ),
    )
    add(
        "crc64/crc64-alter-1-mutated.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.1.1 klee_CRC64.c: 1-char mutated witness 'xnzhtcktymchxz' (must be UNSAT)",
            length=46,
            mode="lower",
            target=0x12345678ABCDEF12,
            fixed_prefix=HEAD_BYTES,
            fixed_suffix=TAIL_BYTES,
            fix_bytes={i: WITNESS_ALTER1_MUT[i] for i in range(16, 30)},
        ),
    )

    # §13.1.2 Buffer alteration case #2 (klee_CRC64_v2.c, self-fixed-point)
    add(
        "crc64/crc64-alter-2-witness.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.1.2 klee_CRC64_v2.c: published self-referential witness 0xef58d2051498c60d",
            length=46,
            mode="any",
            fixed_prefix=HEAD_BYTES,
            fixed_suffix=TAIL_BYTES,
            self_ref_offset=16,
            fix_bytes={i: WITNESS_ALTER2[i] for i in range(16, 30)},
        ),
    )
    add(
        "crc64/crc64-alter-2-free.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.1.2 klee_CRC64_v2.c: free self-referential CRC64(buf) == LE64(buf[16..23])",
            length=46,
            mode="any",
            fixed_prefix=HEAD_BYTES,
            fixed_suffix=TAIL_BYTES,
            self_ref_offset=16,
        ),
    )
    add(
        "crc64/crc64-alter-2-mutated.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.1.2 klee_CRC64_v2.c: 1-bit flipped published witness (must be UNSAT)",
            length=46,
            mode="any",
            fixed_prefix=HEAD_BYTES,
            fixed_suffix=TAIL_BYTES,
            self_ref_offset=16,
            fix_bytes={i: WITNESS_ALTER2_MUT[i] for i in range(16, 30)},
        ),
    )

    # §13.1.3 & §13.2 Recovering 'undisciplined' from CRC64 == 0x811265a32d6ac13a
    add(
        "crc64/crc64-undisciplined-unique.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.1.3/§13.2 klee_CRC64_undisciplined.c / CBMC_crc64_find.c: recover unique 13-char lowercase string",
            length=13,
            mode="lower",
            target=0x811265A32D6AC13A,
        ),
    )
    add(
        "crc64/crc64-undisciplined-mutated.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.1.3 mutated input 'undisciplinee' (must be UNSAT)",
            length=13,
            mode="lower",
            target=0x811265A32D6AC13A,
            fix_bytes={i: WITNESS_UNDISC_MUT[i] for i in range(13)},
        ),
    )

    # §13.1.4 & §13.2 Finding 14-lowercase string with CRC64 == 0
    add(
        "crc64/crc64-zero-14lower-witness.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.1.4/§13.2 klee_CRC64_zero.c: published witness 'adnwsskbroggni' -> CRC64 == 0",
            length=14,
            mode="lower",
            target=0,
            fix_bytes={i: WITNESS_ZERO14[i] for i in range(14)},
        ),
    )
    add(
        "crc64/crc64-zero-14lower-free.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.1.4/§13.2 klee_CRC64_zero.c / CBMC_crc64_find_2.c: free 14-lowercase -> CRC64 == 0",
            length=14,
            mode="lower",
            target=0,
        ),
    )
    add(
        "crc64/crc64-zero-14lower-mutated.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.1.4 mutated witness 'adnwsskbroggnj' (must be UNSAT)",
            length=14,
            mode="lower",
            target=0,
            fix_bytes={i: WITNESS_ZERO14_MUT[i] for i in range(14)},
        ),
    )

    # §13.2 CBMC_crc64_find_3.c (16 hex chars -> CRC64 == 0)
    add(
        "crc64/crc64-zero-16hex-witness.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.2 CBMC_crc64_find_3.c: published witness '8493a5648600c495' -> CRC64 == 0",
            length=16,
            mode="hex",
            target=0,
            fix_bytes={i: WITNESS_HEX16[i] for i in range(16)},
        ),
    )
    add(
        "crc64/crc64-zero-16hex-suffix.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.2 CBMC_crc64_find_3.c: prefix '8493a564' fixed, freely recover unique 8-hex suffix '8600c495'",
            length=16,
            mode="hex",
            target=0,
            fix_bytes={i: WITNESS_HEX16[i] for i in range(8)},
        ),
    )
    add(
        "crc64/crc64-zero-16hex-mutated.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.2 CBMC_crc64_find_3.c: mutated witness '8493a5648600c496' (must be UNSAT)",
            length=16,
            mode="hex",
            target=0,
            fix_bytes={i: WITNESS_HEX16_MUT[i] for i in range(16)},
        ),
    )
    add(
        "crc64/crc64-zero-16hex-free.cfr",
        _crc64_ecma_model(
            header="Ch13 §13.2 CBMC_crc64_find_3.c: full free 16-hex -> CRC64 == 0 (native CBMC+Z3 took 8m 30s)",
            length=16,
            mode="hex",
            target=0,
        ),
    )

    # §13.3 CRC_cracker.py parameter recovery
    add(
        "cracker/crc-cracker-16-tied.cfr",
        _crc_cracker_static_model(
            header="Ch13 §13.3 CRC-16 with parameters tied across both samples (unique poly=0xa001)",
            width=16,
            samples=[b"\x01", b"\x02"],
            must_be=[0xC0C1, 0xC181],
            tied=True,
        ),
    )
    add(
        "cracker/crc-cracker-16-source-untied.cfr",
        _crc_cracker_static_model(
            header="Ch13 §13.3 CRC-16 literal source CRC_cracker.py (untied per-sample init/XORout/ReflectOut -> 9 solutions)",
            width=16,
            samples=[b"\x01", b"\x02"],
            must_be=[0xC0C1, 0xC181],
            tied=False,
        ),
    )
    add(
        "cracker/crc-cracker-16-temporal.cfr",
        _crc_cracker_16_temporal_model(
            header="Ch13 §13.3 CRC-16 temporal 9-state LFSR parameter recovery (unique poly=0xa001)",
            samples=[1, 2],
            must_be=[0xC0C1, 0xC181],
        ),
    )
    add(
        "cracker/crc-cracker-16-modbus.cfr",
        _crc_cracker_static_model(
            header="Ch13 §13.3 CRC-16 Modbus (unique poly=0xa001, init=0xffff)",
            width=16,
            samples=[b"\x01", b"\x02"],
            must_be=[0x807E, 0x813E],
            tied=True,
        ),
    )
    add(
        "cracker/crc-cracker-32.cfr",
        _crc_cracker_static_model(
            header="Ch13 §13.3 CRC-32 default knob (unique poly=0xedb88320, init=0xffffffff, XORout=-1)",
            width=32,
            samples=[b"\x01", b"\x02"],
            must_be=[0xA505DF1B, 0x3C0C8EA1],
            tied=True,
        ),
    )
    add(
        "cracker/crc-cracker-32-text.cfr",
        _crc_cracker_static_model(
            header="Ch13 §13.3 CRC-32 ASCII samples '0','1' (unique poly=0xedb88320)",
            width=32,
            samples=[b"0", b"1"],
            must_be=[0xF4DBDF21, 0x83DCEFB7],
            tied=True,
        ),
    )
    add(
        "cracker/crc-cracker-64-jones.cfr",
        _crc_cracker_static_model(
            header="Ch13 §13.3 CRC-64-Jones (Redis; 2 solutions including 0x95ac9329ac4bc9b5)",
            width=64,
            samples=[b"\x01", b"\x02"],
            must_be=[0x7AD870C830358979, 0xF5B0E190606B12F2],
            tied=True,
        ),
    )
    add(
        "cracker/crc-cracker-64-xz.cfr",
        _crc_cracker_static_model(
            header="Ch13 §13.3 CRC-64-XZ (2 solutions including 0xc96c5795d7870f42, init=-1, XORout=-1)",
            width=64,
            samples=[b"\x01", b"\x02"],
            must_be=[0xAC83EDCD67C06036, 0xEB299724CC279F02],
            tied=True,
        ),
    )
    add(
        "cracker/crc-cracker-64-iso-2sample.cfr",
        _crc_cracker_static_model(
            header="Ch13 §13.3 CRC-64-ISO 2-sample (2 solutions including 0xd800000000000000)",
            width=64,
            samples=[b"\x01", b"\x02"],
            must_be=[0x01B0000000000000, 0x0360000000000000],
            tied=True,
        ),
    )
    add(
        "cracker/crc-cracker-64-iso-1sample.cfr",
        _crc_cracker_static_model(
            header="Ch13 §13.3 CRC-64-ISO 1-sample (all 21 book p. 364 solutions)",
            width=64,
            samples=[b"\x01"],
            must_be=[0x01B0000000000000],
            tied=True,
        ),
    )
    add(
        "cracker/crc-cracker-64-ecma182.cfr",
        _crc_cracker_static_model(
            header="Ch13 §13.3 CRC-64-ECMA-182 (unique poly=0xc96c5795d7870f42, init=0, ReflectIn=False, ReflectOut=False)",
            width=64,
            samples=[b"\x01", b"\x02"],
            must_be=[0x42F0E1EBA9EA3693, 0x85E1C3D753D46D26],
            tied=True,
        ),
    )

    return files


def main() -> None:
    files = build_all()
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f"Generated {len(files)} native bv<N> CRC Clafer models under {ROOT}")


if __name__ == "__main__":
    main()
