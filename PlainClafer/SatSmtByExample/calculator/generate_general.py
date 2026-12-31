"""Generate faithful Clafer models for the full 4-byte KLEE calc.c driver (SSBE 18.8)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def general_model() -> str:
    return """//# OPTIONS --minint=-1000 --maxint=1000
// SSBE 18.8 (KLEE/calc.c): Faithful scanner and LL(1) parser for the full
// four-byte NUL-terminated driver (char input[4], input[3] == 0).
// Covers whitespace skipping, unary minus, parentheses, multi-digit numbers,
// binary ops, division/remainder by zero, dead trailing-junk check (main returns
// before checking look_ahead != END_INPUT), the '^' ADD_OP infinite-loop bug,
// missing ')' error(1), and signed-char isdigit(ch < -1) UB.

abstract Byte
  idx -> integer
  value -> integer
    [ this >= -128 && this <= 127 ]
  xor charClass
    negUB
      [ value <= -2 ]
    eofChar
      [ value = -1 ]
    digit
      [ value >= 48 && value <= 57 ]
    space
      [ value = 32 || value = 9 || value = 13 ]
    endCh
      [ value = 0 || value = 10 ]
    plusCh
      [ value = 43 ]
    minusCh
      [ value = 45 ]
    caretCh
      [ value = 94 ]
    starCh
      [ value = 42 ]
    slashCh
      [ value = 47 ]
    modCh
      [ value = 37 ]
    lparenCh
      [ value = 40 ]
    rparenCh
      [ value = 41 ]
    tildeCh
      [ value = 126 ]
    otherBad
      [ value >= 1 && value <= 127
        && value != 9 && value != 10 && value != 13 && value != 32
        && value != 37 && value != 40 && value != 41 && value != 42
        && value != 43 && value != 45 && value != 47
        && !(value >= 48 && value <= 57)
        && value != 94 && value != 126 ]

b0 : Byte
  [ idx = 0 ]
b1 : Byte
  [ idx = 1 ]
b2 : Byte
  [ idx = 2 ]
b3 : Byte
  [ idx = 3 && value = 0 ]

abstract Token
  startPos -> integer
    [ this >= 0 && this <= 3 ]
  pos -> integer
    [ this >= parent.startPos && this <= 3 ]
  nextPos -> integer
    [ this >= 0 && this <= 3 ]
  tokByte -> Byte
    [ this.idx = pos && !this.charClass.space ]
  [ all b : Byte | (b.idx >= startPos && b.idx < pos) => b.charClass.space ]
  stopByte -> Byte
    [ this.idx = nextPos ]
  numVal -> integer
    [ this >= 0 && this <= 999 ]
  xor kind
    isdigitUB
      [ (tokByte.charClass.negUB && nextPos = 3)
        || (tokByte.charClass.digit && nextPos > pos && stopByte.charClass.negUB
            && (all b : Byte | (b.idx >= pos && b.idx < nextPos) => b.charClass.digit)) ]
      [ numVal = 0 ]
    badChar
      [ tokByte.charClass.eofChar || tokByte.charClass.otherBad ]
      [ nextPos = 3 && numVal = 0 ]
    endInput
      [ tokByte.charClass.endCh && nextPos = 3 && numVal = 0 ]
    number
      [ tokByte.charClass.digit && nextPos > pos
        && !stopByte.charClass.digit && !stopByte.charClass.negUB ]
      [ all b : Byte | (b.idx >= pos && b.idx < nextPos) => b.charClass.digit ]
      [ (nextPos - pos = 1) => numVal = tokByte.value - 48 ]
      [ (nextPos - pos = 2) =>
          numVal = 10 * (tokByte.value - 48) + ((if pos = 0 then b1.value else b2.value) - 48) ]
      [ (nextPos - pos = 3) =>
          numVal = 100 * (b0.value - 48) + 10 * (b1.value - 48) + (b2.value - 48) ]
    plusOp
      [ tokByte.charClass.plusCh && nextPos = pos + 1 && numVal = 0 ]
    minusOp
      [ tokByte.charClass.minusCh && nextPos = pos + 1 && numVal = 0 ]
    caretOp
      [ tokByte.charClass.caretCh && nextPos = pos + 1 && numVal = 0 ]
    starOp
      [ tokByte.charClass.starCh && nextPos = pos + 1 && numVal = 0 ]
    slashOp
      [ tokByte.charClass.slashCh && nextPos = pos + 1 && numVal = 0 ]
    modOp
      [ tokByte.charClass.modCh && nextPos = pos + 1 && numVal = 0 ]
    lparen
      [ tokByte.charClass.lparenCh && nextPos = pos + 1 && numVal = 0 ]
    rparen
      [ tokByte.charClass.rparenCh && nextPos = pos + 1 && numVal = 0 ]
    tildeOp
      [ tokByte.charClass.tildeCh && nextPos = pos + 1 && numVal = 0 ]

