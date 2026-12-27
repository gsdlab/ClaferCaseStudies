"""Generate native bv32 + indexed-sequence Clafer models for SSBE 19.2 (crypto/1.c: 4-round megahash)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

CONSTS = (0x12345678, 0xABCDEF01, 0x23456789, 0x0ABCDEF0)
BOOK_TARGET = (0x18F71CE6, 0xF37C2FC9, 0x1CFE96FE, 0x8C02C75E)
SAMPLE_INPUT = (0x11223344, 0x55667788, 0x99AABBCC, 0xDDEEFF00)
SAMPLE_DIGEST = (0x6E1704FE, 0x7D887152, 0x487FAD0C, 0x7D825B29)


def megahash_model(
    target: tuple[int, int, int, int],
    *,
    exclude_input: tuple[int, int, int, int] | None = None,
    note: str = "",
) -> str:
    lines = [
        f"// SSBE 19.2 (crypto/1.c): {note}",
        "// Native bv32 + compile-time indexed sequences & static for loop.",
        "",
        "abstract State",
        "  w[4] -> bv32",
        "",
        "r[5] : State",
        "for rnd in 0..3",
        f"  [ r[rnd + 1].w[0] = rotl((r[rnd].w[0] ^ 0x{CONSTS[0]:08X}) ^ r[rnd].w[1], 1) ]",
        f"  [ r[rnd + 1].w[1] = rotr((r[rnd].w[1] ^ 0x{CONSTS[1]:08X}) ^ r[rnd].w[2], 2) ]",
        f"  [ r[rnd + 1].w[2] = rotl((r[rnd].w[2] ^ 0x{CONSTS[2]:08X}) ^ r[rnd].w[3], 3) ]",
        f"  [ r[rnd + 1].w[3] = rotr((r[rnd].w[3] ^ 0x{CONSTS[3]:08X}) ^ r[rnd].w[0], 4) ]",
        "",
        f"[ r[4].w[0] = 0x{target[0]:08X} && r[4].w[1] = 0x{target[1]:08X} && r[4].w[2] = 0x{target[2]:08X} && r[4].w[3] = 0x{target[3]:08X} ]",
    ]
    if exclude_input is not None:
        lines.append(
            f"[ r[0].w[0] != 0x{exclude_input[0]:08X} || r[0].w[1] != 0x{exclude_input[1]:08X}"
            f" || r[0].w[2] != 0x{exclude_input[2]:08X} || r[0].w[3] != 0x{exclude_input[3]:08X} ]"
        )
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
    print(f"Generated {len(generated())} native bv32 megahash files in {ROOT}")
