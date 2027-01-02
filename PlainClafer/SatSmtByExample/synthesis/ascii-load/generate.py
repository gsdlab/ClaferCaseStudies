"""Generate Clafer models for SSBE 15.2.5 (synth/pgm/load/load_const.py).

Synthesizes sequences of 32-bit {AND, XOR, SUB} instructions with printable ASCII
immediates (0x21..0x7e per byte, or alphanumeric 0-9A-Za-z) that load an arbitrary
32-bit target constant into EAX regardless of its unknown initial value.

Upgrades the book's 30 random test chains (answering p. 433's "Further work: use
ForAll quantifier") via sound 32-bit known-bit abstract interpretation, guaranteeing
universal correctness of any synthesized program across all 2^32 initial EAX values
(note: the SUB transfer rule is sound rather than complete, so UNSAT establishes no
solution in the known-bit abstract domain rather than general impossibility).
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _printable_byte_guard(prefix: str, alphanumeric: bool) -> list[str]:
    if not alphanumeric:
        # 0x21..0x7e: bit 7 is always 0, value >= 33 and <= 126.
        # Express directly in terms of bits b0..b7 so Alloy/Choco-solver/Z3 stay bit-level!
        # val = sum 2^k * bk:
        # b7 = 0; val >= 33 <=> (b6 || (b5 && (b4 || b3 || b2 || b1 || b0)));
        # val <= 126 <=> !(b6 && b5 && b4 && b3 && b2 && b1 && b0).
        return [
            f"  [ no {prefix}7 ]",
            f"  [ {prefix}6 || ({prefix}5 && ({prefix}4 || {prefix}3 || {prefix}2 || {prefix}1 || {prefix}0)) ]",
            f"  [ !({prefix}6 && {prefix}5 && {prefix}4 && {prefix}3 && {prefix}2 && {prefix}1 && {prefix}0) ]",
        ]
    # Alphanumeric: '0'..'9' (48..57), 'A'..'Z' (65..90), 'a'..'z' (97..122)
    val = " + ".join(f"(if {prefix}{k} then {1 << k} else 0)" for k in range(7))
    return [
        f"  [ no {prefix}7 ]",
        f"  bval -> integer = {val}",
        "  [ (bval >= 48 && bval <= 57) || (bval >= 65 && bval <= 90) || (bval >= 97 && bval <= 122) ]",
    ]


def ascii_load_model(
    steps: int,
    target: int,
    *,
    alphanumeric: bool = False,
    fixed_program: list[tuple[str, int]] | None = None,
    comment: str = "",
) -> str:
    maxint = 128 if alphanumeric else 4
    lines = [
        f"//# OPTIONS --minint=0 --maxint={maxint}",
        f"// SSBE 15.2.5 (synth/pgm/load/load_const.py): {comment}",
        f"// Target CONST = 0x{target:08x}, {steps} steps, universal over ALL 2^32 initial EAX values.",
        "// Sound 32-bit known-bit abstract semantics for AND, XOR, SUB:",
        "// - Step 0: every bit is unknown (no k_j).",
        "// - AND imm: bit j with imm_j=0 becomes known-0; imm_j=1 preserves (k_j, v_j).",
        "// - XOR imm: preserves k_j; flips v_j when imm_j=1.",
        "// - SUB imm: sound ripple-borrow subtraction (may lose a known borrow when prev bit/borrow are correlated).",
        "",
        "abstract AsciiByte",
    ]
    for b in range(8):
        lines.append(f"  b{b} ?")
    lines += _printable_byte_guard("b", alphanumeric)
    lines += [
        "",
        "abstract Step",
        "  xor op",
        "    opAnd",
        "    opXor",
        "    opSub",
        "  byte0 : AsciiByte",
        "  byte1 : AsciiByte",
        "  byte2 : AsciiByte",
        "  byte3 : AsciiByte",
    ]
    # State AFTER step s: known_0..31, val_0..31, plus borrow_0..32 for SUB
    for j in range(32):
        lines += [f"  k{j} ?", f"  v{j} ?"]
    for j in range(33):
        lines += [f"  bk{j} ?", f"  brv{j} ?"]
    lines.append("")

    for s in range(steps):
        lines.append(f"s{s} : Step")
        if fixed_program is not None:
            op_name, imm = fixed_program[s]
            op_field = {"AND": "opAnd", "XOR": "opXor", "SUB": "opSub"}[op_name]
            lines.append(f"  [ op.{op_field} ]")
            for byte_idx in range(4):
                bv = (imm >> (8 * byte_idx)) & 0xFF
                bit_terms = [("" if (bv >> bit) & 1 else "no ") + f"byte{byte_idx}.b{bit}" for bit in range(8)]
                lines.append("  [ " + " && ".join(bit_terms) + " ]")
        # Borrow-in at bit 0 for SUB is always known 0
        lines.append("  [ bk0 && no brv0 ]")
        for j in range(32):
            imm_bit = f"byte{j // 8}.b{j % 8}"
            if s == 0:
                # Before s0, every bit is unknown (pk = false, pv unused)
                lines.append(f"  [ op.opAnd => (k{j} <=> !{imm_bit}) && (no v{j}) ]")
                lines.append(f"  [ op.opXor => (no k{j} && no v{j}) ]")
                lines.append(f"  [ op.opSub => (no k{j} && no v{j} && no bk{j+1} && no brv{j+1}) ]")
            else:
                pk = f"s{s-1}.k{j}"
                pv = f"s{s-1}.v{j}"
                lines.append(f"  [ op.opAnd => (k{j} <=> (!{imm_bit} || {pk})) && (v{j} <=> ({imm_bit} && {pv})) ]")
                lines.append(f"  [ op.opXor => (k{j} <=> {pk}) && (v{j} <=> ({pk} && ({pv} <=> !{imm_bit}))) ]")
                # SUB: diff = pv ^ imm ^ bin; bout = (!pv && imm) || (!pv && bin) || (imm && bin)
                # Known iff pk && bk_j; borrow-out known iff (pk && bk_j) OR (pk && !pv && imm) OR ...
                # Conservative-and-complete for known-bits SUB:
                # Since bk_j is true iff all lower bits 0..j-1 were known, if pk && bk_j then both bit j and bout are known!
                # Even sharper (exact single-bit borrow determination):
                #   if pk && !pv && imm => bout is definitely 1 regardless of bin! (wait: if bin=0 -> 0-1-0 borrows; bin=1 -> 0-1-1 borrows!)
                #   if pk && pv && !imm => bout is definitely 0 regardless of bin! (1-0-0=1 no borrow; 1-0-1=0 no borrow!)
                #   otherwise bout is known iff pk && bk_j!
                lines.append(
                    f"  [ op.opSub => (k{j} <=> ({pk} && bk{j})) "
                    f"&& (v{j} <=> ({pk} && bk{j} && (({pv} <=> {imm_bit}) <=> brv{j}))) "
                    f"&& (bk{j+1} <=> (({pk} && bk{j}) || ({pk} && !{pv} && {imm_bit}) || ({pk} && {pv} && !{imm_bit}))) "
                    f"&& (brv{j+1} <=> (({pk} && !{pv} && {imm_bit}) || ({pk} && bk{j} && ((!{pv} && brv{j}) || ({imm_bit} && brv{j}))))) ]"
                )
        lines.append("")

    # Final step must have ALL 32 bits known and equal to target!
    last = f"s{steps - 1}"
    lines.append(f"// Universal target requirement: all 32 bits known and equal to 0x{target:08x}.")
    for j in range(32):
        tbit = (target >> j) & 1
        lines.append(f"[ {last}.k{j} && " + (f"{last}.v{j}" if tbit else f"no {last}.v{j}") + " ]")
    return "\n".join(lines) + "\n"


def generated() -> dict[str, str]:
    return {
        "load-0badf00d-4step.cfr": ascii_load_model(
            4, 0x0BADF00D, comment="Synthesize universal 4-step printable-ASCII loader for 0x0badf00d."
        ),
        "load-12345678-4step.cfr": ascii_load_model(
            4, 0x12345678, comment="Synthesize universal 4-step printable-ASCII loader for 0x12345678."
        ),
        "load-0badf00d-3step-unsat.cfr": ascii_load_model(
            3, 0x0BADF00D, comment="Abstract-domain minimality check: no 3-step printable-ASCII {AND,XOR,SUB} sequence loads 0x0badf00d in the known-bit domain."
        ),
        "load-f3c37766-5step-witness.cfr": ascii_load_model(
            5,
            0xF3C37766,
            fixed_program=[
                ("AND", 0x21283024),
                ("AND", 0x58504050),
                ("SUB", 0x31377B56),
                ("SUB", 0x3F2F3B5E),
                ("XOR", 0x7C5A3E2A),
            ],
            comment="Validate the book's printed 5-step sequence for 0xf3c37766 (p. 432) universally over all 2^32 inputs.",
        ),
        "load-alnum-0-2step.cfr": ascii_load_model(
            2,
            0x00000000,
            alphanumeric=True,
            comment="Synthesize universal 2-step alphanumeric (0-9A-Za-z) sequence clearing EAX to 0x0.",
        ),
        "load-alnum-0-8step-book-unsat.cfr": ascii_load_model(
            8,
            0x00000000,
            alphanumeric=True,
            fixed_program=[
                ("XOR", 0x43685575),
                ("SUB", 0x6C747A6F),
                ("XOR", 0x59525541),
                ("AND", 0x65755454),
                ("XOR", 0x57416643),
                ("AND", 0x76767757),
                ("SUB", 0x556F7547),
                ("AND", 0x42424242),
            ],
            comment="Discrepancy proof: book's p. 432 8-step alphabetic sequence for CONST=0x0 is NOT universal (overfitted to 30 random chains; returns 0x40404040 on EAX=0).",
        ),
    }


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} ASCII constant-load files in {ROOT}")
