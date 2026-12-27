"""Generate native bv4 Clafer models for SSBE §22.4.mk85 (4-bit MK85 topological sort & comparison semantics)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

EDGES = [
    (5, 1), (3, 4), (3, 0), (7, 0), (7, 1),
    (1, 2), (1, 4), (1, 6), (0, 6),
]


def models() -> dict[str, str]:
    edge_conj = " && ".join(f"o[{a}] < o[{b}]" for a, b in EDGES)
    return {
        "mk85-4bit-unsigned.cfr": (
            "// SSBE 22.4.mk85 (tsort_MK85.py): 4-bit unsigned BitVec topological sort (150 orders, native bv4).\n"
            "Sort\n"
            "  o[8] -> bv4\n"
            "  for i in 0..7\n"
            "    [ o[i] < 8 ]\n"
            "  for i in 0..6\n"
            "    for j in 0..7\n"
            "      if j > i\n"
            "        [ o[i] != o[j] ]\n"
            f"  [ {edge_conj} ]\n"
        ),
        "mk85-4bit-signed-unsat.cfr": (
            "// SSBE 22.4.mk85 semantics check: under signed 4-bit comparison, constant 8 wraps to -8,\n"
            "// making order[i] <s 8 unsatisfiable (UNSAT). Confirms MK85 uses unsigned bvult (native bv4).\n"
            "Sort\n"
            "  o[8] -> bv4\n"
            "  for i in 0..7\n"
            "    [ bvslt(o[i], 8) ]\n"
        ),
    }


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} native bv4 MK85 tsort Clafer files.")


if __name__ == "__main__":
    main()
