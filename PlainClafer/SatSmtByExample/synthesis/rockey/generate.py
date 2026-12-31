"""Generate Clafer models for SSBE 15.2.2 (synth/pgm/rockey/files/rockey4_algo_search.py).

Models the 4-register (A, B, C, D) 16-bit virtual CPU with 6 operations
(MULT, MINUS, PLUS, XOR, OR, AND), optional 0..63 constants (forbidden on
first and last steps per the Rockey 4 manual), and the exact 5-pair I/O
traces from main.tex (3-step synthesis, 2-step UNSAT minimality, 4-step
synthesis, plus 5-step and 6-step witness validation).
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Exact 5 input/output pairs from upstream synth/pgm/rockey/main.tex
PAIRS_3STEP = [
    ((8803, 59946, 36002, 44743), (8803, 36004, 7857, 24691)),
    ((5814, 55512, 52155, 55813), (5814, 52403, 33817, 4038)),
    ((25206, 2097, 55906, 22705), (25206, 15047, 10849, 43702)),
    ((10044, 14647, 27923, 7325), (10044, 15265, 47177, 20508)),
    ((15267, 2690, 47355, 56073), (15267, 57514, 26193, 53395)),
]

PAIRS_5STEP = [
    ((61876, 28737, 28636, 50362), (32, 46331, 50552, 33912)),
    ((46843, 43355, 39078, 24552), (8, 63155, 47506, 45202)),
    ((22425, 51432, 40836, 14260), (0, 65372, 34598, 34564)),
    ((44214, 45766, 19778, 59924), (2, 22738, 55204, 20608)),
    ((27348, 49060, 31736, 59576), (0, 22300, 11832, 1560)),
]

PAIRS_6STEP = [
    ((4110, 35411, 54308, 47077), (32832, 50644, 36896, 60884)),
    ((12038, 7312, 39626, 47017), (18434, 56386, 2690, 64639)),
    ((48763, 27663, 12485, 20563), (10752, 31233, 8320, 31449)),
    ((33174, 38937, 54005, 38871), (4129, 46705, 4261, 48761)),
    ((46587, 36275, 6090, 63976), (258, 13634, 906, 48966)),
]


def _word16_sum(prefix: str) -> str:
    return " + ".join(f"(if {prefix}{k} then {1 << k} else 0)" for k in range(16))


def rockey_model(
    steps: int,
    pairs: list[tuple[tuple[int, int, int, int], tuple[int, int, int, int]]],
    *,
    fixed_program: list[tuple[int, int, int, bool, int, int]] | None = None,
    comment: str = "",
) -> str:
    # fixed_program entry: (dst 0..3, op 0..5, src1 0..3, use_const, src2 0..3, const_val 0..63)
    # op encoding matches rockey4_algo_search.py: 0=MULT, 1=MINUS, 2=PLUS, 3=XOR, 4=OR, 5=AND
    lines = [
        f"// SSBE 15.2.2 (synth/pgm/rockey): {comment}",
        f"// 4-register 16-bit virtual CPU, {steps} step(s), {len(pairs)} exact I/O pairs from main.tex.",
        "// Operations: 0=MULT, 1=MINUS, 2=PLUS, 3=XOR, 4=OR, 5=AND; Registers: 0=A, 1=B, 2=C, 3=D.",
        "",
        "abstract Instruction",
        "  dst -> integer",
        "    [ this >= 0 && this <= 3 ]",
        "  op -> integer",
        "    [ this >= 0 && this <= 5 ]",
        "  src1 -> integer",
        "    [ this >= 0 && this <= 3 ]",
        "  useConst ?",
        "  src2 -> integer",
        "    [ this >= 0 && this <= 3 ]",
        "  constVal -> integer",
        "    [ this >= 0 && this <= 63 ]",
        "",
        "program",
    ]
    for s in range(steps):
        lines.append(f"  i{s} : Instruction")
        if s == 0 or s == steps - 1:
            lines.append("    [ no useConst ]")
        if fixed_program is not None:
            dst, op, s1, uc, s2, cv = fixed_program[s]
            lines.append(
                f"    [ dst = {dst} && op = {op} && src1 = {s1} && "
                + ("useConst" if uc else "no useConst")
                + f" && src2 = {s2} && constVal = {cv} ]"
            )
    lines += [
        "",
        "abstract EvalStep",
        "  inA -> integer",
        "  inB -> integer",
        "  inC -> integer",
        "  inD -> integer",
        "  arg1 -> integer",
        "    [ this >= 0 && this <= 65535 ]",
        "  arg2 -> integer",
        "    [ this >= 0 && this <= 65535 ]",
        "  res -> integer",
        "    [ this >= 0 && this <= 65535 ]",
        "  outA -> integer",
        "  outB -> integer",
        "  outC -> integer",
        "  outD -> integer",
        "  // Bitwise decomposition for XOR/OR/AND (only constrained when op >= 3)",
    ]
    for k in range(16):
        lines += [f"  a{k} ?", f"  b{k} ?", f"  r{k} ?"]
    lines.append("")

    a_sum = _word16_sum("a")
    b_sum = _word16_sum("b")
    r_sum = _word16_sum("r")

    for p_idx, (inp, outp) in enumerate(pairs):
        lines.append(f"trace{p_idx}")
        for s in range(steps):
            inst = f"program.i{s}"
            lines.append(f"  t{s} : EvalStep")
            if s == 0:
                lines.append(f"    [ inA = {inp[0]} && inB = {inp[1]} && inC = {inp[2]} && inD = {inp[3]} ]")
            else:
                lines.append(
                    f"    [ inA = trace{p_idx}.t{s-1}.outA && inB = trace{p_idx}.t{s-1}.outB "
                    f"&& inC = trace{p_idx}.t{s-1}.outC && inD = trace{p_idx}.t{s-1}.outD ]"
                )
            lines += [
                f"    [ arg1 = (if {inst}.src1 = 0 then inA else (if {inst}.src1 = 1 then inB else (if {inst}.src1 = 2 then inC else inD))) ]",
                f"    [ arg2 = (if {inst}.useConst then {inst}.constVal else (if {inst}.src2 = 0 then inA else (if {inst}.src2 = 1 then inB else (if {inst}.src2 = 2 then inC else inD)))) ]",
                f"    [ {inst}.op = 0 => res = (arg1 * arg2) % 65536 ]",
                f"    [ {inst}.op = 1 => res = (arg1 - arg2 + 65536) % 65536 ]",
                f"    [ {inst}.op = 2 => res = (arg1 + arg2) % 65536 ]",
                f"    [ {inst}.op >= 3 => (arg1 = {a_sum} && arg2 = {b_sum} && res = {r_sum}) ]",
            ]
            # Bitwise rules when op is 3=XOR, 4=OR, 5=AND; clear unused bit vars when op < 3
            clear_bits = " && ".join(f"no a{k} && no b{k} && no r{k}" for k in range(16))
            xor_terms = " && ".join(f"(r{k} <=> (a{k} <=> !b{k}))" for k in range(16))
            or_terms = " && ".join(f"(r{k} <=> (a{k} || b{k}))" for k in range(16))
            and_terms = " && ".join(f"(r{k} <=> (a{k} && b{k}))" for k in range(16))
            lines += [
                f"    [ {inst}.op < 3 => ({clear_bits}) ]",
                f"    [ {inst}.op = 3 => ({xor_terms}) ]",
                f"    [ {inst}.op = 4 => ({or_terms}) ]",
                f"    [ {inst}.op = 5 => ({and_terms}) ]",
                f"    [ outA = (if {inst}.dst = 0 then res else inA) ]",
                f"    [ outB = (if {inst}.dst = 1 then res else inB) ]",
                f"    [ outC = (if {inst}.dst = 2 then res else inC) ]",
                f"    [ outD = (if {inst}.dst = 3 then res else inD) ]",
            ]
        last = f"t{steps - 1}"
        lines.append(
            f"  [ {last}.outA = {outp[0]} && {last}.outB = {outp[1]} "
            f"&& {last}.outC = {outp[2]} && {last}.outD = {outp[3]} ]"
        )
        lines.append("")
    return "\n".join(lines) + "\n"


def generated() -> dict[str, str]:
    # 5-step printed program: B=D^B, C=A*22, A=B*19, A=A&42, D=C&B
    prog5 = [
        (1, 3, 3, False, 1, 0),
        (2, 0, 0, True, 0, 22),
        (0, 0, 1, True, 0, 19),
        (0, 5, 0, True, 0, 42),
        (3, 5, 2, False, 1, 0),
    ]
    # 6-step printed program: A=A+B, B=C*13, D=D^A, D=B|D, C=C&A, A=B&A
    prog6 = [
        (0, 2, 0, False, 1, 0),
        (1, 0, 2, True, 0, 13),
        (3, 3, 3, False, 0, 0),
        (3, 4, 1, False, 3, 0),
        (2, 5, 2, False, 0, 0),
        (0, 5, 1, False, 0, 0),
    ]
    # 4-step printed NOP program from main.tex lines 303-306: B=A^D, C=D*D, D=A*C, A=A|A
    prog4 = [
        (1, 3, 0, False, 3, 0),
        (2, 0, 3, False, 3, 0),
        (3, 0, 0, False, 2, 0),
        (0, 4, 0, False, 0, 0),
    ]
    return {
        "rockey-3step.cfr": rockey_model(3, PAIRS_3STEP, comment="Synthesize 3-step program from all 5 exact I/O pairs."),
        "rockey-2step-unsat.cfr": rockey_model(2, PAIRS_3STEP, comment="Minimality proof: no 2-step program matches the 5 I/O pairs."),
        "rockey-4step-nop-witness.cfr": rockey_model(
            4, PAIRS_3STEP, fixed_program=prog4, comment="Validate book's 4-step program with trailing NOP (A=A|A)."
        ),
        "rockey-5step-witness.cfr": rockey_model(
            5, PAIRS_5STEP, fixed_program=prog5, comment="Validate book's 5-step program (B=D^B, C=A*22, A=B*19, A=A&42, D=C&B)."
        ),
        "rockey-6step-witness.cfr": rockey_model(
            6, PAIRS_6STEP, fixed_program=prog6, comment="Validate book's 6-step program (A=A+B, B=C*13, D=D^A, D=B|D, C=C&A, A=B&A)."
        ),
    }


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} Rockey synthesis files in {ROOT}")
