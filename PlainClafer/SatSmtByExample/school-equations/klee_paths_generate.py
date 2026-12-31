"""Generate Clafer models for SSBE problem.3.8.c-programs (klee_eq1.c 4-path CFG vs klee_eq2.c klee_assume)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def models() -> dict[str, str]:
    # Faithful control-flow path tree of klee_eq1.c vs klee_eq2.c over bounded mathematical integers:
    # klee_eq1.c has 4 reachable paths:
    #   ret1: circle + circle != 10
    #   ret2: circle + circle == 10 && circle*square + square != 12
    #   ret3: eq1 && eq2 && circle*square - triangle*circle != circle
    #   assertFail: eq1 && eq2 && eq3 -> unique mathematical solution (5, 2, 1)
    # klee_eq2.c replaces the three early returns with klee_assume(...), pruning ret1..ret3
    # so only assertFail remains reachable!
    klee_eq1 = (
        "//# OPTIONS --minint=-20 --maxint=20\n"
        "// SSBE problem.3.8.c-programs: 4-path control-flow model of klee_eq1.c (mathematical integers).\n"
        "Run\n"
        "  circle -> integer\n"
        "  square -> integer\n"
        "  triangle -> integer\n"
        "  [ circle >= -10 && circle <= 10 ]\n"
        "  [ square >= -10 && square <= 10 ]\n"
        "  [ triangle >= -10 && triangle <= 10 ]\n"
        "  xor outcome\n"
        "    ret1\n"
        "    ret2\n"
        "    ret3\n"
        "    assertFail\n"
        "  [ outcome.ret1 <=> (circle + circle != 10) ]\n"
        "  [ outcome.ret2 <=> (circle + circle = 10 && circle * square + square != 12) ]\n"
        "  [ outcome.ret3 <=> (circle + circle = 10 && circle * square + square = 12 && circle * square - triangle * circle != circle) ]\n"
        "  [ outcome.assertFail <=> (circle + circle = 10 && circle * square + square = 12 && circle * square - triangle * circle = circle) ]\n"
    )
    klee_eq2 = (
        "//# OPTIONS --minint=-20 --maxint=20\n"
        "// SSBE problem.3.8.c-programs: klee_assume path-pruning model of klee_eq2.c (mathematical integers).\n"
        "Run\n"
        "  circle -> integer\n"
        "  square -> integer\n"
        "  triangle -> integer\n"
        "  [ circle >= -10 && circle <= 10 ]\n"
        "  [ square >= -10 && square <= 10 ]\n"
        "  [ triangle >= -10 && triangle <= 10 ]\n"
        "  [ circle + circle = 10 ]\n"
        "  [ circle * square + square = 12 ]\n"
        "  [ circle * square - triangle * circle = circle ]\n"
    )
    return {
        "klee-eq1-paths.cfr": klee_eq1,
        "klee-eq1-ret1.cfr": "//# OPTIONS --import=klee-eq1-paths.cfr\n[ Run.outcome.ret1 ]\n",
        "klee-eq1-ret2.cfr": "//# OPTIONS --import=klee-eq1-paths.cfr\n[ Run.outcome.ret2 ]\n",
        "klee-eq1-ret3.cfr": "//# OPTIONS --import=klee-eq1-paths.cfr\n[ Run.outcome.ret3 ]\n",
        "klee-eq1-assert.cfr": "//# OPTIONS --import=klee-eq1-paths.cfr\n[ Run.outcome.assertFail ]\n",
        "klee-eq2-assume.cfr": klee_eq2,
    }


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 3 §3.8 klee_eq C-path Clafer files.")


if __name__ == "__main__":
    main()
