"""Independent oracles, strict decoders, and workload checker for Chapter 5 (Verification)."""
from __future__ import annotations

from pathlib import Path
from harness.common import bv_val, named, require

INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1
MOD32 = 1 << 32
MASK32 = MOD32 - 1
MASK64 = (1 << 64) - 1


# ---------------------------------------------------------------------------
# Independent reference semantics
# ---------------------------------------------------------------------------

def to_signed32(x: int) -> int:
    x &= MASK32
    return x - MOD32 if x >= (1 << 31) else x


def to_signed64(x: int) -> int:
    x &= MASK64
    return x - (1 << 64) if x >= (1 << 63) else x


def trunc_div2(x: int) -> int:
    return int(x / 2) if x >= 0 else -((-x) // 2)


def dietz_mean32(a: int, b: int) -> int:
    au, bu = a & MASK32, b & MASK32
    xor_s = to_signed32(au ^ bu)
    return to_signed32((xor_s >> 1) + to_signed32(au & bu))


def popcount64a(x: int) -> int:
    x &= MASK64
    for sh, m in (
        (1, 0x5555555555555555),
        (2, 0x3333333333333333),
        (4, 0x0F0F0F0F0F0F0F0F),
        (8, 0x00FF00FF00FF00FF),
        (16, 0x0000FFFF0000FFFF),
        (32, 0x00000000FFFFFFFF),
    ):
        x = ((x & m) + ((x >> sh) & m)) & MASK64
    return x


def popcount64b(x: int) -> int:
    x &= MASK64
    x = (x - ((x >> 1) & 0x5555555555555555)) & MASK64
    x = ((x & 0x3333333333333333) + ((x >> 2) & 0x3333333333333333)) & MASK64
    x = ((x + (x >> 4)) & 0x0F0F0F0F0F0F0F0F) & MASK64
    x = (x + (x >> 8)) & MASK64
    x = (x + (x >> 16)) & MASK64
    x = (x + (x >> 32)) & MASK64
    return x & 0x7F


def popcount64c(x: int) -> int:
    x &= MASK64
    x = (x - ((x >> 1) & 0x5555555555555555)) & MASK64
    x = ((x & 0x3333333333333333) + ((x >> 2) & 0x3333333333333333)) & MASK64
    x = ((x + (x >> 4)) & 0x0F0F0F0F0F0F0F0F) & MASK64
    return ((x * 0x0101010101010101) & MASK64) >> 56


def popcount64_table(x: int) -> int:
    tbl = [bin(v).count("1") for v in range(16)]
    x &= MASK64
    return sum(tbl[(x >> (4 * i)) & 0xF] for i in range(16))


def hakmem169_32(x: int) -> int:
    x &= MASK32
    x = (x - ((x >> 1) & 0o33333333333) - ((x >> 2) & 0o11111111111)) & MASK32
    x = ((x + (x >> 3)) & 0o30707070707) & MASK32
    return x % 63


def search_brute(s: str, pat: str) -> int:
    idx = s.find(pat)
    return len(s) if idx < 0 else idx


def search_ok_dfa(s: str) -> int:
    if len(s) < 2:
        return len(s)
    seen_o = False
    for i, ch in enumerate(s):
        if ch == "o":
            seen_o = True
        elif seen_o and ch == "k":
            return i - 1
        else:
            seen_o = False
    return len(s)


def search_eel_dfa(s: str, fixed: bool) -> int:
    if len(s) < 3:
        return len(s)
    seen = 0
    for i, ch in enumerate(s):
        if seen == 0 and ch == "e":
            seen = 1
        elif seen == 1 and ch == "e":
            seen = 2
        elif seen == 2 and ch == "l":
            return i - 2
        elif fixed and seen == 2 and ch == "e":
            seen = 2
        else:
            seen = 0
    return len(s)


def search_cocos_dfa(s: str, stage: str) -> int:
    if len(s) < 5:
        return len(s)
    seen = 0
    for i, ch in enumerate(s):
        if seen == 0 and ch == "c":
            seen = 1
        elif seen == 1 and ch == "o":
            seen = 2
        elif stage in ("fix1", "fix2", "fixed") and seen == 1 and ch != "o":
            seen = 1 if ch == "c" else 0
        elif seen == 2 and ch == "c":
            seen = 3
        elif seen == 3 and ch == "o":
            seen = 4
        elif stage == "fixed" and seen == 3 and ch != "o":
            seen = 1 if ch == "c" else 0
        elif seen == 4 and ch == "s":
            return i - 4
        elif stage in ("fix2", "fixed") and seen == 4 and ch != "s":
            seen = 3 if ch == "c" else 0
        else:
            seen = 0
    return len(s)


def search_cat_brute(s: str) -> tuple[int, int]:
    reads = 0
    n = len(s)
    if n < 3:
        return n, 0
    for i in range(n - 2):
        reads += 1
        if s[i] != "c":
            continue
        reads += 1
        if s[i + 1] != "a":
            continue
        reads += 1
        if s[i + 2] != "t":
            continue
        return i, reads
    return n, reads


def search_cat_bm(s: str, version: str) -> tuple[int, int]:
    n = len(s)
    if n < 3:
        return n, 0
    reads = 0
    i = 0
    while i < n - 2:
        skip = 1
        reads += 1
        c3 = s[i + 2]
        if c3 == "t":
            reads += 1
            c2 = s[i + 1]
            if c2 == "a":
                reads += 1
                c1 = s[i]
                if c1 == "c":
                    return i, reads
                elif c1 not in ("c", "a", "t"):
                    skip = 3
            elif c2 not in ("c", "a", "t"):
                skip = 3
        else:
            if c3 not in ("c", "a", "t"):
                skip = 3
            if version in ("v2", "buggy-skip-a") and c3 == "c":
                skip = 2
            if version == "buggy-skip-a" and c3 == "a":
                skip = 2
        i += skip
    return n, reads


# ---------------------------------------------------------------------------
# Strict Decoders (matching Clafer JSON: {"elements": [{"ident": ..., "value": ..., "elements": [...]}]})
# ---------------------------------------------------------------------------

def _prob_elems(inst: dict) -> dict:
    roots = named(inst.get("elements", []))
    require("Problem" in roots, "Missing Problem root")
    return named(roots["Problem"].get("elements", []))


def _int_val(elems: dict, name: str) -> int:
    require(name in elems, f"Missing integer child {name}")
    node = elems[name]
    require(type(node.get("value")) is int and not node.get("elements"), f"Invalid integer child {name}")
    return node["value"]


def _bits_from_elems(elems: dict, prefix: str, width: int) -> int:
    val = 0
    for i in range(width):
        k = f"{prefix}{i}"
        if k in elems:
            require("value" not in elems[k] and not elems[k].get("elements"), f"Bit {k} must be plain presence")
            val |= 1 << i
    return val


def _decode_string(elems: dict, length: int, alphabet: tuple[str, ...]) -> str:
    out = []
    for i in range(length):
        require(f"s{i}" in elems, f"Missing character slot s{i}")
        sub = named(elems[f"s{i}"].get("elements", []))
        require(len(sub) == 1, f"Expected single char choice at s{i}")
        nm = next(iter(sub))
        require(nm in alphabet or nm == "other", f"Unexpected symbol {nm} at s{i}")
        out.append("_" if nm == "other" else nm)
    return "".join(out)


def _signed_int_or_bv(elems: dict, name: str, width: int) -> int:
    require(name in elems, f"Missing child {name}")
    val = elems[name].get("value")
    if isinstance(val, dict) and val.get("type") == "bv":
        u = bv_val(elems, name, width)
        return to_signed32(u) if width == 32 else to_signed64(u)
    return _int_val(elems, name)


def decode_add_overflow(inst: dict) -> tuple[int, int, int, int]:
    elems = _prob_elems(inst)
    a = _signed_int_or_bv(elems, "a32", 32)
    b = _signed_int_or_bv(elems, "b32", 32)
    out32 = _signed_int_or_bv(elems, "out32", 32)
    out64 = _signed_int_or_bv(elems, "out64", 64)
    require(INT32_MIN <= a <= INT32_MAX and INT32_MIN <= b <= INT32_MAX, "Signed 32-bit input out of range")
    require(out64 == a + b and out32 == to_signed32(a + b), "Decoded 32/64-bit addition mismatch")
    return a, b, out32, out64


def decode_mean_overflow(inst: dict) -> tuple[int, int, int, int]:
    elems = _prob_elems(inst)
    a = _signed_int_or_bv(elems, "a32", 32)
    b = _signed_int_or_bv(elems, "b32", 32)
    out32 = _signed_int_or_bv(elems, "out32", 32)
    out64 = _signed_int_or_bv(elems, "out64", 64)
    require(INT32_MIN <= a <= INT32_MAX and INT32_MIN <= b <= INT32_MAX, "Signed 32-bit input out of range")
    require(out32 == trunc_div2(to_signed32(a + b)), "Decoded 32-bit mean mismatch")
    require(out64 == trunc_div2(a + b), "Decoded 64-bit mean mismatch")
    return a, b, out32, out64


def decode_dietz(inst: dict) -> tuple[int, int, int, int, int]:
    elems = _prob_elems(inst)
    a = to_signed32(bv_val(elems, "a", 32))
    b = to_signed32(bv_val(elems, "b", 32))
    d = to_signed32(bv_val(elems, "d", 32))
    fl = to_signed32(bv_val(elems, "fl", 32))
    tr = to_signed32(bv_val(elems, "tr", 32))
    require(d == dietz_mean32(a, b), "Decoded Dietz mean disagrees with independent oracle")
    require(fl == (a + b) // 2, "Decoded exact floor mean disagrees with oracle")
    require(tr == trunc_div2(a + b), "Decoded exact truncating mean disagrees with oracle")
    return a, b, d, fl, tr


def decode_chunks(inst: dict) -> tuple[int, int, int]:
    elems = _prob_elems(inst)
    a = _signed_int_or_bv(elems, "a32", 32)
    out32 = _signed_int_or_bv(elems, "out32", 32)
    out64 = _signed_int_or_bv(elems, "out64", 64)
    require(INT32_MIN <= a <= INT32_MAX, "a32 out of range")
    require(out64 == a * 1024 and out32 == to_signed32(a * 1024), "Decoded chunks product mismatch")
    return a, out32, out64


def decode_abs_z3(inst: dict) -> tuple[int, int, int]:
    elems = _prob_elems(inst)
    a = _signed_int_or_bv(elems, "a32", 32)
    out32 = _signed_int_or_bv(elems, "out32", 32)
    out64 = _signed_int_or_bv(elems, "out64", 64)
    require(INT32_MIN <= a <= INT32_MAX, "a32 out of range")
    require(out64 == abs(a) and out32 == to_signed32(abs(a)), "Decoded abs mismatch")
    return a, out32, out64


def decode_abs_bits(inst: dict) -> tuple[int, int]:
    elems = _prob_elems(inst)
    a = to_signed32(bv_val(elems, "a", 32))
    o = to_signed32(bv_val(elems, "o", 32))
    require(o == to_signed32(abs(a)), "Decoded bitwise abs mismatch")
    return a, o


def decode_popcount64_ab(inst: dict) -> tuple[int, int, int]:
    elems = _prob_elems(inst)
    x = bv_val(elems, "x", 64)
    out_a = bv_val(elems, "outA", 64)
    out_b = bv_val(elems, "outB", 64)
    require(out_a == popcount64a(x), "Decoded popcount64a disagrees with oracle")
    return x, out_a, out_b


def decode_popcount64_bc(inst: dict, mutated: bool = False) -> tuple[int, int, int]:
    elems = _prob_elems(inst)
    x = bv_val(elems, "x", 64)
    out_b = bv_val(elems, "outB", 64)
    out_c = bv_val(elems, "outC", 64)
    require(out_b == popcount64b(x), "Decoded popcount64b disagrees with oracle")
    return x, out_b, out_c


def decode_popcount64_at(inst: dict) -> tuple[int, int, int]:
    elems = _prob_elems(inst)
    x = bv_val(elems, "x", 64)
    out_a = bv_val(elems, "outA", 64)
    out_t = bv_val(elems, "outT", 64)
    require(out_a == popcount64a(x), "Decoded popcount64a disagrees with oracle")
    return x, out_a, out_t


def decode_popcount16(inst: dict) -> tuple[int, int, int]:
    elems = _prob_elems(inst)
    x = bv_val(elems, "x", 16)
    naive = bv_val(elems, "naive", 16)
    fast = bv_val(elems, "fast", 16)
    require(naive == bin(x).count("1"), "Decoded 16-bit naive popcount mismatch")
    return x, naive, fast


def decode_kernighan_8(inst: dict) -> tuple[int, int, int, bool]:
    elems = _prob_elems(inst)
    x = bv_val(elems, "x_0", 8)
    naive = bv_val(elems, "naive", 8)
    fast = bv_val(elems, "fast", 8)
    fin_nz = "finalNonZero" in elems
    require(naive == bin(x).count("1"), "Decoded 8-bit Kernighan naive mismatch")
    return x, naive, fast, fin_nz


def decode_kernighan_temporal(trace: dict) -> tuple[int, int]:
    states = trace.get("states", [])
    require(bool(states), "Empty Kernighan temporal trace")
    r0 = named(states[0].get("elements", []))
    init_elems = named(r0["Init"].get("elements", []))
    x0 = bv_val(init_elems, "x0", 8)
    pop = bv_val(init_elems, "pop", 8)
    require(pop == bin(x0).count("1"), "Temporal Init.pop disagrees with Init.x0")
    cur_x = x0
    cur_c = 0
    for idx, st in enumerate(states):
        roots = named(st.get("elements", []))
        reg_elems = named(roots["Reg"].get("elements", []))
        rx = bv_val(reg_elems, "x", 8)
        cval = bv_val(reg_elems, "c", 8)
        require(rx == cur_x and cval == cur_c, f"Kernighan step mismatch at tick {idx}: got ({rx},{cval}) expected ({cur_x},{cur_c})")
        if cur_x != 0:
            cur_x = cur_x & (cur_x - 1)
            cur_c += 1
    return x0, cur_c


def decode_kmp(inst: dict, length: int, alphabet: tuple[str, ...], pat: str) -> tuple[str, int, int]:
    elems = _prob_elems(inst)
    s = _decode_string(elems, length, alphabet)
    br = _int_val(elems, "bruteRet")
    df = _int_val(elems, "dfaRet")
    require(br == search_brute(s, pat), f"Decoded bruteRet={br} disagrees with oracle on {s!r}")
    return s, br, df


def decode_kmp_temporal(trace: dict, stage: str) -> str:
    states = trace.get("states", [])
    require(bool(states), "Empty KMP temporal trace")
    chars = []
    brute_found = False
    dfa_state = 0
    dfa_found = False
    for idx, st in enumerate(states):
        roots = named(st.get("elements", []))
        ch_sub = named(roots["ch"].get("elements", []))
        require(len(ch_sub) == 1, f"Expected single ch at tick {idx}")
        sym = next(iter(ch_sub))
        ch = "_" if sym == "other" else sym
        br_sub = named(roots["brute"].get("elements", []))
        df_sub = named(roots["dfa"].get("elements", []))
        require(("found" in br_sub) == brute_found, f"Brute latch mismatch at tick {idx}")
        expected_dfa = "found" if dfa_found else f"s{dfa_state}"
        require(set(df_sub) == {expected_dfa}, f"DFA state mismatch at tick {idx}: expected {expected_dfa}, got {set(df_sub)}")
        chars.append(ch)
        if not brute_found and len(chars) >= 5 and "".join(chars[-5:]) == "cocos":
            brute_found = True
        if not dfa_found:
            if dfa_state == 0 and ch == "c":
                dfa_state = 1
            elif dfa_state == 1 and ch == "o":
                dfa_state = 2
            elif stage == "fixed" and dfa_state == 1 and ch == "c":
                dfa_state = 1
            elif dfa_state == 2 and ch == "c":
                dfa_state = 3
            elif dfa_state == 3 and ch == "o":
                dfa_state = 4
            elif stage == "fixed" and dfa_state == 3 and ch == "c":
                dfa_state = 1
            elif dfa_state == 4 and ch == "s":
                dfa_found = True
            elif stage == "fixed" and dfa_state == 4 and ch == "c":
                dfa_state = 3
            else:
                dfa_state = 0
    return "".join(chars)


def decode_bm_cat(inst: dict, length: int, version: str) -> tuple[str, int, int, int, int]:
    elems = _prob_elems(inst)
    s = _decode_string(elems, length, ("c", "a", "t"))
    br_ret = _int_val(elems, "bruteRet")
    br_reads = _int_val(elems, "bruteReads")
    bm_ret = _int_val(elems, "bmRet")
    bm_reads = _int_val(elems, "bmReads")
    exp_br, exp_br_r = search_cat_brute(s)
    exp_bm, exp_bm_r = search_cat_bm(s, version)
    require(br_ret == exp_br and br_reads == exp_br_r, f"Brute mismatch on {s!r}: got {(br_ret, br_reads)} expected {(exp_br, exp_br_r)}")
    require(bm_ret == exp_bm and bm_reads == exp_bm_r, f"BM({version}) mismatch on {s!r}: got {(bm_ret, bm_reads)} expected {(exp_bm, exp_bm_r)}")
    return s, br_ret, br_reads, bm_ret, bm_reads


# ---------------------------------------------------------------------------
# Workload Dispatcher (matches verify.py check_case(encoding, root, temporary, run))
# ---------------------------------------------------------------------------

def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["verif_case"]
    vdir = root / "verification"

    if case == "verif-add-overflow":
        c = run(vdir / "int-overflow/add-overflow-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected 1 consistency instance for add-overflow")
        require(decode_add_overflow(c[0]) == (1, INT32_MAX, INT32_MIN, 1 << 31), "Consistency values wrong")
        opt = run(vdir / "int-overflow/add-overflow-min.cfr", "opt", 4, True)
        require(len(opt) == 1, f"Expected unique minimal positive overflow, got {len(opt)}")
        require(decode_add_overflow(opt[0]) == (1, INT32_MAX, INT32_MIN, 1 << 31), "Unexpected optimal overflow witness")
        require(run(vdir / "int-overflow/add-llvm-guard-equiv.cfr", "llvm-guard", 1, True) == [], "LLVM __addvsi3 guard failed")
        require(run(vdir / "int-overflow/add-book-guard-equiv.cfr", "book-guard", 1, True) == [], "Book > vs LLVM >= disagreed")

    elif case == "verif-add-overflow-mul":
        opt = run(vdir / "int-overflow/add-overflow-mul-min.cfr", "opt-mul", 4, True)
        require(len(opt) == 1, f"Expected unique optimal witness, got {len(opt)}")
        require(decode_add_overflow(opt[0]) == (1, INT32_MAX, INT32_MIN, 1 << 31), "Unexpected multiplicative optimum")

    elif case == "verif-mean-overflow":
        opt = run(vdir / "int-overflow/mean-overflow-min.cfr", "opt", 4, True)
        require(len(opt) == 1, f"Expected unique minimal mean overflow, got {len(opt)}")
        require(decode_mean_overflow(opt[0]) == (1, INT32_MAX, -(1 << 30), 1 << 30), "Unexpected mean overflow witness")
        require(run(vdir / "int-overflow/mean-overflow-guarded.cfr", "guarded", 1, True) == [], "Guarded mean overflowed")

    elif case == "verif-mean-dietz":
        c = run(vdir / "int-overflow/mean-dietz-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected 1 Dietz consistency witness")
        require(decode_dietz(c[0]) == (1, INT32_MAX, 1 << 30, 1 << 30, 1 << 30), "Dietz consistency failed")
        require(run(vdir / "int-overflow/mean-dietz-equiv-floor.cfr", "equiv-floor", 1, True) == [], "Dietz disagreed with floor((a+b)/2)")
        diff = run(vdir / "int-overflow/mean-dietz-diff-sdiv.cfr", "diff-sdiv", 1, False)
        require(len(diff) == 1, "Expected Dietz vs truncating SDiv counterexample")
        a, b, d, fl, tr = decode_dietz(diff[0])
        require(a + b < 0 and (a + b) % 2 != 0 and d == fl and d != tr, "Invalid Dietz vs SDiv discrepancy witness")
        require(run(vdir / "int-overflow/mean-dietz-equiv-sdiv-nonneg.cfr", "equiv-nonneg", 1, True) == [], "Nonnegative Dietz vs SDiv failed")

    elif case == "verif-chunks-alloc":
        opt = run(vdir / "int-overflow/chunks-alloc-min.cfr", "opt", 4, True)
        require(len(opt) == 1, "Expected unique minimal positive chunks overflow")
        require(decode_chunks(opt[0]) == (2097152, INT32_MIN, 1 << 31), "Unexpected chunks min positive witness")
        neg = run(vdir / "int-overflow/chunks-alloc-upper-only.cfr", "upper-only", 1, False)
        require(len(neg) == 1, "Expected negative counterexample under a < 100")
        a, o32, o64 = decode_chunks(neg[0])
        require(a < 0 and o32 != o64, "Half-guarded counterexample must be negative and overflow")
        require(run(vdir / "int-overflow/chunks-alloc-safe.cfr", "safe", 1, True) == [], "0 < a < 100 chunks should be UNSAT")

    elif case == "verif-abs-intmin":
        sols = run(vdir / "int-overflow/abs-intmin-z3.cfr", "counterexample", 4, True)
        require(len(sols) == 1, f"Expected unique INT_MIN counterexample, got {len(sols)}")
        require(decode_abs_z3(sols[0]) == (INT32_MIN, INT32_MIN, 1 << 31), "Expected INT_MIN witness")
        require(run(vdir / "int-overflow/abs-intmin-z3-guarded.cfr", "guarded", 1, True) == [], "Guarded abs should be UNSAT")

    elif case == "verif-abs-intmin-bits":
        sols = run(vdir / "int-overflow/abs-intmin-bits.cfr", "counterexample", 4, True)
        require(len(sols) == 1, f"Expected unique bitwise INT_MIN counterexample, got {len(sols)}")
        require(decode_abs_bits(sols[0]) == (INT32_MIN, INT32_MIN), "Expected bitwise INT_MIN witness")
        require(run(vdir / "int-overflow/abs-intmin-bits-guarded.cfr", "guarded", 1, True) == [], "Guarded bitwise abs should be UNSAT")

    elif case == "verif-popcount64-a-vs-b":
        c = run(vdir / "popcount/popcount64-a-vs-b-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected popcount64a/b consistency witness")
        x, oa, ob = decode_popcount64_ab(c[0])
        require(x == 0x123456789ABCDEF0 and oa == 32 and ob == 32, "Consistency popcount mismatch")
        require(run(vdir / "popcount/popcount64-a-vs-b-equiv.cfr", "equiv", 1, True) == [], "popcount64a != popcount64b counterexample!")
        mut = run(vdir / "popcount/popcount64-a-vs-b-mutated.cfr", "mutated", 1, False)
        require(len(mut) == 1, "Mutated popcount64b must produce counterexample")
        _, oam, obm = decode_popcount64_ab(mut[0])
        require(oam != obm, "Mutated witness did not disagree")

    elif case == "verif-popcount64-b-vs-c":
        c = run(vdir / "popcount/popcount64-b-vs-c-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected popcount64b/c consistency witness")
        x, ob, oc = decode_popcount64_bc(c[0], mutated=False)
        require(x == 0xFEDCBA9876543210 and ob == 32 and oc == 32, "Consistency popcount64b/c mismatch")
        require(run(vdir / "popcount/popcount64-b-vs-c-equiv.cfr", "equiv", 1, True) == [], "popcount64b != popcount64c counterexample!")
        mut = run(vdir / "popcount/popcount64-b-vs-c-mutated.cfr", "mutated", 1, False)
        require(len(mut) == 1, "Mutated popcount64c must produce counterexample")
        _, obm, ocm = decode_popcount64_bc(mut[0], mutated=True)
        require(obm != ocm, "Mutated popcount64c witness did not disagree")

    elif case == "verif-popcount64-a-vs-table":
        c = run(vdir / "popcount/popcount64-a-vs-table-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected popcount64a/table consistency witness")
        x, oa, ot = decode_popcount64_at(c[0])
        require(x == 0x0123456789ABCDEF and oa == 32 and ot == 32, "Consistency popcount64a/table mismatch")
        require(run(vdir / "popcount/popcount64-a-vs-table-equiv.cfr", "equiv", 1, True) == [], "popcount64a != popcount64_table!")
        mut = run(vdir / "popcount/popcount64-a-vs-table-mutated.cfr", "mutated", 1, False)
        require(len(mut) == 1, "Mutated table must produce counterexample")
        _, oam, otm = decode_popcount64_at(mut[0])
        require(oam != otm, "Mutated table witness did not disagree")

    elif case == "verif-popcount16-a-vs-naive":
        c = run(vdir / "popcount/popcount16-a-vs-naive-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected popcount16 consistency witness")
        require(decode_popcount16(c[0]) == (0xA53C, 8, 8), "Consistency popcount16 mismatch")
        require(run(vdir / "popcount/popcount16-a-vs-naive-equiv.cfr", "equiv", 1, True) == [], "popcount16a != #Bit!")
        mut = run(vdir / "popcount/popcount16-a-vs-naive-mutated.cfr", "mutated", 1, False)
        require(len(mut) == 1, "Mutated popcount16 must produce counterexample")
        _, nm, fm = decode_popcount16(mut[0])
        require(nm != fm, "Mutated popcount16 did not disagree")

    elif case == "verif-popcount-hakmem":
        c12 = run(vdir / "popcount/popcount12-hakmem-consistency.cfr", "mono12-consistency", 2, True)
        require(len(c12) == 1, "Expected hakmem12 consistency")
        p12 = _prob_elems(c12[0])
        require(bv_val(p12, "fast", 12) == 12 and bv_val(p12, "naive", 12) == 12, "hakmem12 0xFFF must give 12")
        require(run(vdir / "popcount/popcount12-hakmem-equiv.cfr", "mono12-equiv", 1, True) == [], "hakmem12 != bit-sum!")
        m12 = run(vdir / "popcount/popcount12-hakmem-mutated.cfr", "mono12-mutated", 1, False)
        require(len(m12) == 1, "Mutated hakmem12 must produce counterexample")
        pm12 = _prob_elems(m12[0])
        require(bv_val(pm12, "fast", 12) != bv_val(pm12, "naive", 12), "Mutated hakmem12 did not disagree")
        c32 = run(vdir / "popcount/popcount32-hakmem-consistency.cfr", "comp32-consistency", 2, True)
        require(len(c32) == 1, "Expected hakmem32 consistency")
        p32 = _prob_elems(c32[0])
        require(bv_val(p32, "x", 32) == MASK32 and bv_val(p32, "fast", 32) == 32 and bv_val(p32, "swar", 32) == 32,
                "hakmem32 0xFFFFFFFF must give 32")
        require(run(vdir / "popcount/popcount32-hakmem-equiv.cfr", "comp32-equiv", 1, True) == [],
                "Full 32-bit HAKMEM 169 (% 63) != popcount32a!")
        m32 = run(vdir / "popcount/popcount32-hakmem-mutated.cfr", "comp32-mutated", 1, False)
        require(len(m32) == 1, "Mutated hakmem32 must produce counterexample")
        pm32 = _prob_elems(m32[0])
        require(bv_val(pm32, "fast", 32) != bv_val(pm32, "swar", 32), "Mutated hakmem32 did not disagree")

    elif case == "verif-popcount-kernighan-8":
        c = run(vdir / "popcount/popcount-kernighan-8-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected Kernighan-8 consistency")
        require(decode_kernighan_8(c[0]) == (0b10110101, 5, 5, False), "Kernighan-8 consistency mismatch")
        require(run(vdir / "popcount/popcount-kernighan-8-equiv.cfr", "equiv", 1, True) == [], "Kernighan-8 failed")
        trunc = run(vdir / "popcount/popcount-kernighan-8-truncated.cfr", "truncated", 4, True)
        require(len(trunc) == 1, f"Expected unique 7-step failure (0xFF), got {len(trunc)}")
        require(decode_kernighan_8(trunc[0]) == (0xFF, 8, 7, True), "Truncated Kernighan-8 must fail uniquely on 0xFF")

    elif case == "verif-popcount-kernighan-temporal":
        c = run(vdir / "popcount/popcount-kernighan-temporal-consistency.cfr", "consistency", 1, False)
        require(len(c) == 1, "Expected Kernighan temporal consistency trace")
        require(decode_kernighan_temporal(c[0]) == (0b10110101, 5), "Kernighan temporal consistency mismatch")
        require(run(vdir / "popcount/popcount-kernighan-temporal-equiv.cfr", "equiv", 1, True) == [],
                "Kernighan temporal verification failed!")

    elif case == "verif-kmp-ok":
        c = run(vdir / "kmp/kmp-ok-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected kmp-ok consistency")
        require(decode_kmp(c[0], 10, ("o", "k"), "ok") == ("oook______", 2, 2), "kmp-ok consistency mismatch")
        require(run(vdir / "kmp/kmp-ok-equiv.cfr", "equiv", 1, True) == [], "kmp-ok equivalence failed")

    elif case == "verif-kmp-eel":
        c = run(vdir / "kmp/kmp-eel-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected kmp-eel consistency")
        require(decode_kmp(c[0], 10, ("e", "l"), "eel") == ("eeel______", 1, 1), "kmp-eel consistency mismatch")
        bug = run(vdir / "kmp/kmp-eel-naive-len4.cfr", "naive-len4", 4, True)
        require(len(bug) == 1, f"Expected unique LEN=4 eel counterexample, got {len(bug)}")
        s, br, df = decode_kmp(bug[0], 4, ("e", "l"), "eel")
        require(s == "eeel" and br == 1 and df == 4 and search_eel_dfa(s, False) == 4, "Expected 'eeel' counterexample")
        require(run(vdir / "kmp/kmp-eel-fixed-len10.cfr", "fixed-len10", 1, True) == [], "kmp-eel-fixed LEN=10 failed")

    elif case == "verif-kmp-cocos-stages":
        c = run(vdir / "kmp/kmp-cocos-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected kmp-cocos consistency")
        require(decode_kmp(c[0], 10, ("c", "o", "s"), "cocos") == ("coccocos__", 3, 3), "kmp-cocos consistency mismatch")
        b0 = run(vdir / "kmp/kmp-cocos-naive-len6.cfr", "naive-len6", 4, True)
        require(len(b0) == 1, f"Expected unique stage-0 LEN=6 bug, got {len(b0)}")
        s0, br0, df0 = decode_kmp(b0[0], 6, ("c", "o", "s"), "cocos")
        require(s0 == "ccocos" and br0 == 1 and df0 == 6 and search_cocos_dfa(s0, "naive") == 6, "Expected 'ccocos'")
        require(run(vdir / "kmp/kmp-cocos-fix1-len6.cfr", "fix1-len6", 1, True) == [], "fix1 should pass LEN=6")
        b1 = run(vdir / "kmp/kmp-cocos-fix1-len7.cfr", "fix1-len7", 4, True)
        require(len(b1) == 1, f"Expected unique stage-1 LEN=7 bug, got {len(b1)}")
        s1, br1, df1 = decode_kmp(b1[0], 7, ("c", "o", "s"), "cocos")
        require(s1 == "cococos" and br1 == 2 and df1 == 7 and search_cocos_dfa(s1, "fix1") == 7, "Expected 'cococos'")
        require(run(vdir / "kmp/kmp-cocos-fix2-len7.cfr", "fix2-len7", 1, True) == [], "fix2 should pass LEN=7")
        b2 = run(vdir / "kmp/kmp-cocos-fix2-len8.cfr", "fix2-len8", 4, True)
        require(len(b2) == 1, f"Expected unique stage-2 LEN=8 bug, got {len(b2)}")
        s2, br2, df2 = decode_kmp(b2[0], 8, ("c", "o", "s"), "cocos")
        require(s2 == "coccocos" and br2 == 3 and df2 == 8 and search_cocos_dfa(s2, "fix2") == 8, "Expected 'coccocos'")
        require(run(vdir / "kmp/kmp-cocos-fixed-len10.cfr", "fixed-len10", 1, True) == [], "fixed cocos LEN=10 failed")

    elif case == "verif-kmp-cocos-temporal":
        c = run(vdir / "kmp/kmp-cocos-temporal-consistency.cfr", "consistency", 1, False)
        require(len(c) == 1, "Expected temporal cocos consistency trace")
        seq_c = decode_kmp_temporal(c[0], "fixed")
        require(seq_c.startswith("coccocos"), "Temporal consistency trace must start with 'coccocos'")
        require(run(vdir / "kmp/kmp-cocos-temporal-equiv.cfr", "equiv", 1, True) == [],
                "Temporal fixed cocos equivalence failed")
        bug = run(vdir / "kmp/kmp-cocos-temporal-naive.cfr", "naive", 1, False)
        require(len(bug) == 1, "Temporal naive cocos must yield a counterexample")
        seq_b = decode_kmp_temporal(bug[0], "naive")
        require("cocos" in seq_b and search_cocos_dfa(seq_b, "naive") != search_brute(seq_b, "cocos"),
                f"Decoded temporal bug trace {seq_b!r} is not a real naive-DFA failure")

    elif case == "verif-bm-cat-v1":
        c = run(vdir / "boyer-moore/bm-cat-v1-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected BM v1 consistency")
        require(decode_bm_cat(c[0], 10, "v1") == ("cacat_____", 2, 7, 2, 5), "BM v1 'cacat' reads mismatch")
        require(run(vdir / "boyer-moore/bm-cat-v1-equiv.cfr", "equiv", 1, True) == [], "BM v1 LEN=10 equivalence failed")

    elif case == "verif-bm-cat-v2":
        c = run(vdir / "boyer-moore/bm-cat-v2-consistency.cfr", "consistency", 2, True)
        require(len(c) == 1, "Expected BM v2 consistency")
        require(decode_bm_cat(c[0], 10, "v2") == ("cacat_____", 2, 7, 2, 4), "BM v2 'cacat' reads mismatch")
        require(run(vdir / "boyer-moore/bm-cat-v2-equiv.cfr", "equiv", 1, True) == [], "BM v2 LEN=10 equivalence failed")
        mut = run(vdir / "boyer-moore/bm-cat-buggy-skip-a.cfr", "mutated", 1, False)
        require(len(mut) == 1, "Buggy skip-2-on-'a' BM must yield a counterexample")
        _, br_ret, _, bm_ret, _ = decode_bm_cat(mut[0], 10, "buggy-skip-a")
        require(br_ret != bm_ret, "Buggy BM witness did not disagree with brute force")

    else:
        raise AssertionError(f"Unknown verification case: {case}")
