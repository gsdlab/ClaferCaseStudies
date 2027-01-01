"""Generate Clafer models for Chapter 23 (Toy-level Solvers)."""
from __future__ import annotations

import itertools
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Exact sorted 32-element array from solvers/MK85/MaxSMT/binsearch.c
BINSEARCH_ARRAY = [
    335, 481, 668, 1169, 1288, 1437, 1485, 1523,
    1839, 2058, 2537, 2585, 2698, 2722, 3245, 3675,
    4067, 4139, 4356, 4599, 5578, 6334, 6751, 7244,
    7845, 8220, 8272, 8296, 8297, 8358, 9138, 9650,
]


# ---------------------------------------------------------------------------
# §23.1 POPCNT4.cnf (112-clause DIMACS CNF vs idiomatic Clafer cardinality)
# ---------------------------------------------------------------------------

def _popcnt4_cnf() -> str:
    """Exact 112-clause CNF from solvers/backtrack/POPCNT4.cnf (p cnf 8 112)."""
    lines = [
        "// Ch23 §23.1 Literal 112-clause DIMACS CNF from solvers/backtrack/POPCNT4.cnf (70 solutions)",
        "Problem",
    ]
    for i in range(1, 9):
        lines.append(f"    x{i} ?")
    # 56 negative 5-clauses (at most 4 true) + 56 positive 5-clauses (at least 4 true)
    for comb in itertools.combinations(range(1, 9), 5):
        lines.append("    [ " + " || ".join(f"!x{i}" for i in comb) + " ]")
    for comb in itertools.combinations(range(1, 9), 5):
        lines.append("    [ " + " || ".join(f"x{i}" for i in comb) + " ]")
    return "\n".join(lines) + "\n"


def _popcnt4_card() -> str:
    """Idiomatic Clafer group-cardinality model for POPCNT4 (70 solutions)."""
    lines = [
        "// Ch23 §23.1 Idiomatic Clafer 4..4 group-cardinality model for POPCNT4 (70 solutions)",
        "Problem",
        "    4..4 bits",
    ]
    for i in range(1, 9):
        lines.append(f"        x{i}")
    return "\n".join(lines) + "\n"


def _popcnt4_equiv() -> str:
    """Proves 112-clause POPCNT4.cnf is equivalent to (#Bit = 4) over all 256 assignments (UNSAT)."""
    lines = [
        "// Ch23 §23.1 Equivalence of 112-clause POPCNT4.cnf and (#Bit = 4) over all 2^8 inputs (UNSAT)",
        "abstract Bit",
        "Problem",
    ]
    for i in range(1, 9):
        lines.append(f"    x{i} : Bit ?")
    lines.append("    cnfSat ?")
    clauses = []
    for comb in itertools.combinations(range(1, 9), 5):
        clauses.append("(" + " || ".join(f"!x{i}" for i in comb) + ")")
    for comb in itertools.combinations(range(1, 9), 5):
        clauses.append("(" + " || ".join(f"x{i}" for i in comb) + ")")
    lines.append("    [ cnfSat <=> (" + " && ".join(clauses) + ") ]")
    lines.append("    [ !(cnfSat <=> (#Bit = 4)) ]")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §23.2 SAT_WL 8-bit integer factorization (pure-Boolean binary multiplier)
# ---------------------------------------------------------------------------

