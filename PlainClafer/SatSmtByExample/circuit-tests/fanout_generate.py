"""Generate Clafer models for SSBE §14.3.fanout (Knuth TAOCP 7.2.2.2 fanout fault testing)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

FANOUT_STEMS_IN = ("x1", "x2", "y1", "y2", "y3")
FANOUT_STEMS_GATE = ("z1", "z2", "z3", "z4", "z5", "a2", "a3", "b1", "b2", "b3", "c1", "c2", "p", "q", "s")
FANOUT_SUBSTEMS = ("x1_23", "x2_23")
FANOUT_BRANCHES_IN = (
    "x1->z1", "x1->a2", "x1->a3",
    "x2->b1", "x2->b2", "x2->b3",
    "y1->z1", "y1->b1",
    "y2->a2", "y2->b2",
    "y3->a3", "y3->b3",
)
FANOUT_BRANCHES_GATE = (
    "a2->c1", "a2->z2",
    "b1->c1", "b1->z2",
    "a3->p", "a3->s",
    "b2->p", "b2->s",
    "s->q", "s->z3",
    "c1->q", "c1->z3",
    "b3->z5", "b3->z4",
    "c2->z5", "c2->z4",
)
ALL_FANOUT_WIRES = FANOUT_STEMS_IN + FANOUT_STEMS_GATE + FANOUT_SUBSTEMS + FANOUT_BRANCHES_IN + FANOUT_BRANCHES_GATE


def eval_circuit_fanout(vec: int, fault: tuple[str, int] | None = None) -> tuple[int, int, int, int, int]:
    """Evaluate the 3x2 binary multiplier with optional single stuck-at wire/branch fault."""
    def sig(name: str, val: int) -> int:
        if fault is not None and fault[0] == name:
            return fault[1]
        return val

    x1 = sig("x1", (vec >> 0) & 1)
    x2 = sig("x2", (vec >> 1) & 1)
    y1 = sig("y1", (vec >> 2) & 1)
    y2 = sig("y2", (vec >> 3) & 1)
    y3 = sig("y3", (vec >> 4) & 1)
    # Two-way fanout sub-stems drawn explicitly in Knuth's Fig. 40 (circuit.png):
    x1_23 = sig("x1_23", x1)
    x2_23 = sig("x2_23", x2)

    z1 = sig("z1", sig("y1->z1", y1) & sig("x1->z1", x1))
    b1 = sig("b1", sig("y1->b1", y1) & sig("x2->b1", x2))
    a2 = sig("a2", sig("x1->a2", x1_23) & sig("y2->a2", y2))
    b2 = sig("b2", sig("y2->b2", y2) & sig("x2->b2", x2_23))
    a3 = sig("a3", sig("x1->a3", x1_23) & sig("y3->a3", y3))
    b3 = sig("b3", sig("y3->b3", y3) & sig("x2->b3", x2_23))

    p = sig("p", sig("a3->p", a3) & sig("b2->p", b2))
    s = sig("s", sig("a3->s", a3) ^ sig("b2->s", b2))
    c1 = sig("c1", sig("a2->c1", a2) & sig("b1->c1", b1))
    z2 = sig("z2", sig("a2->z2", a2) ^ sig("b1->z2", b1))

    q = sig("q", sig("s->q", s) & sig("c1->q", c1))
    z3 = sig("z3", sig("s->z3", s) ^ sig("c1->z3", c1))

    c2 = sig("c2", p | q)

    z5 = sig("z5", sig("b3->z5", b3) & sig("c2->z5", c2))
    z4 = sig("z4", sig("b3->z4", b3) ^ sig("c2->z4", c2))
    return (z1, z2, z3, z4, z5)


def fanout_fault_detectors() -> tuple[dict[tuple[str, int], list[int]], list[tuple[str, int]]]:
    """Return (detectable_fault -> detecting_vectors, undetectable_faults)."""
    good = [eval_circuit_fanout(v) for v in range(32)]
    detectable: dict[tuple[str, int], list[int]] = {}
    undetectable: list[tuple[str, int]] = []
    for wire in ALL_FANOUT_WIRES:
        for val in (0, 1):
            det = [v for v in range(32) if eval_circuit_fanout(v, (wire, val)) != good[v]]
            if det:
                detectable[(wire, val)] = det
            else:
                undetectable.append((wire, val))
    return detectable, undetectable


def models() -> dict[str, str]:
    detectable, undetectable = fanout_fault_detectors()
    assert undetectable == [("s->q", 1)], f"Unexpected undetectable faults: {undetectable}"
    lines = [
        "//# OPTIONS --import=candidates.cfr",
        "// SSBE 14.3.fanout (Knuth TAOCP 7.2.2.2): observe every detectable single stuck-at",
        "// fault across all 50 wires (primary inputs, gate outputs, sub-stems, and fanout branches).",
        "// Note: branch fault (s->q stuck at 1) is logically undetectable (see fanout-sq1-undetectable.cfr).",
    ]
    for (wire, val), det in detectable.items():
        choices = " || ".join(f"t{j}" for j in det)
        lines.append(f"// {wire} stuck at {val}")
        lines.append(f"[ {choices} ]")
    fanout_base = "\n".join(lines) + "\n"

    # Direct symbolic Clafer proof that (s->q stuck at 1) is undetectable for ALL 32 inputs!
    sq1_proof = (
        "// SSBE 14.3.fanout: symbolic proof that fanout branch (s->q stuck at 1) cannot change\n"
        "// any primary output (z1..z5) for any of the 32 input vectors (UNSAT).\n"
        "opt Witness\n"
        "  x1\n  x2\n  y1\n  y2\n  y3\n"
        "  z1\n  b1\n  a2\n  b2\n  a3\n  b3\n"
        "  p\n  s\n  c1\n  z2\n  q_good\n  z3\n  c2_good\n  z5_good\n  z4_good\n"
        "  q_fault\n  c2_fault\n  z5_fault\n  z4_fault\n"
        "  [ z1 <=> (y1 && x1) ]\n"
        "  [ b1 <=> (y1 && x2) ]\n"
        "  [ a2 <=> (x1 && y2) ]\n"
        "  [ b2 <=> (y2 && x2) ]\n"
        "  [ a3 <=> (x1 && y3) ]\n"
        "  [ b3 <=> (y3 && x2) ]\n"
        "  [ p  <=> (a3 && b2) ]\n"
        "  [ s  <=> (a3 xor b2) ]\n"
        "  [ c1 <=> (a2 && b1) ]\n"
        "  [ z2 <=> (a2 xor b1) ]\n"
        "  [ z3 <=> (s xor c1) ]\n"
        "  // Good circuit: q_good = s && c1\n"
        "  [ q_good   <=> (s && c1) ]\n"
        "  [ c2_good  <=> (p || q_good) ]\n"
        "  [ z5_good  <=> (b3 && c2_good) ]\n"
        "  [ z4_good  <=> (b3 xor c2_good) ]\n"
        "  // Faulty circuit (s->q stuck at 1): q_fault = 1 && c1 = c1\n"
        "  [ q_fault  <=> c1 ]\n"
        "  [ c2_fault <=> (p || q_fault) ]\n"
        "  [ z5_fault <=> (b3 && c2_fault) ]\n"
        "  [ z4_fault <=> (b3 xor c2_fault) ]\n"
        "  // Try to observe any difference on primary outputs z4 or z5:\n"
        "  [ (z4_good xor z4_fault) || (z5_good xor z5_fault) ]\n"
    )
    sq1_cons = sq1_proof.replace(
        "  // Try to observe any difference on primary outputs z4 or z5:\n"
        "  [ (z4_good xor z4_fault) || (z5_good xor z5_fault) ]\n",
        "  // Consistency: fault IS activated locally (s=0, c1=1 -> q_good=0, q_fault=1) yet masked by p=1!\n"
        "  [ !s && c1 && !q_good && q_fault && p && (z4_good <=> z4_fault) && (z5_good <=> z5_fault) ]\n",
    )

    return {
        "fanout-observable.cfr": fanout_base,
        "fanout-optimize.cfr": "//# OPTIONS --import=fanout-observable.cfr\n<< minimize #Trial >>\n",
        "fanout-five.cfr": "//# OPTIONS --import=fanout-observable.cfr\n[ #Trial = 5 ]\n",
        "fanout-four-unsat.cfr": "//# OPTIONS --import=fanout-observable.cfr\n[ #Trial = 4 ]\n",
        "fanout-sq1-consistency.cfr": sq1_cons,
        "fanout-sq1-undetectable.cfr": sq1_proof,
    }


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 14 fanout-fault Clafer files.")


if __name__ == "__main__":
    main()
