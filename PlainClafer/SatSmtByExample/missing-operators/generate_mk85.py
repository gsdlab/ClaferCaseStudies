"""Generate Missing Operators 7-leaf MK85 8-bit arithmetic models (SSBE 8.18.mk85)."""
from __future__ import annotations

from pathlib import Path


def _render_exact_z(target: int, comment: str) -> str:
    # Tree #1 emitted by missing_MK85.py (before its `global n` bug overflows OPS=6 on tree #2):
    # (1 op5 (2 op4 (3 op3 (4 op2 (5 op1 (6 op0 7))))))
    # Max intermediate magnitude over {+,-,*} on 1..7 is 7! = 5040.
    lines = [
        "//# OPTIONS --minint=-5040 --maxint=5040",
        f"// {comment}",
        "Expr7Z",
    ]
    for i in range(6):
        lines.append(f"    xor op{i}")
        lines.append("        add")
        lines.append("        sub")
        lines.append("        mul")
    for i in range(6):
        lines.append(f"    v{i} -> integer")
    lhs_vals = [6, 5, 4, 3, 2, 1]
    for i, lhs in enumerate(lhs_vals):
        rhs = "7" if i == 0 else f"v{i-1}"
        lines.append(f"    [ op{i}.add => (v{i} = {lhs} + {rhs}) ]")
        lines.append(f"    [ op{i}.sub => (v{i} = {lhs} - {rhs}) ]")
        lines.append(f"    [ op{i}.mul => (v{i} = {lhs} * {rhs}) ]")
    lines.append(f"    [ v5 = {target} ]")
    return "\n".join(lines) + "\n"


def _render_mod256(target: int, comment: str) -> str:
    # Exact 8-bit unsigned modular arithmetic (mod 256) matching missing_MK85.py BIT_WIDTH=8.
    # For each node i: lhs in {6,5,4,3,2,1}, rhs in 0..255;
    #   add: v = lhs + rhs - 256*q (q in 0..1)
    #   sub: v = lhs - rhs + 256*q (q in 0..1)
    #   mul: v = lhs * rhs - 256*q (q in 0..lhs-1)
    # All intermediates stay within [-255, 6*255=1530].
    lines = [
        "//# OPTIONS --minint=-256 --maxint=1600",
        f"// {comment}",
        "Expr7Mod256",
    ]
    for i in range(6):
        lines.append(f"    xor op{i}")
        lines.append("        add")
        lines.append("        sub")
        lines.append("        mul")
    lhs_vals = [6, 5, 4, 3, 2, 1]
    for i, lhs in enumerate(lhs_vals):
        lines.append(f"    v{i} -> integer")
        lines.append("        [ this >= 0 && this <= 255 ]")
        lines.append(f"    q{i} -> integer")
        lines.append(f"        [ this >= 0 && this <= {max(1, lhs - 1)} ]")
    for i, lhs in enumerate(lhs_vals):
        rhs = "7" if i == 0 else f"v{i-1}"
        lines.append(f"    [ op{i}.add => (v{i} + 256 * q{i} = {lhs} + {rhs} && q{i} <= 1) ]")
        lines.append(f"    [ op{i}.sub => (v{i} - 256 * q{i} = {lhs} - {rhs} && q{i} <= 1) ]")
        lines.append(f"    [ op{i}.mul => (v{i} + 256 * q{i} = {lhs} * {rhs}) ]")
    lines.append(f"    [ v5 = {target} ]")
    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "mk85-7leaf-z.cfr": _render_exact_z(
            13,
            "SSBE 8.18.mk85 (missing_MK85.py tree #1, exact integer arithmetic, target 13 -> 4 solutions).",
        ),
        "mk85-7leaf-mod256.cfr": _render_mod256(
            13,
            "SSBE 8.18.mk85 (missing_MK85.py tree #1, exact 8-bit mod 256 arithmetic, target 13 -> 4 solutions).",
        ),
        "mk85-wrap-z.cfr": _render_exact_z(
            52,
            "SSBE 8.18.mk85 wraparound contrast: target 52 is UNSAT over exact integers on tree #1.",
        ),
        "mk85-wrap-mod256.cfr": _render_mod256(
            52,
            "SSBE 8.18.mk85 wraparound contrast: target 52 has 2 mod-256 solutions (both -204 in Z).",
        ),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