def _factor8(target: int) -> str:
    """Pure-Boolean 8-bit multiplier a * b = target with 2 <= a <= b < 256 and exact 16-bit product."""
    decls: list[str] = []
    cons: list[str] = []
    for k in range(8):
        decls += [f"    a{k} ?", f"    b{k} ?"]
    # a >= 2 (at least one of a1..a7 is set)
    cons.append("    [ " + " || ".join(f"a{k}" for k in range(1, 8)) + " ]")
    # b >= 2 (at least one of b1..b7 is set)
    cons.append("    [ " + " || ".join(f"b{k}" for k in range(1, 8)) + " ]")
    # Symmetry breaking: a <= b (lexicographic from MSB 7 down to LSB 0)
    # le_k holds iff a[0..k] <= b[0..k]
    for k in range(8):
        decls.append(f"    le{k} ?")
        if k == 0:
            cons.append("    [ le0 <=> (!a0 || b0) ]")
        else:
            cons.append(f"    [ le{k} <=> ((!a{k} && b{k}) || ((a{k} <=> b{k}) && le{k-1})) ]")
    cons.append("    [ le7 ]")

    # Partial products pp_{i}_{j} = a_i && b_j
    cols: list[list[str]] = [[] for _ in range(16)]
    for i in range(8):
        for j in range(8):
            nm = f"pp_{i}_{j}"
            decls.append(f"    {nm} ?")
            cons.append(f"    [ {nm} <=> (a{i} && b{j}) ]")
            cols[i + j].append(nm)

    # Reduce each column using half/full adders (Dadda/ripple reduction)
    gate_id = 0
    for k in range(16):
        c = list(cols[k])
        while len(c) >= 3:
            u, v, w = c.pop(0), c.pop(0), c.pop(0)
            s = f"s{k}_{gate_id}"
            co = f"c{k}_{gate_id}"
            gate_id += 1
            decls += [f"    {s} ?", f"    {co} ?"]
            cons.append(f"    [ {s} <=> ({u} <=> ({v} <=> {w})) ]")
            cons.append(f"    [ {co} <=> (({u} && {v}) || ({u} && {w}) || ({v} && {w})) ]")
            c.append(s)
            if k + 1 < 16:
                cols[k + 1].append(co)
        if len(c) == 2:
            u, v = c.pop(0), c.pop(0)
            s = f"s{k}_{gate_id}"
            co = f"c{k}_{gate_id}"
            gate_id += 1
            decls += [f"    {s} ?", f"    {co} ?"]
            cons.append(f"    [ {s} <=> ({u} <=> !{v}) ]")
            cons.append(f"    [ {co} <=> ({u} && {v}) ]")
            c.append(s)
            if k + 1 < 16:
                cols[k + 1].append(co)
        want = bool((target >> k) & 1)
        if not c:
            if want:
                cons.append("    [ 1 = 0 ]")
        else:
            bit = c[0]
            cons.append(f"    [ {bit} ]" if want else f"    [ !{bit} ]")

    return f"// Ch23 §23.2 SAT_WL 8-bit integer factorization: a * b = {target} (2 <= a <= b)\nProblem\n" + "\n".join(decls + cons) + "\n"


# ---------------------------------------------------------------------------
# §23.3.1 MK85 4-bit ripple-carry full-adder circuit (bvadd_example.smt, tmp.cnf)
# ---------------------------------------------------------------------------

def _mk85_adder4(mode: str) -> str:
    """Exact Tseitin 4-bit ripple-carry full adder from solvers/MK85/adder/main.tex."""
    lines = [
        "//# OPTIONS --minint=0 --maxint=31" if mode == "equiv" else "",
        f"// Ch23 §23.3.1 MK85 4-bit Tseitin ripple-carry full adder ({mode})",
        "Problem",
    ]
    lines = [ln for ln in lines if ln]
    for k in range(4):
        lines += [
            f"    a{k} ?",
            f"    b{k} ?",
            f"    xor1_{k} ?",
            f"    sum{k} ?",
            f"    and1_{k} ?",
            f"    and2_{k} ?",
            f"    cout{k} ?",
        ]
    # Exact add_FA(a, b, cin, s, cout) gates matching MK85_adder lines 70-84 (cin0 = 0)
    for k in range(4):
        lines.append(f"    [ xor1_{k} <=> (a{k} <=> !b{k}) ]")
        if k == 0:
            lines.append("    [ sum0 <=> xor1_0 ]")
            lines.append("    [ !and1_0 ]")
        else:
            lines.append(f"    [ sum{k} <=> (xor1_{k} <=> !cout{k-1}) ]")
            lines.append(f"    [ and1_{k} <=> (xor1_{k} && cout{k-1}) ]")
        lines.append(f"    [ and2_{k} <=> (a{k} && b{k}) ]")
        lines.append(f"    [ cout{k} <=> (and1_{k} || and2_{k}) ]")

    if mode == "bvadd4":
        # a + b == 4 (0b0100) mod 16 -> 16 exact solutions
        lines += [
            "    [ !sum0 ]",
            "    [ !sum1 ]",
            "    [ sum2 ]",
            "    [ !sum3 ]",
        ]
    elif mode == "equiv":
        # Prove bitwise ripple-carry sum == (a + b) % 16 over all 256 pairs (UNSAT)
        lines += [
            "    aVal -> integer = (if a0 then 1 else 0) + (if a1 then 2 else 0) + (if a2 then 4 else 0) + (if a3 then 8 else 0)",
            "    bVal -> integer = (if b0 then 1 else 0) + (if b1 then 2 else 0) + (if b2 then 4 else 0) + (if b3 then 8 else 0)",
            "    sVal -> integer = (if sum0 then 1 else 0) + (if sum1 then 2 else 0) + (if sum2 then 4 else 0) + (if sum3 then 8 else 0)",
            "    [ sVal != (aVal + bVal) % 16 ]",
        ]
    elif mode == "modular":
        # Modular companion composed from shared lib/bits.cfr RippleAdder<4> (same 16 solutions)
        return (
            "//# OPTIONS --import=../../lib/bits.cfr\n"
            "// Ch23 §23.3.1 MK85 4-bit adder composed from shared lib/bits.cfr RippleAdder<4>.\n"
            "adder : RippleAdder<4>\n"
            "    [ !out.b[0] && !out.b[1] && out.b[2] && !out.b[3] ]\n"
        )
    else:
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §23.3.2 MK85 Combinatorial Optimization: GCD_BV2.smt (GCD[861, 3969, 840] = 21)
# ---------------------------------------------------------------------------

