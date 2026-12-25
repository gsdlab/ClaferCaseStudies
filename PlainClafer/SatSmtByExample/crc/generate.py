"""Generate Clafer models for Chapter 13 (Cyclic Redundancy Check)."""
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
    """Emit literal step-by-step bit-shift CRC-64-ECMA Clafer model.

    Polarity tracking folds constant bits and pure negations without adding
    dummy negation clafers, while preserving every symbolic XOR step of the
    book's crc64() loop verbatim.
    """
    decls: list[str] = []
    cons: list[str] = []
    sym_start = len(fixed_prefix)
    sym_end = length - len(fixed_suffix)
    fix_map = fix_bytes or {}

    for pos in range(sym_start, sym_end):
        if mode == "lower":
            for b in range(5):
                decls.append(f"    c{pos}_{b} ?")
            b0, b1, b2, b3, b4 = [f"c{pos}_{b}" for b in range(5)]
            # ASCII 'a'..'z' = 0x61..0x7A => b7=0, b6=1, b5=1, 1 <= b4..b0 <= 26
            cons.append(f"    [ {b4} || {b3} || {b2} || {b1} || {b0} ]")
            cons.append(f"    [ !({b4} && {b3} && ({b2} || ({b1} && {b0}))) ]")
        elif mode == "hex":
            # ASCII '0'..'9' (0x30..0x39) or 'a'..'f' (0x61..0x66):
            # b7=0, b5=1, b4=!b6; if !b6 then lo4<=9 else 1<=lo4<=6
            for b in (0, 1, 2, 3, 6):
                decls.append(f"    c{pos}_{b} ?")
            b0, b1, b2, b3, b6 = [f"c{pos}_{b}" for b in (0, 1, 2, 3, 6)]
            cons.append(f"    [ !{b6} => !({b3} && ({b2} || {b1})) ]")
            cons.append(
                f"    [ {b6} => (!{b3} && ({b2} || {b1} || {b0}) && !({b2} && {b1} && {b0})) ]"
            )
        elif mode == "any":
            for b in range(8):
                decls.append(f"    c{pos}_{b} ?")
        else:
            raise ValueError(f"Unknown CRC64 mode: {mode}")

        if pos in fix_map:
            bv = fix_map[pos]
            bits_to_fix = (
                range(5)
                if mode == "lower"
                else (0, 1, 2, 3, 6)
                if mode == "hex"
                else range(8)
            )
            for b in bits_to_fix:
                cons.append(f"    [ c{pos}_{b} ]" if ((bv >> b) & 1) else f"    [ !c{pos}_{b} ]")

    # Initial CRC state: crc = ~0 = 0xFFFFFFFFFFFFFFFF
    # Each bit is (clafer_name_or_None, invert_bool)
    state: list[tuple[str | None, bool]] = [(None, True)] * 64

    def emit_xor(
        a: tuple[str | None, bool], b: tuple[str | None, bool], name: str
    ) -> tuple[str | None, bool]:
        va, ia = a
        vb, ib = b
        if va is None:
            return (vb, ib ^ ia)
        if vb is None:
            return (va, ia ^ ib)
        if va == vb:
            return (None, ia ^ ib)
        decls.append(f"    {name} ?")
        cons.append(f"    [ {name} <=> ({va} <=> !{vb}) ]")
        return (name, ia ^ ib)

    for pos in range(length):
        if pos < sym_start:
            byte = fixed_prefix[pos]
            in_bits: list[tuple[str | None, bool]] = [
                (None, bool((byte >> k) & 1)) for k in range(8)
            ]
        elif pos >= sym_end:
            byte = fixed_suffix[pos - sym_end]
            in_bits = [(None, bool((byte >> k) & 1)) for k in range(8)]
        else:
            if mode == "lower":
                in_bits = [(f"c{pos}_{k}", False) for k in range(5)] + [
                    (None, True),
                    (None, True),
                    (None, False),
                ]
            elif mode == "hex":
                in_bits = [(f"c{pos}_{k}", False) for k in range(4)] + [
                    (f"c{pos}_6", True),
                    (None, True),
                    (f"c{pos}_6", False),
                    (None, False),
                ]
            else:
                in_bits = [(f"c{pos}_{k}", False) for k in range(8)]

        for k in range(8):
            state[k] = emit_xor(state[k], in_bits[k], f"x{pos}_{k}")

        for r in range(8):
            lsb = state[0]
            nxt: list[tuple[str | None, bool]] = [(None, False)] * 64
            for k in range(64):
                shifted = state[k + 1] if k < 63 else (None, False)
                if (POLY64_ECMA >> k) & 1:
                    nxt[k] = emit_xor(shifted, lsb, f"s{pos}_{r}_{k}")
                else:
                    nxt[k] = shifted
            state = nxt

    # Final output is ~state
    for k in range(64):
        vs, inv = state[k]
        inv = not inv
        if self_ref_offset is not None:
            tbit = f"c{self_ref_offset + k // 8}_{k % 8}"
            if vs is None:
                cons.append(f"    [ {tbit} ]" if inv else f"    [ !{tbit} ]")
            else:
                cons.append(
                    f"    [ {vs} <=> !{tbit} ]" if inv else f"    [ {vs} <=> {tbit} ]"
                )
        else:
            assert target is not None
            want = bool((target >> k) & 1)
            if vs is None:
                if inv != want:
                    cons.append("    [ 1 = 0 ]")
            else:
                cons.append(f"    [ {vs} ]" if (want ^ inv) else f"    [ !{vs} ]")

    return f"// {header}\nProblem\n" + "\n".join(decls + cons) + "\n"


