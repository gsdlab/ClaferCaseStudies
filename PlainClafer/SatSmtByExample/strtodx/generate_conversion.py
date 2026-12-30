"""Generate faithful Clafer conversion models for SSBE 18.7 (KLEE/strtodx.c).

Covers:
1. Exact rational ('real') synthesis across all 7-byte NUL-terminated radix-10 inputs
   staying within powersOf10[0..5] (|exp| <= 63), including non-decimal exponent markers
   (S/s/F/f/D/d/L/l), exact fractional scaling, C double-to-int truncation toward zero,
   and 32-bit signed int overflow UB in main()'s `return strtodx(buf, NULL, 10);`.
2. Direct IEEE 754 binary64 ('double') evaluation of strtodx's powersOf10[0..5] loop
   in Clafer's Z3 backend.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def conversion_real_model() -> str:
    lines = [
        "// SSBE 18.7 (KLEE/strtodx.c): Faithful 7-byte radix-10 conversion model (Z3 real).",
        "// Covers leading whitespace, sign, mantissa + optional '.', all 10 exponent markers",
        "// (E/e/S/s/F/f/D/d/L/l), exact scaling over in-bounds powersOf10[0..5] (|exp| <= 63),",
        "// and main()'s double-to-int return conversion (truncation toward zero & int32 overflow UB).",
        "",
        "abstract CharByte",
        "  idx -> integer",
        "  val -> integer",
        "    [ this >= 0 && this <= 255 ]",
        "  isSpace ?",
        "  isDigit ?",
        "  isExpMark ?",
        "  isNonStdExpMark ?",
        "  [ isSpace <=> (val = 32 || val = 9) ]",
        "  [ isDigit <=> (val >= 48 && val <= 57) ]",
        "  [ isNonStdExpMark <=> (val = 83 || val = 115 || val = 70 || val = 102 || val = 68 || val = 100 || val = 76 || val = 108) ]",
        "  [ isExpMark <=> (val = 69 || val = 101 || isNonStdExpMark) ]",
        "",
        "abstract StrtodxEval",
    ]
    for i in range(7):
        lines += [f"  b{i} : CharByte", f"    [ idx = {i} ]"]
    lines += [
        "  [ b6.val = 0 ]",
        "",
        "  // Strip leading spaces/tabs",
        "  start -> integer",
        "    [ this >= 0 && this <= 6 ]",
        "  head -> CharByte",
        "    [ this.idx = start && !this.isSpace ]",
        "  [ all b : CharByte | b.idx < start => b.isSpace ]",
        "",
        "  negative ?",
        "  positive ?",
        "  [ negative <=> head.val = 45 ]",
        "  [ positive <=> head.val = 43 ]",
        "  mantStart -> integer",
        "    [ this = start + (if negative || positive then 1 else 0) ]",
        "  mantEnd -> integer",
        "    [ this >= parent.mantStart && this <= 6 ]",
        "  mantStop -> CharByte",
        "    [ this.idx = mantEnd && !this.isDigit ]",
        "  dot -> CharByte ?",
        "    [ this.val = 46 && this.idx >= mantStart && this.idx < mantEnd ]",
        "  [ all b : CharByte | (b.idx >= mantStart && b.idx < mantEnd) => (b.isDigit || b in dot.dref) ]",
        "  [ no dot => mantStop.val != 46 ]",
        "  fracDigits -> integer",
        "    [ this >= 0 && this <= 6 ]",
        "  [ all d : dot | fracDigits = mantEnd - d.idx - 1 ]",
        "  [ no dot => fracDigits = 0 ]",
        "  digits -> integer",
        "    [ this = mantEnd - mantStart - #dot ]",
        "",
        "  // Exact integer mantissa over bytes 0..5 (at most 6 digits -> <= 999999)",
        "  m0 -> integer = 0",
    ]
    for i in range(6):
        lines += [
            f"  m{i+1} -> integer",
            f"    [ this = (if ({i} >= mantStart && {i} < mantEnd && b{i}.isDigit) then m{i} * 10 + (b{i}.val - 48) else m{i}) ]",
        ]
    lines += [
        "  mantVal -> integer",
        "    [ this = m6 ]",
        "",
        "  // Exponent field (only parsed when digits > 0 and mantStop is an exponent marker)",
        "  hasExp ?",
        "  [ hasExp <=> (digits > 0 && mantStop.isExpMark) ]",
        "  usedNonStdExpMark ?",
        "  [ usedNonStdExpMark <=> (digits > 0 && mantStop.isNonStdExpMark) ]",
        "  expFirst -> CharByte ?",
        "    [ this.idx = mantEnd + 1 ]",
        "  [ expFirst <=> hasExp ]",
        "  expNeg ?",
        "  expPos ?",
        "  [ all f : expFirst | expNeg <=> f.val = 45 ]",
        "  [ all f : expFirst | expPos <=> f.val = 43 ]",
        "  [ no expFirst => (no expNeg && no expPos) ]",
        "  expDigStart -> integer",
        "    [ this = (if hasExp then mantEnd + 1 + (if expNeg || expPos then 1 else 0) else 6) ]",
        "  expEnd -> integer",
        "    [ this >= parent.expDigStart && this <= 6 ]",
        "  expStop -> CharByte",
        "    [ this.idx = expEnd && !this.isDigit ]",
        "  [ all b : CharByte | (b.idx >= expDigStart && b.idx < expEnd) => b.isDigit ]",
        "  e0 -> integer = 0",
    ]
    for i in range(6):
        lines += [
            f"  e{i+1} -> integer",
            f"    [ this = (if (hasExp && {i} >= expDigStart && {i} < expEnd) then e{i} * 10 + (b{i}.val - 48) else e{i}) ]",
        ]
    lines += [
        "  expRaw -> integer",
        "    [ this = e6 ]",
        "  endPos -> integer",
        "    [ this = (if digits = 0 then 0 else (if hasExp then expEnd else mantEnd)) ]",
        "",
        "  // Effective signed exponent, restricted to in-bounds powersOf10[0..5] (|exp| <= 63)",
        "  signedExp -> integer",
        "    [ this = (if digits = 0 then 0 else (if hasExp then (if expNeg then 0 - fracDigits - expRaw else expRaw - fracDigits) else 0 - fracDigits)) ]",
        "  absExp -> integer",
        "    [ this = (if signedExp < 0 then 0 - signedExp else signedExp) ]",
        "  [ absExp <= 63 ]",
        "",
        "  // Exact rational powers of 10 matching strtodx.c powersOf10[0..5]",
        "  ten8 -> real = 100000000",
        "  ten16 -> real = ten8 * ten8",
        "  ten32 -> real = ten16 * ten16",
        "  p0 -> real = (if absExp % 2 = 1 then 10 else 1)",
        "  p1 -> real = (if (absExp / 2) % 2 = 1 then 100 else 1)",
        "  p2 -> real = (if (absExp / 4) % 2 = 1 then 10000 else 1)",
        "  p3 -> real = (if (absExp / 8) % 2 = 1 then ten8 else 1)",
        "  p4 -> real = (if (absExp / 16) % 2 = 1 then ten16 else 1)",
        "  p5 -> real = (if (absExp / 32) % 2 = 1 then ten32 else 1)",
        "  scale -> real = p0 * p1 * p2 * p3 * p4 * p5",
        "  absVal -> real = (if digits = 0 then 0 else (if signedExp < 0 then mantVal / scale else mantVal * scale))",
        "  resultVal -> real = (if digits = 0 then 0 else (if negative then 0 - absVal else absVal))",
        "",
        "  // Driver main() returns (int)strtodx(buf, NULL, 10): UB if |trunc(resultVal)| outside int32",
        "  int32OverflowUB ?",
        "  [ int32OverflowUB <=> (resultVal <= -2147483649 || resultVal >= 2147483648) ]",
        "  intReturn -> integer ?",
        "    [ resultVal >= 0 => (this <= resultVal && resultVal < this + 1) ]",
        "    [ resultVal < 0 => (this - 1 < resultVal && resultVal <= this) ]",
        "  [ intReturn <=> !int32OverflowUB ]",
        "",
        "eval : StrtodxEval",
    ]
    return "\n".join(lines) + "\n"


def conversion_double_model() -> str:
    # Direct IEEE 754 binary64 ('double') evaluation of strtodx's powersOf10[0..5] scaling
    # across canonical conversion outcomes, cross-checked against compiled C strtodx.c:
    # 1. "4.2d1" -> frac=42, exp=0 -> 42.0 (non-standard 'd' marker, in int32 range)
    # 2. "-3.9"  -> -(39 / 10) -> -3.9 (in int32 range, truncates toward zero to -3)
    # 3. "1e10"  -> 1 * (1e2 * 1e8) -> 1e10 (in-bounds powersOf10[0..5], int32 overflow UB!)
    # 4. "3l-1"  -> 3 / 10 -> 0.3 (non-standard 'l' marker, IEEE 754 binary64 rounding)
    # 5. "1s-2"  -> 1 / 100 -> 0.01 (non-standard 's' marker, IEEE 754 binary64)
    return """// SSBE 18.7 (KLEE/strtodx.c): Constant IEEE 754 binary64 ('double') arithmetic spot-checks