def _mk85_gcd(mode: str) -> str:
    # Keep bounds tight enough for Choco-solver/Z3 (and Alloy for feasible/above-21? Wait: 3969 fits 13-bit Alloy if needed,
    # or let's use Z3/Choco-solver for 3969 and also provide a 2-number GCD(14,8) for Alloy too!)
    lines = [
        "//# OPTIONS --minint=0 --maxint=4095",
        f"// Ch23 §23.3.2 MK85 Combinatorial Optimization GCD[861, 3969, 840] ({mode})",
        "Problem",
        "    x -> integer",
        "    y -> integer",
        "    z -> integer",
        "    gcd -> integer",
        "    [ gcd >= 1 && gcd <= 840 ]",
        "    [ x >= 1 && x <= 861 ]",
        "    [ y >= 1 && y <= 3969 ]",
        "    [ z >= 1 && z <= 840 ]",
        "    [ x * gcd = 861 ]",
        "    [ y * gcd = 3969 ]",
        "    [ z * gcd = 840 ]",
    ]
    if mode == "optimize":
        lines.append("<< maximize Problem.gcd >>")
    elif mode == "above-21-unsat":
        lines.append("    [ gcd > 21 ]")
    elif mode != "feasible":
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# §23.3.3 MK85 Barrel Shifter (shifter_EN.tex, 1.c, 2.c)
# ---------------------------------------------------------------------------

def _mk85_barrel_shifter(direction: str, masked: bool) -> str:
    """Exact 5-tier 32-bit multiplexer barrel shifter + disableShifter from solvers/MK85/2.c.

    direction='shl': SMT listing (bvshl a b) == 0x12345678 -> unique (0x02468acf, 3) when masked.
    direction='shr': prose text (a >> b) == 0x12345678 -> UNSAT when masked, SAT when unmasked!
    """
    decls: list[str] = []
    cons: list[str] = []
    for k in range(32):
        decls.append(f"    a{k} ?")
    # 5 shift selector bits b0..b4 + 1 high-bit disable flag b_hi (represents OR of b5..b31 in 2.c!)
    for k in range(5):
        decls.append(f"    b{k} ?")
    decls.append("    b_hi ?")

    if masked:
        # (a & 0xf1110100) == 0
        for k in range(32):
            if (0xF1110100 >> k) & 1:
                cons.append(f"    [ !a{k} ]")

    cur = [f"a{k}" for k in range(32)]
    for tier in range(5):
        sh = 1 << tier
        nxt: list[str] = []
        for k in range(32):
            nm = f"t{tier}_{k}"
            decls.append(f"    {nm} ?")
            if direction == "shl":
                shifted = cur[k - sh] if k >= sh else "0"
            elif direction == "shr":
                shifted = cur[k + sh] if k + sh < 32 else "0"
            else:
                raise ValueError(direction)
            if shifted == "0":
                cons.append(f"    [ {nm} <=> (!b{tier} && {cur[k]}) ]")
            else:
                cons.append(f"    [ {nm} <=> ((b{tier} && {shifted}) || (!b{tier} && {cur[k]})) ]")
            nxt.append(nm)
        cur = nxt

    # disableShifter: if b_hi then 0 else cur (matches 2.c lines 32-35)
    target = 0x12345678
    for k in range(32):
        out_nm = f"out{k}"
        decls.append(f"    {out_nm} ?")
        cons.append(f"    [ {out_nm} <=> (!b_hi && {cur[k]}) ]")
        cons.append(f"    [ {out_nm} ]" if ((target >> k) & 1) else f"    [ !{out_nm} ]")

    if not masked:
        # Consistency probe for unmasked bvlshr: fix b = 1 -> unique a = 0x2468acf0
        cons += ["    [ b0 ]", "    [ !b1 ]", "    [ !b2 ]", "    [ !b3 ]", "    [ !b4 ]", "    [ !b_hi ]"]

    hdr = f"Ch23 §23.3.3 MK85 32-bit barrel shifter ({direction}, masked={masked})"
    return f"// {hdr}\nProblem\n" + "\n".join(decls + cons) + "\n"


