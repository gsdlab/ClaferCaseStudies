"""Generate faithful Clafer models for LZSS decompressor memory errors (SSBE 18.6)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def memory_errors_model() -> str:
    # Exact model of decompress_lzss(plain[23], input[srclen], srclen) for srclen in {15, 16}.
    # In 15 or 16 input bytes:
    # - Block 0 consumes 1 flag byte + 8 tokens (each 1 or 2 bytes -> >= 9 bytes total).
    # - Block 1 starts at srcPos in 9..16; if srcPos < srclen, consumes 1 flag byte + at most 6 tokens.
    # Thus 14 token slots (8 in block 0, 6 in block 1) exhaust 100% of all 15- and 16-byte inputs!
    #
    # Memory faults modeled faithfully from klee_lzss1.c / klee_lzss2.c:
    # - line 36: *dst++ = c inside literal branch when dst >= 23 (line36LiteralOOB)
    # - line 46: *dst++ = c inside copy loop when dst + length > 23 (line46CopyOOB)
    # - line 45: text_buf[(offset + k) & 4095] reads uninitialized text_buf[4078..4095]
    #            when dst < 18 and some k in 0..length-1 has (offset + k) & 4095 >= 4078 + dst + k
    #            (uninitRingRead; note: once dst >= 18, all 4096 ring-buffer slots are initialized).
    lines = [
        "//# OPTIONS --minint=0 --maxint=4120",
        "// SSBE 18.6 (KLEE/klee_lzss1.c & klee_lzss2.c): Faithful memory-error model",
        "// of decompress_lzss(plain[23], input[srclen], srclen) for srclen in {15, 16}.",
        "// Tracks exact input bytes, 14 token slots across 2 flag blocks (complete for <=16 bytes),",
        "// output pointer dstPos, and the FIRST memory fault: line 36 literal OOB, line 46 copy OOB,",
        "// or line 45 uninitialized text_buf[4078..4095] read.",
        "",
        "abstract InputByte",
        "  idx -> integer",
        "  val -> integer",
        "    [ this >= 0 && this <= 255 ]",
        "",
        "abstract TokenSlot",
        "  srcBefore -> integer",
        "    [ this >= 0 && this <= 16 ]",
        "  dstBefore -> integer",
        "    [ this >= 0 && this <= 300 ]",
        "  faultBefore -> integer",
        "    // 0=none, 1=line36LiteralOOB, 2=line46CopyOOB, 3=uninitRingRead",
        "    [ this >= 0 && this <= 3 ]",
        "  flagBit ?  // 1=literal, 0=copy",
        "  srcAfter -> integer",
        "    [ this >= 0 && this <= 16 ]",
        "  dstAfter -> integer",
        "    [ this >= 0 && this <= 300 ]",
        "  faultAfter -> integer",
        "    [ this >= 0 && this <= 3 ]",
        "  // Active only when enough input bytes remain and block is active",
        "  xor action",
        "    stopped",
        "      [ srcAfter = srcBefore && dstAfter = dstBefore && faultAfter = faultBefore ]",
        "    literal",
        "      [ flagBit ]",
        "      [ srcAfter = srcBefore + 1 && dstAfter = dstBefore + 1 ]",
        "      [ faultAfter = (if faultBefore != 0 then faultBefore else (if dstBefore >= 23 then 1 else 0)) ]",
        "    copy",
        "      [ no flagBit ]",
        "      byteI -> InputByte",
        "        [ this.idx = srcBefore ]",
        "      byteJ -> InputByte",
        "        [ this.idx = srcBefore + 1 ]",
        "      offset -> integer",
        "        [ this = byteI.val + ((byteJ.val / 16) * 256) ]",
        "      copyLen -> integer",
        "        [ this = (byteJ.val % 16) + 3 ]",
        "      // Check if ANY step k in 0..copyLen-1 hits uninitialized text_buf[4078+dstBefore+k .. 4095]",
        "      // Since dstBefore + k < 18 implies 4078 + dstBefore + k <= 4095, and offset + k increments by 1",
        "      // while 4078 + dstBefore + k ALSO increments by 1, the inequality",
        "      //   ((offset + k) % 4096) >= 4078 + dstBefore + k  (with dstBefore + k < 18)",
        "      // simplifies! Specifically, for k = 0: offset >= 4078 + dstBefore (and dstBefore < 18).",
        "      // Wait: if offset < 4078 + dstBefore, can (offset + k) % 4096 ever overtake 4078 + dstBefore + k?",
        "      // NO! Both increase by +1 per step k, and wrap mod 4096 drops (offset+k)%4096 to 0 < 4078!",
        "      // So uninit happens at SOME k in 0..copyLen-1 IFF it ALREADY happens at k = 0:",
        "      //   dstBefore < 18 && offset >= 4078 + dstBefore !",
        "      hitsUninit ?",
        "      [ hitsUninit <=> (dstBefore < 18 && offset >= 4078 + dstBefore) ]",
        "      hitsCopyOOB ?",
        "      [ hitsCopyOOB <=> (dstBefore + copyLen > 23) ]",
        "      [ srcAfter = srcBefore + 2 && dstAfter = dstBefore + copyLen ]",
        "      // Within a copy step, line 45 (ring read) executes before line 46 (dst write) at k=0;",
        "      // moreover uninit can only happen when dstBefore < 18 (so k=0 is in-bounds for dst < 23).",
        "      [ faultAfter = (if faultBefore != 0 then faultBefore",
        "          else (if hitsUninit then 3 else (if hitsCopyOOB then 2 else 0))) ]",
        "",
        "abstract LZSSRun",
        "  srclen -> integer",
        "    [ this = 15 || this = 16 ]",
    ]
    for i in range(16):
        lines += [f"  b{i} : InputByte", f"    [ idx = {i} ]"]
    lines += [
        "  // Block 0 flag byte is always b0 (since srclen >= 15 >= 1).",
        "  // Bits 0..7 of b0.val determine flagBit of s0..s7.",
    ]
    for k in range(8):
        div = 1 << k
        lines += [
            f"  s{k} : TokenSlot",
            f"    [ flagBit <=> ((b0.val / {div}) % 2 = 1) ]",
        ]
        if k == 0:
            lines += ["    [ srcBefore = 1 && dstBefore = 0 && faultBefore = 0 ]"]
        else:
            lines += [
                f"    [ srcBefore = s{k-1}.srcAfter && dstBefore = s{k-1}.dstAfter && faultBefore = s{k-1}.faultAfter ]",
            ]
        lines += [
            "    [ action.stopped <=> ("
            + ("" if k == 0 else f"s{k-1}.action.stopped || ")
            + "(flagBit && srcBefore >= srclen) || (no flagBit && srcBefore + 1 >= srclen)) ]",
        ]

    lines += [
        "  // Block 1 starts if block 0 finished without stopping and s7.srcAfter < srclen.",
        "  blk1Active ?",
        "  [ blk1Active <=> (!s7.action.stopped && s7.srcAfter < srclen) ]",
        "  blk1Flag -> InputByte ?",
        "    [ this.idx = s7.srcAfter ]",
        "  [ blk1Flag <=> blk1Active ]",
        "  blk1FlagVal -> integer",
        "    [ this >= 0 && this <= 255 ]",
        "  [ all f : blk1Flag | blk1FlagVal = f.val ]",
        "  [ no blk1Flag => blk1FlagVal = 0 ]",
    ]
    for k in range(6):
        idx = 8 + k
        div = 1 << k
        lines += [
            f"  s{idx} : TokenSlot",
            f"    [ flagBit <=> ((blk1FlagVal / {div}) % 2 = 1) ]",
        ]
        if k == 0:
            lines += [
                "    [ srcBefore = (if blk1Active then s7.srcAfter + 1 else s7.srcAfter) ]",
                "    [ dstBefore = s7.dstAfter && faultBefore = s7.faultAfter ]",
                "    [ action.stopped <=> (!blk1Active || (flagBit && srcBefore >= srclen) || (no flagBit && srcBefore + 1 >= srclen)) ]",
            ]
        else:
            lines += [
                f"    [ srcBefore = s{idx-1}.srcAfter && dstBefore = s{idx-1}.dstAfter && faultBefore = s{idx-1}.faultAfter ]",
                f"    [ action.stopped <=> (s{idx-1}.action.stopped || (flagBit && srcBefore >= srclen) || (no flagBit && srcBefore + 1 >= srclen)) ]",
            ]

    lines += [
        "  finalDst -> integer",
        "    [ this = s13.dstAfter ]",
        "  firstFault -> integer",
        "    [ this = s13.faultAfter ]",
        "",
        "run : LZSSRun",
    ]
    return "\n".join(lines) + "\n"


SCENARIOS: dict[str, str] = {
    "fault-line36-15.cfr": (
        "//# OPTIONS --import=memory-errors.cfr\n"
        "// klee_lzss1.c (srclen=15): first fault is line 36 literal OOB (*dst++ = c at dst=23).\n"
        "[ run.srclen = 15 && run.firstFault = 1 ]\n"
    ),
    "fault-line46-15.cfr": (
        "//# OPTIONS --import=memory-errors.cfr\n"
        "// klee_lzss1.c (srclen=15): first fault is line 46 copy OOB (*dst++ = c at dst=23).\n"
        "[ run.srclen = 15 && run.firstFault = 2 ]\n"
    ),
    "fault-uninit-15.cfr": (
        "//# OPTIONS --import=memory-errors.cfr\n"
        "// klee_lzss1.c (srclen=15): first fault is line 45 uninitialized text_buf[4078..4095] read.\n"
        "[ run.srclen = 15 && run.firstFault = 3 ]\n"
    ),
    "fault-line36-16-u.cfr": (
        "//# OPTIONS --import=memory-errors.cfr\n"
        "// klee_lzss2.c (srclen=16, input[11]=='u'): first fault is line 36 literal OOB.\n"
        "[ run.srclen = 16 && run.b11.val = 117 && run.firstFault = 1 ]\n"
    ),
    "fault-line46-16-u.cfr": (
        "//# OPTIONS --import=memory-errors.cfr\n"
        "// klee_lzss2.c (srclen=16, input[11]=='u'): first fault is line 46 copy OOB.\n"
        "[ run.srclen = 16 && run.b11.val = 117 && run.firstFault = 2 ]\n"
    ),
    "fault-literals-only-unsat.cfr": (
        "//# OPTIONS --import=memory-errors.cfr\n"
        "// Negative check: all-literal 15-byte stream emits at most 13 bytes (<23), so no fault is possible.\n"
        "[ run.srclen = 15 && run.b0.val = 255 && run.blk1FlagVal = 255 && run.firstFault != 0 ]\n"
    ),
}


def generated() -> dict[str, str]:
    out = {"memory-errors.cfr": memory_errors_model()}
    out.update(SCENARIOS)
    return out


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} LZSS memory-error files in {ROOT}")