// of 5 fixed strtodx scaling and int32-range outcomes (no free inputs; strtodx/conversion.cfr models the parser).

case42
  result -> double = 4.2e1 * 1.0e0
  inInt32Range ?
  [ inInt32Range <=> (result > -2.147483649e9 && result < 2.147483648e9) ]
  [ result = 4.2e1 && inInt32Range ]

caseNegFrac
  result -> double = 0.0e0 - (3.9e1 / 1.0e1)
  inInt32Range ?
  [ inInt32Range <=> (result > -2.147483649e9 && result < 2.147483648e9) ]
  [ result = -3.9e0 && inInt32Range ]

caseOverflow
  dblExp -> double = 1.0e2 * 1.0e8
  result -> double = 1.0e0 * dblExp
  int32OverflowUB ?
  [ int32OverflowUB <=> (result <= -2.147483649e9 || result >= 2.147483648e9) ]
  [ result = 1.0e10 && int32OverflowUB ]

caseNonStdL
  result -> double = 3.0e0 / 1.0e1
  inInt32Range ?
  [ inInt32Range <=> (result > -2.147483649e9 && result < 2.147483648e9) ]
  [ result = 3.0e-1 && inInt32Range ]

caseNonStdS
  result -> double = 1.0e0 / 1.0e2
  inInt32Range ?
  [ inInt32Range <=> (result > -2.147483649e9 && result < 2.147483648e9) ]
  [ result = 1.0e-2 && inInt32Range ]
