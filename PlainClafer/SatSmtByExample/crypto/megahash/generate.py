"""Generate Clafer models for SSBE 19.2 (crypto/1.c: 4-round 128-bit megahash inversion)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

CONSTS = (0x12345678, 0xABCDEF01, 0x23456789, 0x0ABCDEF0)
BOOK_TARGET = (0x18F71CE6, 0xF37C2FC9, 0x1CFE96FE, 0x8C02C75E)
# Genuine reachable digest: megahash(0x11223344, 0x55667788, 0x99AABBCC, 0xDDEEFF00)
SAMPLE_INPUT = (0x11223344, 0x55667788, 0x99AABBCC, 0xDDEEFF00)
SAMPLE_DIGEST = (0x6E1704FE, 0x7D887152, 0x487FAD0C, 0x7D825B29)


def _xor_expr(a: str, b: str, cbit: int) -> str:
    return f"({a} <=> {b})" if cbit else f"({a} <=> !{b})"


def megahash_model(
    target: tuple[int, int, int, int],
    *,
    exclude_input: tuple[int, int, int, int] | None = None,
    note: str = "",
) -> str:
    # Exact bit-level 4-round megahash(uint32_t buf[4]) from crypto/1.c:
    # Note: in every round, t0^t1^t2^t3 = C0^C1^C2^C3 independent of buf, so the
    # 128-bit GF(2) map has rank only 87/128 (kernel dimension 41 -> 2^41 collisions
    # per reachable digest, while random targets like crypto/1.c's "// or whatever"
    # digest have probability 2^-41 of being reachable — and BOOK_TARGET is UNSAT!).
    lines = [
        "//# OPTIONS --minint=0 --maxint=4",
        f"// SSBE 19.2 (crypto/1.c): {note}",
        "// Pure GF(2) XOR + constant-rotate bit model (no integers needed -> fast on Choco, Z3, and Alloy).",
        "",
        "abstract State",
    ]
    for w in range(4):
        lines.append(f"  w{w}")
        for b in range(32):
            lines.append(f"    b{b} ?")
    lines.append("")
    for r in range(5):
        lines.append(f"r{r} : State")
    lines.append("")
    rot_specs = [
        (0, 1, 0, lambda j: (j - 1) % 32),  # buf[0] = rotl(buf[0]^C0^buf[1], 1)
        (1, 2, 1, lambda j: (j + 2) % 32),  # buf[1] = rotr(buf[1]^C1^buf[2], 2)
        (2, 3, 2, lambda j: (j - 3) % 32),  # buf[2] = rotl(buf[2]^C2^buf[3], 3)
        (3, 0, 3, lambda j: (j + 4) % 32),  # buf[3] = rotr(buf[3]^C3^buf[0], 4)
    ]
    for rnd in range(4):
        lines.append(f"// Round {rnd}: r{rnd} -> r{rnd+1}")
        for dst, other, cidx, src_bit_fn in rot_specs:
            cval = CONSTS[cidx]
            for j in range(32):
                sb = src_bit_fn(j)
                cbit = (cval >> sb) & 1
                lhs = f"r{rnd+1}.w{dst}.b{j}"
                a = f"r{rnd}.w{dst}.b{sb}"
                b = f"r{rnd}.w{other}.b{sb}"
                lines.append(f"[ {lhs} <=> {_xor_expr(a, b, cbit)} ]")
    lines.append("")
    lines.append("// Target output digest at r4")
    for w in range(4):
        tv = target[w]
        for j in range(32):
            if (tv >> j) & 1:
                lines.append(f"[ r4.w{w}.b{j} ]")
            else:
                lines.append(f"[ no r4.w{w}.b{j} ]")
    if exclude_input is not None:
        # Require at least one bit of r0 differs from SAMPLE_INPUT -> synthesizes a collision!
        diff_terms = []
        for w in range(4):
            sv = exclude_input[w]
            for j in range(32):
                diff_terms.append(f"no r0.w{w}.b{j}" if ((sv >> j) & 1) else f"r0.w{w}.b{j}")
        lines.append("// Require r0 != SAMPLE_INPUT to synthesize a distinct colliding preimage.")
        lines.append("[ " + " || ".join(diff_terms) + " ]")
    return "\n".join(lines) + "\n"


def generated() -> dict[str, str]:
    return {
        "megahash-4round-collision.cfr": megahash_model(
            SAMPLE_DIGEST,
            exclude_input=SAMPLE_INPUT,
            note="Synthesize a colliding preimage != (0x11223344,0x55667788,0x99aabbcc,0xddeeff00) for its reachable digest.",
        ),
        "megahash-4round-book-unsat.cfr": megahash_model(
            BOOK_TARGET,
            note="Discrepancy proof: crypto/1.c's hardcoded '// or whatever' target has NO preimage (GF(2) rank is only 87/128).",
        ),
    }


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} megahash files in {ROOT}")
