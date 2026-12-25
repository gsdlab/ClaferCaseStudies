"""Generate Clafer models for SSBE problem.3.16.leading32 (32-bit LZCNT saturation + 0x4badf0d lookup)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from proofs.generate import BitCircuit, _named_word

LZCNT32_TABLE = [
    -1, 31,  8, 30, -1,  7, -1, -1, 29, -1, 26,  6, -1, -1,  2, -1,
    -1, 28, -1, -1, -1, 19, 25, -1,  5, -1, 17, -1, 23, 14,  1, -1,
     9, -1, -1, -1, 27, -1,  3, -1, -1, -1, 20, -1, 18, 24, 15, 10,
    -1, -1,  4, -1, 21, -1, 16, 11, -1, 22, -1, 12, 13, -1,  0, -1,
]
LZCNT32_MAGIC = 0x04BADF0D


def _saturate32(bc: BitCircuit, x):
    cur = list(x)
    for shift in (1, 2, 4, 8, 16):
        cur = bc.bv_or(cur, bc.bv_lshr_const(cur, shift))
    return cur


def _prefix_or32(bc: BitCircuit, x):
    """Reference spec: bit i is 1 iff any bit j >= i of x is 1."""
    out = [None] * 32
    acc = "0"
    for i in range(31, -1, -1):
        acc = bc.b_or(acc, x[i])
        out[i] = acc
    return out


def models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. Full 32-bit saturation equivalence over all 2^32 inputs:
    #    (x |= x>>1; x |= x>>2; x |= x>>4; x |= x>>8; x |= x>>16) == prefix_or(x)
    for variant, fixed_x in (("consistency", 0x00012345), ("equiv", None)):
        bc = BitCircuit()
        x = bc.new_word(32, "x")
        sat = _saturate32(bc, x)
        spec = _prefix_or32(bc, x)
        if fixed_x is not None:
            bc.fix_word(x, fixed_x)
            _named_word(bc, sat, "sat")
            bc.assert_eq_words(sat, spec)
            hdr = "// SSBE 3.16 (leading32): 32-bit shift-OR saturation consistency at x=0x00012345."
        else:
            bc.assert_neq_words(sat, spec)
            hdr = "// SSBE 3.16 (leading32): 5-step shift-OR saturation != prefix-OR spec over all 2^32 inputs (UNSAT)."
        out[f"leading32-sat-{variant}.cfr"] = bc.render(hdr, root_name="Problem")

    # 2. Exact 33-class (clz = 0..31 plus zero sentinel -1) bitwise multiplication by 0x04BADF0D
    #    and 64-entry lookup table verification!
    #    Because saturation maps every 32-bit word to one of the 33 values {0, 2^1-1, ..., 2^32-1},
    #    we encode the 6-bit index `idx = ((sat * 0x04BADF0D) & 0xFFFFFFFF) >> 26` directly from
    #    an arbitrary saturated word (monotone bit vector: s[i] => s[i-1]) and verify table v[idx] == clz!
    for variant, fixed_clz in (
        ("consistency-zero", 32),
        ("consistency-15", 15),
        ("consistency-0", 0),
        ("equiv", None),
    ):
        bc = BitCircuit()
        # Monotone saturated word s[0..31]: s[i+1] => s[i]
        s = bc.new_word(32, "s")
        for i in range(31):
            bc.constraints.append(f"{bc.expr(s[i+1])} => {bc.expr(s[i])}")
        prod = bc.bv_mul_const(s, LZCNT32_MAGIC)
        idx = prod[26:32]  # 6-bit index (x >> 26)

        # Match idx against each of the 33 classes:
        # class k in 0..31: clz = k iff s[31-k] = 1 and (k == 0 or s[32-k] = 0)
        # class 32 (x == 0): s[0] = 0 -> expected idx = 0 (v[0] = -1)
        class_ok = "0"
        for clz in range(32):
            msb_idx = 31 - clz
            if clz == 0:
                is_cls = s[31]
            else:
                is_cls = bc.b_and(s[msb_idx], bc.neg(s[msb_idx + 1]))
            # Expected index whose LZCNT32_TABLE entry equals clz
            valid_indices = [i for i, tv in enumerate(LZCNT32_TABLE) if tv == clz]
            assert len(valid_indices) == 1
            exp_bits = bc.const_word(valid_indices[0], 6)
            eq_idx = "1"
            for bi, ei in zip(idx, exp_bits):
                eq_idx = bc.b_and(eq_idx, bc.neg(bc.b_xor(bi, ei)))
            class_ok = bc.b_or(class_ok, bc.b_and(is_cls, eq_idx))

        # Zero class: !s[0] -> idx must hit a -1 entry (specifically idx == 0)
        is_zero = bc.neg(s[0])
        eq_zero = "1"
        for bi in idx:
            eq_zero = bc.b_and(eq_zero, bc.neg(bi))
        class_ok = bc.b_or(class_ok, bc.b_and(is_zero, eq_zero))

        if fixed_clz is not None:
            sat_val = 0 if fixed_clz == 32 else ((1 << (32 - fixed_clz)) - 1)
            bc.fix_word(s, sat_val)
            _named_word(bc, idx, "idx")
            bc.constraints.append(bc.expr(class_ok))
            hdr = f"// SSBE 3.16 (leading32): multiply-and-table consistency for {variant}."
        else:
            _named_word(bc, idx, "idx")
            bc.constraints.append(bc.expr(bc.neg(class_ok)))
            hdr = (
                "// SSBE 3.16 (leading32): prove for every monotone saturated 32-bit word (all 33 classes)\n"
                "// that v[((s * 0x04BADF0D) >> 26)] equals clz(x) (and -1 for x=0) (UNSAT)."
            )
        out[f"leading32-lookup-{variant}.cfr"] = bc.render(hdr, root_name="Problem")

    return out


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 3 §3.16 leading32 Clafer files.")


if __name__ == "__main__":
    main()