# ---------------------------------------------------------------------------
# §23.3.4 MK85 Poor Man's MaxSMT (1.c popsicles assumptions + binsearch.c temporal)
# ---------------------------------------------------------------------------

def _maxsmt_popsicles_step(step_name: str, extra: list[str]) -> str:
    """Bit-by-bit assumption query from solvers/MK85/MaxSMT/main.tex lines 79-90."""
    lines = [
        "//# OPTIONS --minint=0 --maxint=31",
        f"// Ch23 §23.3.4 Poor Man's MaxSMT popsicles assumption step ({step_name})",
        "Problem",
        "    a -> integer",
        "    b -> integer",
        "    c -> integer",
        "    [ a >= 0 && a <= 8 ]",
        "    [ b >= 0 && b <= 4 ]",
        "    [ c >= 0 && c <= 2 ]",
        "    [ a + 2 * b + 3 * c = 8 ]",
        "    val -> integer = a + 3 * b + 5 * c",
        "    v0 ?",
        "    v1 ?",
        "    v2 ?",
        "    v3 ?",
        "    [ val = (if v0 then 1 else 0) + (if v1 then 2 else 0) + (if v2 then 4 else 0) + (if v3 then 8 else 0) ]",
    ]
    lines.extend(extra)
    return "\n".join(lines) + "\n"


def _binsearch_temporal(mode: str) -> str:
    """6-tick temporal Clafer model of solvers/MK85/MaxSMT/binsearch.c bit-by-bit safe-cracker search."""
    lines = [
        f"// Ch23 §23.3.4 Temporal 6-tick model of binsearch.c bit-by-bit binary search ({mode})",
        "final Target",
        "    final k0 ?",
        "    final k1 ?",
        "    final k2 ?",
        "    final k3 ?",
        "    final k4 ?",
    ]
    if mode == "consistency":
        # target = array[13] = 2722 -> index 13 = 0b01101
        for b in range(5):
            lines.append(f"    [ k{b} ]" if ((13 >> b) & 1) else f"    [ !k{b} ]")
    lines += [
        "xor step",
        "    initial s0 --> s1",  # before probing bit 4 (idx = 0)
        "    s1 --> s2",          # after probing bit 4 (16)
        "    s2 --> s3",          # after probing bit 3 (8)
        "    s3 --> s4",          # after probing bit 2 (4)
        "    s4 --> s5",          # after probing bit 1 (2)
        "    s5 --> s5",          # after probing bit 0 (1): final idx == Target.k!
        "final Idx",
        "    b0 ?",
        "    b1 ?",
        "    b2 ?",
        "    b3 ?",
        "    b4 ?",
        "// Because array[0..31] is strictly increasing, array[probe] <= array[Target] iff probe <= Target!",
        "// At step s_{4-bit} -> s_{5-bit}: probe sets bit `bit`; since lower bits are 0, probe <= Target iff Target.k_{bit} = 1!",
        "// Verify this directly using lexicographic bit comparison of probe vs Target!",
        "    [ step.s0 => (!b4 && !b3 && !b2 && !b1 && !b0) ]",
    ]
    # Exact bit-by-bit probe semantics:
    # At s0->s1 (bit 4): probe = (1, 0, 0, 0, 0). probe <= Target iff Target.k4!
    # At s1->s2 (bit 3): probe = (b4, 1, 0, 0, 0). probe <= Target iff (b4 < k4) || (b4 == k4 && k3)
    # Wait: writing the full lexicographic comparison probe <= Target directly proves the invariant rather than assuming b4 == k4!
    for step_idx, bit in enumerate((4, 3, 2, 1, 0)):
        # Construct probe_bits = [b4..b_{bit+1}, 1, 0..0]
        probe = [f"b{j}" if j > bit else ("1" if j == bit else "0") for j in range(5)]
        # Compute probe <= Target (5-bit unsigned <= from MSB 4 down to LSB 0)
        # eq_above_j means for all m > j, probe[m] == Target.k{m}
        # le = OR over j in 4..0 of (eq_above_j && !probe[j] && Target.k{j}) || all_eq
        terms = []
        eq_parts = []
        for j in (4, 3, 2, 1, 0):
            p = probe[j]
            t = f"Target.k{j}"
            # probe[j] < t
            if p == "0":
                lt_j = t
            elif p == "1":
                lt_j = None
            else:
                lt_j = f"(!{p} && {t})"
            if lt_j is not None:
                terms.append("(" + " && ".join(eq_parts + [lt_j]) + ")" if eq_parts else lt_j)
            # update eq_parts for j
            if p == "0":
                eq_parts.append(f"!{t}")
            elif p == "1":
                eq_parts.append(t)
            else:
                eq_parts.append(f"({p} <=> {t})")
        terms.append("(" + " && ".join(eq_parts) + ")")
        probe_le_target = "(" + " || ".join(terms) + ")"

        upd = []
        for j in range(5):
            if j == bit:
                upd.append(f"((X b{j}) <=> {probe_le_target})")
            else:
                upd.append(f"((X b{j}) <=> b{j})")
        lines.append(f"    [ step.s{step_idx} => (" + " && ".join(upd) + ") ]")
    # Hold at s5
    lines.append("    [ step.s5 => (" + " && ".join(f"((X b{j}) <=> b{j})" for j in range(5)) + ") ]")
    if mode == "equiv":
        diffs = " || ".join(f"!(Idx.b{j} <=> Target.k{j})" for j in range(5))
        lines.append(f"[ step.s5 => ({diffs}) ]")
    elif mode != "consistency":
        raise ValueError(mode)
    return "\n".join(lines) + "\n"


