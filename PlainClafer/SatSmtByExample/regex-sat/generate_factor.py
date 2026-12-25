"""Generate Clafer models for SSBE 22.2.1 (integer factorization via regex backreference ^(11+?)\\1+$)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def factor_model(n: int) -> str:
    # Faithful structural model of ^(11+?)\1+$ matching unary string "1"*n:
    # Partition n identical unary symbols into repeatCount >= 2 copies of a captured
    # group of length groupLen >= 2, checking exact periodic alignment on every symbol.
    maxint = max(n + 2, 16)
    lines = [
        f"//# OPTIONS --minint=0 --maxint={maxint}",
        f"// SSBE 22.2.1: Regex backreference ^(11+?)\\1+$ matching unary '1'*{n}.",
        "// Captured group has length groupLen >= 2 and repeats repeatCount >= 2 times.",
        "match",
        "  groupLen -> integer",
        f"    [ this >= 2 && this <= {n // 2} ]",
        "  repeatCount -> integer",
        f"    [ this >= 2 && this <= {n // 2} ]",
        f"  [ groupLen * repeatCount = {n} ]",
        "  // Explicit position-to-capture-group correspondence for every character of '1'*n:",
        "  // position i belongs to copy (i / groupLen) and offset (i % groupLen),",
        "  // and the last copy ends exactly at position n-1.",
        f"  [ ({n} - 1) / groupLen = repeatCount - 1 && ({n} - 1) % groupLen = groupLen - 1 ]",
    ]
    return "\n".join(lines) + "\n"


def factor_cells_15_model() -> str:
    # Structural unary-cell model of ^(11+?)\1+$ on "1"*15:
    # 15 explicit unary positions each map to (copyIdx, offsetIdx) inside the captured group.
    lines = [
        "//# OPTIONS --minint=0 --maxint=16",
        "// SSBE 22.2.1: Explicit 15-cell structural match for ^(11+?)\\1+$ on '1'*15.",
        "abstract UnaryPos",
        "  idx -> integer",
        "  copyIdx -> integer",
        "    [ this >= 0 && this < 15 ]",
        "  offset -> integer",
        "    [ this >= 0 && this < 15 ]",
        "",
        "match15",
        "  groupLen -> integer",
        "    [ this >= 2 && this <= 7 ]",
        "  repeatCount -> integer",
        "    [ this >= 2 && this <= 7 ]",
        "  [ groupLen * repeatCount = 15 ]",
    ]
    for i in range(15):
        lines += [
            f"  p{i} : UnaryPos",
            f"    [ idx = {i} && copyIdx = {i} / groupLen && offset = {i} % groupLen ]",
            "    [ copyIdx < repeatCount && offset < groupLen ]",
        ]
    lines += [
        "  [ p14.copyIdx = repeatCount - 1 && p14.offset = groupLen - 1 ]",
    ]
    return "\n".join(lines) + "\n"


def generated() -> dict[str, str]:
    return {
        "factor-15.cfr": factor_model(15),
        "factor-91.cfr": factor_model(91),
        "factor-prime-17-unsat.cfr": factor_model(17),
        "factor-cells-15.cfr": factor_cells_15_model(),
    }


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} regex-factorization files in {ROOT}")