def _crc_cracker_static_model(
    *,
    header: str,
    width: int,
    samples: list[bytes],
    must_be: list[int],
    tied: bool = True,
) -> str:
    """Emit static Clafer CRC parameter cracker for CRC_cracker.py (§13.3).

    When tied=True, initOnes, xorOut, and reflectOut are shared across all samples.
    When tied=False, each sample independently chooses initOnes_s, xorOut_s,
    and reflectOut_s, reproducing CRC_cracker.py lines 123 and 136-140 verbatim.
    """
    decls: list[str] = []
    cons: list[str] = []
    for k in range(width):
        decls.append(f"    p{k} ?")
    decls.append("    reflectIn ?")

    if tied:
        decls.append("    initOnes ?")
        decls.append("    xorOut ?")
        decls.append("    reflectOut ?")
    else:
        for si in range(len(samples)):
            decls.append(f"    initOnes{si} ?")
            decls.append(f"    xorOut{si} ?")
            decls.append(f"    reflectOut{si} ?")

    def lit(v: str, neg: bool) -> str:
        return f"!{v}" if neg else v

    for si, (sample, target) in enumerate(zip(samples, must_be)):
        init_var = "initOnes" if tied else f"initOnes{si}"
        xor_var = "xorOut" if tied else f"xorOut{si}"
        ref_var = "reflectOut" if tied else f"reflectOut{si}"

        # Each bit is represented as a Clafer Boolean expression string
        state: list[str] = [init_var] * width
        for bi, byte in enumerate(sample):
            rev_b = bitrev(8, byte)
            # XOR low 8 bits with (reflectIn ? byte : rev_b)
            for k in range(8):
                b_ri = bool((byte >> k) & 1)
                b_no = bool((rev_b >> k) & 1)
                nm = f"x{si}_{bi}_{k}"
                decls.append(f"    {nm} ?")
                cur = state[k]
                if b_ri == b_no:
                    expr = f"!{cur}" if b_ri else cur
                elif b_ri and not b_no:
                    expr = f"({cur} <=> !reflectIn)"
                else:
                    expr = f"({cur} <=> reflectIn)"
                cons.append(f"    [ {nm} <=> {expr} ]")
                state[k] = nm

            # 8 LFSR shift-and-conditional-XOR steps
            for r in range(8):
                lsb = state[0]
                nxt: list[str] = []
                for k in range(width):
                    nm = f"s{si}_{bi}_{r}_{k}"
                    decls.append(f"    {nm} ?")
                    if k < width - 1:
                        shifted = state[k + 1]
                        cons.append(
                            f"    [ {nm} <=> ({shifted} <=> !({lsb} && p{k})) ]"
                        )
                    else:
                        cons.append(f"    [ {nm} <=> ({lsb} && p{k}) ]")
                    nxt.append(nm)
                state = nxt

        # Final output constraint matching must_be[si] under (reflectOut, xorOut)
        rev_target = bitrev(width, target)
        for k in range(width):
            v_rr = bool((target >> k) & 1)       # reflectOut=True, xorOut=False
            v_nr = bool((rev_target >> k) & 1)   # reflectOut=False, xorOut=False
            if v_rr == v_nr:
                expr = lit(xor_var, v_rr)
            elif v_rr and not v_nr:
                expr = f"({ref_var} <=> !{xor_var})"
            else:
                expr = f"({ref_var} <=> {xor_var})"
            cons.append(f"    [ {state[k]} <=> {expr} ]")

    return f"// {header}\nProblem\n" + "\n".join(decls + cons) + "\n"