t0 : Token
  [ startPos = 0 ]
t1 : Token
  [ startPos = t0.nextPos ]
t2 : Token
  [ startPos = t1.nextPos ]

// Helper predicates on token kinds
calc
  // Lazy scan demand: calc.c only calls scan() for t1 / t2 on paths that call advance().
  needT1 ?
  needT2 ?
  [ needT1 <=> (t0.kind.number || t0.kind.minusOp || t0.kind.lparen) ]
  [ needT2 <=> (
      (t0.kind.number && (t1.kind.plusOp || t1.kind.minusOp || t1.kind.starOp || t1.kind.slashOp || t1.kind.modOp))
      || (t0.kind.minusOp && (t1.kind.number || t1.kind.lparen))
      || (t0.kind.lparen && (t1.kind.number || t1.kind.minusOp || t1.kind.lparen))
    ) ]

  // Helper: does whitespace get skipped by any actually scanned token?
  skippedWhitespace ?
  [ skippedWhitespace <=> (
      (t0.pos > t0.startPos)
      || (needT1 && t1.pos > t1.startPos)
      || (needT2 && t2.pos > t2.startPos)
    ) ]

  xor outcome
    isdigitUB
      [ t0.kind.isdigitUB
        || (needT1 && t1.kind.isdigitUB)
        || (needT2 && t2.kind.isdigitUB) ]

    exitBadChar
      [ !t0.kind.isdigitUB && !(needT1 && t1.kind.isdigitUB) && !(needT2 && t2.kind.isdigitUB) ]
      [ t0.kind.badChar
        || (needT1 && t1.kind.badChar)
        || (needT2 && t2.kind.badChar) ]

    caretLoop
      [ (t0.kind.number && t1.kind.caretOp)
        || (t0.kind.minusOp && t1.kind.number && t2.kind.caretOp)
        || (t0.kind.lparen && t1.kind.number && t2.kind.caretOp) ]

    zeroDivisor
      [ t0.kind.number && (t1.kind.slashOp || t1.kind.modOp) && t2.kind.number && t2.numVal = 0 ]

    missingRightParen
      [ (t0.kind.minusOp && t1.kind.lparen && t2.kind.number)
        || (t0.kind.lparen && t1.kind.number && (t2.kind.endInput || t2.kind.lparen || t2.kind.tildeOp || t2.kind.number))
        || (t0.kind.lparen && t1.kind.minusOp && t2.kind.number)
        || (t0.kind.lparen && t1.kind.lparen && t2.kind.number) ]

    returned
      value -> integer
        [ this >= -999 && this <= 999 ]
      trailingJunk ?
      usedUnaryMinus ?
      usedParens ?
      // Four exact returning grammatical shapes in 3 bytes:
      // 1) NUM [stop/junk]
      // 2) NUM op NUM
      // 3) - NUM [stop/junk]
      // 4) ( NUM )
      xor shape
        singleNum
          [ t0.kind.number && (t1.kind.endInput || t1.kind.rparen || t1.kind.lparen || t1.kind.tildeOp || t1.kind.number) ]
          [ value = t0.numVal ]
          [ trailingJunk <=> !t1.kind.endInput ]
          [ no usedUnaryMinus && no usedParens ]
        binaryExpr
          [ t0.kind.number && (t1.kind.plusOp || t1.kind.minusOp || t1.kind.starOp || t1.kind.slashOp || t1.kind.modOp) && t2.kind.number ]
          [ !((t1.kind.slashOp || t1.kind.modOp) && t2.numVal = 0) ]
          [ t1.kind.plusOp => value = t0.numVal + t2.numVal ]
          [ t1.kind.minusOp => value = t0.numVal - t2.numVal ]
          [ t1.kind.starOp => value = t0.numVal * t2.numVal ]
          [ t1.kind.slashOp => value = t0.numVal / (if t2.numVal = 0 then 1 else t2.numVal) ]
          [ t1.kind.modOp => value = t0.numVal % (if t2.numVal = 0 then 1 else t2.numVal) ]
          [ no trailingJunk && no usedUnaryMinus && no usedParens ]
        unaryNeg
          [ t0.kind.minusOp && t1.kind.number && (t2.kind.endInput || t2.kind.rparen || t2.kind.lparen || t2.kind.tildeOp || t2.kind.number) ]
          [ value = 0 - t1.numVal ]
          [ trailingJunk <=> !t2.kind.endInput ]
          [ usedUnaryMinus && no usedParens ]
        parenNum
          [ t0.kind.lparen && t1.kind.number && t2.kind.rparen ]
          [ value = t1.numVal ]
          [ no trailingJunk && no usedUnaryMinus && usedParens ]

    exitUnexpectedToken
      [ !t0.kind.isdigitUB && !t0.kind.badChar
        && !(needT1 && (t1.kind.isdigitUB || t1.kind.badChar))
        && !(needT2 && (t2.kind.isdigitUB || t2.kind.badChar)) ]
      [ // Unexpected t0:
        (t0.kind.plusOp || t0.kind.caretOp || t0.kind.starOp || t0.kind.slashOp || t0.kind.modOp || t0.kind.rparen || t0.kind.tildeOp || t0.kind.endInput)
        // Binary op missing RHS number:
        || (t0.kind.number && (t1.kind.plusOp || t1.kind.minusOp || t1.kind.starOp || t1.kind.slashOp || t1.kind.modOp) && !t2.kind.number)
        // Unary minus followed by non-(number|lparen), or -NUM op (missing RHS), or -( non-number:
        || (t0.kind.minusOp && !t1.kind.number && !t1.kind.lparen)
        || (t0.kind.minusOp && t1.kind.number && (t2.kind.plusOp || t2.kind.minusOp || t2.kind.starOp || t2.kind.slashOp || t2.kind.modOp))
        || (t0.kind.minusOp && t1.kind.lparen && !t2.kind.number)
        // Left paren followed by unexpected token or incomplete inner op:
        || (t0.kind.lparen && !t1.kind.number && !t1.kind.minusOp && !t1.kind.lparen)
        || (t0.kind.lparen && t1.kind.number && (t2.kind.plusOp || t2.kind.minusOp || t2.kind.starOp || t2.kind.slashOp || t2.kind.modOp))
        || (t0.kind.lparen && (t1.kind.minusOp || t1.kind.lparen) && !t2.kind.number) ]
