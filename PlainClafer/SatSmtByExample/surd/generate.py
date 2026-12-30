"""Generate Clafer models for SSBE 3.17 (equations/surd/surd.smt: x^y = 19487171)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def surd_model(target: int, name_note: str) -> str:
    # Faithfully mirrors equations/surd/surd.smt:
    # y in 2..7, x >= 0, no 32-bit unsigned overflow (out = x^y < 2^32).
    # Exact upper bounds on x per y so every intermediate product stays < 2^32:
    # y=2: x<=65535, y=3: x<=1625, y=4: x<=255, y=5: x<=84, y=6: x<=40, y=7: x<=23.
    return f"""// SSBE 3.17 (equations/surd/surd.smt): {name_note}
// Models bvmul_no_overflow(x, ..., x) for y in 2..7 without 32-bit wraparound.
surd
  x -> integer
    [ this >= 0 && this <= 65535 ]
  y -> integer
    [ this >= 2 && this <= 7 ]
  [ y = 3 => x <= 1625 ]
  [ y = 4 => x <= 255 ]
  [ y = 5 => x <= 84 ]
  [ y = 6 => x <= 40 ]
  [ y = 7 => x <= 23 ]
  p2 -> integer = x * x
  p3 -> integer = (if y >= 3 then p2 * x else 0)
  p4 -> integer = (if y >= 4 then p3 * x else 0)
  p5 -> integer = (if y >= 5 then p4 * x else 0)
  p6 -> integer = (if y >= 6 then p5 * x else 0)
  p7 -> integer = (if y = 7 then p6 * x else 0)
  out -> integer = (if y = 2 then p2 else (if y = 3 then p3 else (if y = 4 then p4 else (if y = 5 then p5 else (if y = 6 then p6 else p7)))))
  [ out = {target} ]
"""


def surd_mod32_wrap_model() -> str:
    # Demonstrates WHY surd.smt requires bvmul_no_overflow:
    # Under standard 32-bit modular multiplication (mod 2^32), x^3 == 19487171 (mod 2^32)
    # has a spurious modular cube root (x = 19487171^(3^-1 mod 2^31) mod 2^32 = 3428799011? Computed below),
    # even though 19487171 = 11^7 is NOT a perfect cube in Z!
    root3 = pow(19487171, pow(3, -1, 1 << 31), 1 << 32)
    assert pow(root3, 3, 1 << 32) == 19487171
    w0, w1 = root3 & 0xFFFF, root3 >> 16
    return f"""// SSBE 3.17 contrast: 32-bit modular bvmul (without bvmul_no_overflow)
// admits a spurious cube root x^3 == 19487171 (mod 2^32) at x = {root3} (0x{root3:08x}),
// even though 19487171 = 11^7 has no integer cube root.
modCube
  two32 -> integer = 65536 * 65536
  x -> integer = {w1} * 65536 + {w0}
  q1 -> integer
    [ this >= 0 ]
  p2 -> integer
    [ this >= 0 && this < two32 ]
  [ x * x = q1 * two32 + p2 ]
  q2 -> integer
    [ this >= 0 ]
  [ p2 * x = q2 * two32 + 19487171 ]
"""


def generated() -> dict[str, str]:
    return {
        "surd-19487171.cfr": surd_model(19487171, "Find x >= 0, y in 2..7 with x^y = 19487171 (unique: x=11, y=7)."),
        "surd-no-root-unsat.cfr": surd_model(19487172, "Negative check: 19487172 has no integer root x^y for y in 2..7."),
        "surd-mod32-wrap.cfr": surd_mod32_wrap_model(),
    }


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} surd files in {ROOT}")