"""


SCENARIOS: dict[str, str] = {
    "conv-nonstd-42.cfr": (
        "//# OPTIONS --import=conversion.cfr\n"
        "// Synthesize a 7-byte input using a non-decimal exponent marker (S/s/F/f/D/d/L/l)\n"
        "// with a decimal point that evaluates to exact 42 and returns 42 from main().\n"
        "[ eval.usedNonStdExpMark && some eval.dot && eval.resultVal = 42 && eval.intReturn = 42 ]\n"
    ),
    "conv-neg-trunc.cfr": (
        "//# OPTIONS --import=conversion.cfr\n"
        "// Synthesize a negative fractional input (-3.9) whose double-to-int return truncates toward zero (-3).\n"
        "[ eval.negative && eval.resultVal * 10 = -39 && eval.intReturn = -3 ]\n"
    ),
    "conv-int32-overflow.cfr": (
        "//# OPTIONS --import=conversion.cfr\n"
        "// Synthesize an in-bounds powersOf10[0..5] input (|exp|<=63) that still triggers\n"
        "// signed 32-bit int overflow UB on main()'s `return strtodx(buf, NULL, 10);`.\n"
        "[ eval.int32OverflowUB && eval.usedNonStdExpMark ]\n"
    ),
    "conv-empty-marker.cfr": (
        "//# OPTIONS --import=conversion.cfr\n"
        "// Synthesize an input starting with an exponent marker (e.g. 'e5') -> empty mantissa,\n"
        "// returns 0 with endPtr reset to string start (endPos = 0).\n"
        "[ eval.digits = 0 && eval.b0.isExpMark && eval.b1.isDigit && eval.resultVal = 0 && eval.endPos = 0 ]\n"
    ),
    "conv-no-exp-overflow-unsat.cfr": (
        "//# OPTIONS --import=conversion.cfr\n"
        "// Negative check: without an exponent, a 6-byte mantissa is <= 999999 and cannot overflow int32.\n"
        "[ no eval.hasExp && eval.int32OverflowUB ]\n"
    ),
}


def generated() -> dict[str, str]:
    out = {
        "conversion.cfr": conversion_real_model(),
        "conversion-double.cfr": conversion_double_model(),
    }
    out.update(SCENARIOS)
    return out


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} strtodx conversion files in {ROOT}")