"""


SCENARIOS: dict[str, str] = {
    "general-unary.cfr": (
        "//# OPTIONS --import=general.cfr\n"
        "// Synthesize a unary-minus expression evaluating to -12.\n"
        "[ calc.outcome.returned.usedUnaryMinus && calc.outcome.returned.value = -12 ]\n"
    ),
    "general-parens.cfr": (
        "//# OPTIONS --import=general.cfr\n"
        "// Synthesize a parenthesized expression evaluating to 7.\n"
        "[ calc.outcome.returned.usedParens && calc.outcome.returned.value = 7 ]\n"
    ),
    "general-whitespace.cfr": (
        "//# OPTIONS --import=general.cfr\n"
        "// Synthesize a whitespace-prefixed unary-minus expression returning -5.\n"
        "[ calc.skippedWhitespace && calc.outcome.returned.usedUnaryMinus && calc.outcome.returned.value = -5 ]\n"
    ),
    "general-trailing-junk.cfr": (
        "//# OPTIONS --import=general.cfr\n"
        "// Synthesize a valid expression that returns 5 despite trailing junk (dead check at calc.c:66).\n"
        "[ calc.outcome.returned.trailingJunk && calc.outcome.returned.value = 5 && t1.kind.tildeOp ]\n"
    ),
    "general-caret-loop.cfr": (
        "//# OPTIONS --import=general.cfr\n"
        "// Synthesize an input triggering the '^' ADD_OP infinite loop (calc.c:116 & 252-266).\n"
        "[ calc.outcome.caretLoop ]\n"
    ),
    "general-missing-rparen.cfr": (
        "//# OPTIONS --import=general.cfr\n"
        "// Synthesize an input triggering error(\"missing ')'\") (calc.c:198).\n"
        "[ calc.outcome.missingRightParen ]\n"
    ),
    "general-isdigit-ub.cfr": (
        "//# OPTIONS --import=general.cfr\n"
        "// Synthesize a signed-char input violating the C isdigit(ch >= -1) contract.\n"
        "[ calc.outcome.isdigitUB ]\n"
    ),
    "general-double-minus-unsat.cfr": (
        "//# OPTIONS --import=general.cfr\n"
        "// Negative check: '--d' cannot return a value because factor() calls unsigned_factor().\n"
        "[ b0.value = 45 && b1.value = 45 && b2.value = 53 && calc.outcome.returned ]\n"
    ),
}


def generated() -> dict[str, str]:
    out = {"general.cfr": general_model()}
    out.update(SCENARIOS)
    return out


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} general calculator files in {ROOT}")
