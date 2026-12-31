"""Generate native bv64 Clafer models for SSBE 19.2.7 (crypto/hash/1.py..5.py).

Models the exact 64-bit hash function from crypto/hash/1.py..5.py directly using
native Clafer fixed-width bitvectors (bv64, rotl, rotr, wrapping *, +, %, ^, &):
  i1   = inp * C1
  i2   = rotr(i1, i1 & 0xF)
  i3   = i2 ^ C2
  i4   = rotl(i3, i3 & 0xF)
  i5   = i4 + C3
  outp = rotl(i5, i5 % 60)
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

C1 = 0x5D7E0D1F2E0F1F84
C2 = 0x388D76AEE8CB1500
C3 = 0xD2E9EE7E83C4285B
TARGET_OUT = 10816636949158156260  # 0x961C69FF0AEFD7E4


def _base_hash_model() -> str:
    return (
        "// SSBE 19.2.7 (crypto/hash/1.py..5.py): 64-bit hash function in native bv64.\n"
        "hash\n"
        "  inp -> bv64\n"
        f"  i1 -> bv64 = inp * 0x{C1:016X}\n"
        "  i2 -> bv64 = rotr(i1, i1 & 0xF)\n"
        f"  i3 -> bv64 = i2 ^ 0x{C2:016X}\n"
        "  i4 -> bv64 = rotl(i3, i3 & 0xF)\n"
        f"  i5 -> bv64 = i4 + 0x{C3:016X}\n"
        "  outp -> bv64 = rotl(i5, i5 % 60)\n"
    )


def generated() -> dict[str, str]:
    return {
        "simple-hash.cfr": _base_hash_model(),
        "hash-preimage-all16.cfr": (
            "//# OPTIONS --import=simple-hash.cfr\n"
            "// crypto/hash/1.py..3.py: Enumerate ALL 16 preimages of 10816636949158156260 (incl. 1234567890).\n"
            f"[ hash.outp = 0x{TARGET_OUT:016X} ]\n"
        ),
        "hash-low32-fixed.cfr": (
            "//# OPTIONS --import=simple-hash.cfr\n"
            "// crypto/hash/4.py: Find an input/output pair with equal lower 32 bits.\n"
            "[ extract(hash.outp, 31, 0) = extract(hash.inp, 31, 0) ]\n"
        ),
        "hash-low32-1234.cfr": (
            "//# OPTIONS --import=simple-hash.cfr\n"
            "// crypto/hash/5.py: Find an input/output pair with equal lower 32 bits ending in 0x1234.\n"
            "[ extract(hash.outp, 31, 0) = extract(hash.inp, 31, 0) ]\n"
            "[ extract(hash.outp, 15, 0) = 0x1234 ]\n"
        ),
    }


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} native bv64 simple-hash files in {ROOT}")
