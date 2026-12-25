"""Generate Clafer models for SSBE §22.4.mk85 (4-bit MK85 topological sort & comparison semantics)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from proofs.generate import BitCircuit

EDGES = [
    (5, 1), (3, 4), (3, 0), (7, 0), (7, 1),
    (1, 2), (1, 4), (1, 6), (0, 6),
]


def models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. Faithful 4-bit unsigned MK85 model (order[i] in BitVec(4), 0 <=u order[i] <u 8, distinct, 9 edges)
    bc = BitCircuit()
    words = [bc.new_word(4, f"o{i}") for i in range(8)]
    eight = bc.const_word(8, 4)
    # 0 <=u order[i] <u 8 (exact bvult against 4-bit constant 8 = 0b1000)
    for i in range(8):
        lt8 = bc.bv_ult(words[i], eight)
        bc.constraints.append(bc.expr(lt8))
    # Distinct(order)
    for i in range(8):
        for j in range(i + 1, 8):
            bc.assert_neq_words(words[i], words[j])
    # DAG edges a <u b
    for a, b in EDGES:
        lt = bc.bv_ult(words[a], words[b])
        bc.constraints.append(bc.expr(lt))
    out["mk85-4bit-unsigned.cfr"] = bc.render(
        "// SSBE 22.4.mk85 (tsort_MK85.py): 4-bit unsigned BitVec topological sort (150 orders).",
        root_name="Sort",
    )

    # 2. Signed 4-bit comparison semantics check: in 4-bit two's complement, 8 == 0b1000 == -8,
    #    so order[i] <s 8 is UNSAT (no 4-bit signed value is strictly less than -8).
    bc = BitCircuit()
    words = [bc.new_word(4, f"o{i}") for i in range(8)]
    eight = bc.const_word(8, 4)
    for i in range(8):
        # Signed 0 <=s order[i] and order[i] <s 8 (where 8 wraps to -8 in 4-bit signed!)
        lt8 = bc.bv_slt(words[i], eight)
        bc.constraints.append(bc.expr(lt8))
    out["mk85-4bit-signed-unsat.cfr"] = bc.render(
        "// SSBE 22.4.mk85 semantics check: under signed 4-bit comparison, constant 8 wraps to -8,\n"
        "// making order[i] <s 8 unsatisfiable (UNSAT). Confirms MK85 uses unsigned bvult.",
        root_name="Sort",
    )
    return out


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 22 §22.4 MK85 tsort Clafer files.")


if __name__ == "__main__":
    main()