def build_all() -> dict[Path, str]:
    files: dict[Path, str] = {}

    def add(rel: str, text: str) -> None:
        files[ROOT / rel] = text

    # §23.1 POPCNT4.cnf
    add("popcnt4/popcnt4-cnf.cfr", _popcnt4_cnf())
    add("popcnt4/popcnt4-card.cfr", _popcnt4_card())
    add("popcnt4/popcnt4-equiv.cfr", _popcnt4_equiv())

    # §23.2 SAT_WL 8-bit factorization
    add("sat-wl/factor8-221.cfr", _factor8(221))
    add("sat-wl/factor8-210.cfr", _factor8(210))
    add("sat-wl/factor8-251-prime.cfr", _factor8(251))

    # §23.3.1 MK85 4-bit adder
    add("mk85/adder4-bvadd4.cfr", _mk85_adder4("bvadd4"))
    add("mk85/adder4-equiv.cfr", _mk85_adder4("equiv"))
    add("mk85/adder4-modular.cfr", _mk85_adder4("modular"))

    # §23.3.2 MK85 GCD optimization
    add("mk85/gcd-feasible.cfr", _mk85_gcd("feasible"))
    add("mk85/gcd-optimize.cfr", _mk85_gcd("optimize"))
    add("mk85/gcd-above-21-unsat.cfr", _mk85_gcd("above-21-unsat"))

    # §23.3.3 MK85 Barrel Shifter
    add("mk85/shifter-shl-masked.cfr", _mk85_barrel_shifter("shl", masked=True))
    add("mk85/shifter-shr-consistency.cfr", _mk85_barrel_shifter("shr", masked=False))
    add("mk85/shifter-shr-prose-unsat.cfr", _mk85_barrel_shifter("shr", masked=True))

    # §23.3.4 MK85 Poor Man's MaxSMT & binsearch.c
    add("mk85/maxsmt-step-b3.cfr", _maxsmt_popsicles_step("idx=3 trying true", ["    [ v3 ]"]))
    add("mk85/maxsmt-step-b2.cfr", _maxsmt_popsicles_step("idx=2 trying true", ["    [ v3 && v2 ]"]))
    add("mk85/maxsmt-step-b1-unsat.cfr", _maxsmt_popsicles_step("idx=1 trying true (UNSAT)", ["    [ v3 && v2 && v1 ]"]))
    add("mk85/maxsmt-step-b0-final.cfr", _maxsmt_popsicles_step("idx=0 trying true (val=13)", ["    [ v3 && v2 && !v1 && v0 ]"]))
    add("mk85/binsearch-temporal-consistency.cfr", _binsearch_temporal("consistency"))
    add("mk85/binsearch-temporal-equiv.cfr", _binsearch_temporal("equiv"))

    return files


def main() -> None:
    files = build_all()
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f"Generated {len(files)} Toy Solvers Clafer models under {ROOT}")


if __name__ == "__main__":
    main()