def _crc_cracker_16_temporal_model(
    *,
    header: str,
    samples: list[int],
    must_be: list[int],
) -> str:
    """Emit temporal LFSR CRC-16 parameter cracker (--tl 9, ticks t0..t8).

    Note: S0 and S1 declare separate b0..b15 children rather than inheriting from a
    shared `abstract final Crc16Lane`: sharing b0..b15 under an abstract parent gives
    each bit scope 2 across both lanes, triggering >60s atom-symmetry timeouts on
    Z3 and Alloy uniqueness proofs (profiled in FINDINGS.md).
    """
    lines = [
        f"// {header}",
        "final Poly",
    ]
    for k in range(16):
        lines.append(f"    final p{k} ?")
    lines += [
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
    ]
    for si, (byte, target) in enumerate(zip(samples, must_be)):
        rev_b = bitrev(8, byte)
        rev_t = bitrev(16, target)
        lines.append(f"final S{si}")
        for k in range(16):
            lines.append(f"    b{k} ?")
        for k in range(16):
            b_ri = bool((byte >> k) & 1)
            b_no = bool((rev_b >> k) & 1)
            if b_ri == b_no:
                expr = "!initOnes" if b_ri else "initOnes"
            elif b_ri and not b_no:
                expr = "(initOnes <=> !reflectIn)"
            else:
                expr = "(initOnes <=> reflectIn)"
            lines.append(f"    [ tick.t0 => (b{k} <=> {expr}) ]")
        for k in range(16):
            if k < 15:
                lines.append(
                    f"    [ !tick.t8 => ((X b{k}) <=> (b{k+1} <=> !(b0 && Poly.p{k}))) ]"
                )
            else:
                lines.append("    [ !tick.t8 => ((X b15) <=> (b0 && Poly.p15)) ]")
        for k in range(16):
            v_rr = bool((target >> k) & 1)
            v_nr = bool((rev_t >> k) & 1)
            if v_rr == v_nr:
                expr = "!xorOut" if v_rr else "xorOut"
            elif v_rr and not v_nr:
                expr = "(reflectOut <=> !xorOut)"
            else:
                expr = "(reflectOut <=> xorOut)"
            lines.append(f"    [ tick.t8 => (b{k} <=> {expr}) ]")
            lines.append(f"    [ tick.t8 => ((X b{k}) <=> b{k}) ]")
    return "\n".join(lines) + "\n"


def build_all() -> dict[Path, str]:
    files: dict[Path, str] = {}

    def add(rel: str, text: str) -> None:
        files[ROOT / rel] = text

    # ------------------------------------------------------------------
    # §13.1.1 Buffer alteration case #1 (klee_CRC64.c)
    # ------------------------------------------------------------------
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

    # ------------------------------------------------------------------
    # §13.1.2 Buffer alteration case #2 (klee_CRC64_v2.c, self-fixed-point)
    # ------------------------------------------------------------------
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

    # ------------------------------------------------------------------
    # §13.1.3 & §13.2 Recovering 'undisciplined' from CRC64 == 0x811265a32d6ac13a
    # ------------------------------------------------------------------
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

    # ------------------------------------------------------------------
    # §13.1.4 & §13.2 Finding 14-lowercase string with CRC64 == 0
    # ------------------------------------------------------------------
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

    # ------------------------------------------------------------------
    # §13.2 CBMC_crc64_find_3.c (16 hex chars -> CRC64 == 0)
    # ------------------------------------------------------------------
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

    # ------------------------------------------------------------------
    # §13.3 CRC_cracker.py parameter recovery
    # ------------------------------------------------------------------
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
    print(f"Generated {len(files)} CRC Clafer models under {ROOT}")


if __name__ == "__main__":
    main()
