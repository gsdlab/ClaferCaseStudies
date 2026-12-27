"""Independent oracles, strict decoders, and workload checkers for Wave 6C (SSBE 18.6, 18.7, 18.8, 12.2.3)."""
from __future__ import annotations

from fractions import Fraction
import math
from pathlib import Path

from harness.common import named, require
from harness.problems.latin_squares import validate as validate_latin


# ---------------------------------------------------------------------------
# 1. SSBE 18.8 (KLEE/calc.c): Faithful 4-byte scanner & LL(1) parser oracle
# ---------------------------------------------------------------------------

def eval_calc_4byte(b0: int, b1: int, b2: int, b3: int = 0) -> dict:
    """Exact Python reference interpreter of upstream KLEE/calc.c
    for four signed-char bytes (b3 == 0)."""
    require(all(type(x) is int and -128 <= x <= 127 for x in (b0, b1, b2, b3)), "Signed byte out of range")
    require(b3 == 0, "calc.c assumes input[3] == 0")
    inp = [b0, b1, b2, b3]
    idx = 0
    ch = 0
    buf = ""
    skipped_ws = False

    def my_getchar() -> int:
        nonlocal idx
        rt = inp[idx]
        idx += 1
        return rt

    def check_isdigit(c: int) -> bool:
        if c < -1:
            raise RuntimeError("isdigitUB")
        return 48 <= c <= 57

    def scan() -> str:
        nonlocal ch, buf, skipped_ws
        buf = ""
        while True:
            if check_isdigit(ch):
                while check_isdigit(ch):
                    buf += chr(ch)
                    ch = my_getchar()
                return "NUMBER"
            if ch in (32, 9, 13):
                skipped_ws = True
                ch = my_getchar()
                continue
            if ch in (45, 43, 94):
                buf = chr(ch)
                ch = my_getchar()
                return "ADD_OP"
            if ch == 126:
                buf = "~"
                ch = my_getchar()
                return "NOT_OP"
            if ch in (42, 47, 37):
                buf = chr(ch)
                ch = my_getchar()
                return "MUL_OP"
            if ch == 40:
                buf = "("
                ch = my_getchar()
                return "LEFT_PAREN"
            if ch == 41:
                buf = ")"
                ch = my_getchar()
                return "RIGHT_PAREN"
            if ch in (0, 10):
                ch = 32
                return "END_INPUT"
            raise RuntimeError("exitBadChar")

    look_ahead = ""
    used_unary = False
    used_parens = False

    def advance() -> None:
        nonlocal look_ahead
        look_ahead = scan()

    def unsigned_factor() -> int:
        nonlocal used_parens
        if look_ahead == "NUMBER":
            rtn = int(buf, 10)
            advance()
            return rtn
        if look_ahead == "LEFT_PAREN":
            used_parens = True
            advance()
            rtn = expr()
            if look_ahead != "RIGHT_PAREN":
                raise RuntimeError("missingRightParen")
            advance()
            return rtn
        raise RuntimeError("exitUnexpectedToken")

    def factor() -> int:
        nonlocal used_unary
        if look_ahead == "ADD_OP" and buf == "-":
            used_unary = True
            advance()
            return -unsigned_factor()
        return unsigned_factor()

    def c_trunc_div(a: int, b: int) -> int:
        if b == 0:
            raise RuntimeError("zeroDivisor")
        q = abs(a) // abs(b)
        return -q if (a < 0) ^ (b < 0) else q

    def c_trunc_rem(a: int, b: int) -> int:
        return a - c_trunc_div(a, b) * b

    def term() -> int:
        rtn = factor()
        while look_ahead == "MUL_OP":
            op = buf
            advance()
            rhs = factor()
            if op == "*":
                rtn *= rhs
            elif op == "/":
                rtn = c_trunc_div(rtn, rhs)
            elif op == "%":
                rtn = c_trunc_rem(rtn, rhs)
        return rtn

    def expr() -> int:
        rtn = term()
        while look_ahead == "ADD_OP":
            op = buf
            if op == "+":
                advance()
                rtn += term()
            elif op == "-":
                advance()
                rtn -= term()
            elif op == "^":
                raise RuntimeError("caretLoop")
        return rtn

    try:
        ch = my_getchar()
        advance()
        val = expr()
        return {
            "outcome": "returned",
            "value": val,
            "trailingJunk": look_ahead != "END_INPUT",
            "usedUnaryMinus": used_unary,
            "usedParens": used_parens,
            "skippedWhitespace": skipped_ws,
        }
    except RuntimeError as exc:
        return {"outcome": str(exc), "skippedWhitespace": skipped_ws}


def decode_calc_general(inst: dict) -> tuple[tuple[int, int, int, int], dict]:
    roots = named(inst.get("elements", []))
    raw = []
    for i in range(4):
        bk = f"b{i}"
        require(bk in roots, f"Missing byte {bk}")
        be = named(roots[bk].get("elements", []))
        require("idx" in be and be["idx"].get("value") == i, f"Bad idx on {bk}")
        require("value" in be and type(be["value"].get("value")) is int, f"Bad value on {bk}")
        raw.append(be["value"]["value"])
    require("calc" in roots, "Missing calc root")
    ce = named(roots["calc"].get("elements", []))
    require("outcome" in ce, "Missing calc.outcome")
    oe = named(ce["outcome"].get("elements", []))
    require(len(oe) == 1, f"Expected single xor outcome branch, got {list(oe)}")
    kind = next(iter(oe))
    res = {"outcome": kind, "skippedWhitespace": "skippedWhitespace" in ce}
    if kind == "returned":
        re_el = named(oe["returned"].get("elements", []))
        require("value" in re_el and type(re_el["value"].get("value")) is int, "Missing returned.value")
        res["value"] = re_el["value"]["value"]
        res["trailingJunk"] = "trailingJunk" in re_el
        res["usedUnaryMinus"] = "usedUnaryMinus" in re_el
        res["usedParens"] = "usedParens" in re_el
    return tuple(raw), res


def check_calc_general(encoding: dict, root: Path, temporary, run) -> None:
    cdir = root / "calculator"
    scenarios = [
        ("general-unary.cfr", lambda r: r["outcome"] == "returned" and r["usedUnaryMinus"] and r["value"] == -12),
        ("general-parens.cfr", lambda r: r["outcome"] == "returned" and r["usedParens"] and r["value"] == 7),
        ("general-whitespace.cfr", lambda r: r["outcome"] == "returned" and r["skippedWhitespace"] and r["usedUnaryMinus"] and r["value"] == -5),
        ("general-trailing-junk.cfr", lambda r: r["outcome"] == "returned" and r["trailingJunk"] and r["value"] == 5),
        ("general-caret-loop.cfr", lambda r: r["outcome"] == "caretLoop"),
        ("general-missing-rparen.cfr", lambda r: r["outcome"] == "missingRightParen"),
        ("general-isdigit-ub.cfr", lambda r: r["outcome"] == "isdigitUB"),
    ]
    for fname, pred in scenarios:
        sols = run(cdir / fname, fname.removesuffix(".cfr"), 1, False)
        require(len(sols) == 1, f"Expected witness for {fname}")
        raw, decoded = decode_calc_general(sols[0])
        expected = eval_calc_4byte(*raw)
        require(decoded == expected, f"{fname}: model {decoded} != oracle {expected} on bytes {raw}")
        require(pred(decoded), f"{fname}: witness {decoded} failed scenario predicate")
    unsat = run(cdir / "general-double-minus-unsat.cfr", "double-minus-unsat", 2, True)
    require(not unsat, "general-double-minus-unsat must be UNSAT")


# ---------------------------------------------------------------------------
# 2. SSBE 18.6 (KLEE/klee_lzss1.c & klee_lzss2.c): Memory-error oracle
# ---------------------------------------------------------------------------

def simulate_lzss_faults(src: bytes, dst_cap: int = 23) -> tuple[int, int]:
    """Exact simulator of decompress_lzss from klee_lzss1.c tracking the first memory fault:
    0 = none, 1 = line 36 literal OOB, 2 = line 46 copy OOB, 3 = line 45 uninitialized text_buf read.
    Returns (first_fault, final_dst)."""
    N = 4096
    F = 18
    THRESHOLD = 2
    initialized = [True] * (N - F) + [False] * F
    r = N - F
    flags = 0
    src_pos = 0
    srclen = len(src)
    dst_pos = 0
    first_fault = 0

    while True:
        flags >>= 1
        if (flags & 0x100) == 0:
            if src_pos < srclen:
                c = src[src_pos]
                src_pos += 1
            else:
                break
            flags = c | 0xFF00
        if flags & 1:
            if src_pos < srclen:
                src_pos += 1
            else:
                break
            if dst_pos >= dst_cap and first_fault == 0:
                first_fault = 1
            dst_pos += 1
            initialized[r] = True
            r = (r + 1) & (N - 1)
        else:
            if src_pos < srclen:
                i = src[src_pos]
                src_pos += 1
            else:
                break
            if src_pos < srclen:
                j = src[src_pos]
                src_pos += 1
            else:
                break
            i |= (j & 0xF0) << 4
            j = (j & 0x0F) + THRESHOLD
            for k in range(j + 1):
                if not initialized[(i + k) & (N - 1)] and first_fault == 0:
                    first_fault = 3
                if dst_pos >= dst_cap and first_fault == 0:
                    first_fault = 2
                dst_pos += 1
                initialized[r] = True
                r = (r + 1) & (N - 1)
    return first_fault, dst_pos


def decode_lzss_fault(inst: dict) -> tuple[int, bytes, int, int]:
    roots = named(inst.get("elements", []))
    require("run" in roots, "Missing run root")
    re_el = named(roots["run"].get("elements", []))
    require("srclen" in re_el and re_el["srclen"].get("value") in (15, 16), "Bad srclen")
    srclen = re_el["srclen"]["value"]
    raw = []
    for i in range(16):
        bk = f"b{i}"
        require(bk in re_el, f"Missing {bk}")
        be = named(re_el[bk].get("elements", []))
        require("idx" in be and be["idx"].get("value") == i, f"Bad idx on {bk}")
        require("val" in be and type(be["val"].get("value")) is int and 0 <= be["val"]["value"] <= 255,
                f"Bad val on {bk}")
        raw.append(be["val"]["value"])
    require("firstFault" in re_el and type(re_el["firstFault"].get("value")) is int, "Missing firstFault")
    require("finalDst" in re_el and type(re_el["finalDst"].get("value")) is int, "Missing finalDst")
    return srclen, bytes(raw[:srclen]), re_el["firstFault"]["value"], re_el["finalDst"]["value"]


def check_lzss_memory_errors(encoding: dict, root: Path, temporary, run) -> None:
    ldir = root / "lzss"
    scenarios = [
        ("fault-line36-15.cfr", 15, 1, None),
        ("fault-line46-15.cfr", 15, 2, None),
        ("fault-uninit-15.cfr", 15, 3, None),
        ("fault-line36-16-u.cfr", 16, 1, (11, ord("u"))),
        ("fault-line46-16-u.cfr", 16, 2, (11, ord("u"))),
    ]
    for fname, exp_len, exp_fault, fixed_byte in scenarios:
        sols = run(ldir / fname, fname.removesuffix(".cfr"), 1, False)
        require(len(sols) == 1, f"Expected fault witness for {fname}")
        srclen, data, fault, final_dst = decode_lzss_fault(sols[0])
        require(srclen == exp_len and fault == exp_fault, f"{fname}: got len={srclen}, fault={fault}")
        if fixed_byte is not None:
            idx, ch = fixed_byte
            require(data[idx] == ch, f"{fname}: expected data[{idx}]=={ch}, got {data[idx]}")
        oracle_fault, oracle_dst = simulate_lzss_faults(data)
        require((fault, final_dst) == (oracle_fault, oracle_dst),
                f"{fname}: model {(fault, final_dst)} != oracle {(oracle_fault, oracle_dst)} on {data.hex()}")
    unsat = run(ldir / "fault-literals-only-unsat.cfr", "literals-only-unsat", 2, True)
    require(not unsat, "fault-literals-only-unsat must be UNSAT")


# ---------------------------------------------------------------------------
# 3. SSBE 18.7 (KLEE/strtodx.c): Exact rational & IEEE 754 binary64 oracles
# ---------------------------------------------------------------------------

NONSTD_EXP_MARKERS = frozenset(b"SsFfDdLl")
ALL_EXP_MARKERS = frozenset(b"EeSsFfDdLl")
POWERS_OF_10 = (1e1, 1e2, 1e4, 1e8, 1e16, 1e32)


def eval_strtodx_real(buf: bytes) -> dict:
    """Exact rational evaluator matching strtodx.c for 7-byte NUL-terminated radix-10 inputs
    with |exp| <= 63."""
    require(len(buf) == 7 and buf[6] == 0, "Expected 7-byte NUL-terminated buffer")
    p = 0
    while buf[p] in (32, 9):
        p += 1
    neg = False
    if buf[p] == 45:
        neg = True
        p += 1
    elif buf[p] == 43:
        p += 1
    dec_pt = -1
    mant_start = p
    mant_size = 0
    while True:
        c = buf[p]
        if not (48 <= c <= 57):
            if c != 46 or dec_pt >= 0:
                break
            dec_pt = mant_size
        mant_size += 1
        p += 1
    p_exp = p
    if dec_pt < 0:
        dec_pt = mant_size
    else:
        mant_size -= 1
    frac_exp = dec_pt - mant_size
    if mant_size == 0:
        return {
            "digits": 0,
            "endPos": 0,
            "usedNonStdExpMark": False,
            "absExp": 0,
            "val": Fraction(0),
            "int32OverflowUB": False,
            "intReturn": 0,
        }
    mant_val = 0
    q = mant_start
    for _ in range(mant_size):
        if buf[q] == 46:
            q += 1
        mant_val = mant_val * 10 + (buf[q] - 48)
        q += 1
    p = p_exp
    exp_raw = 0
    exp_neg = False
    used_nonstd = False
    if buf[p] in ALL_EXP_MARKERS:
        used_nonstd = buf[p] in NONSTD_EXP_MARKERS
        p += 1
        if buf[p] == 45:
            exp_neg = True
            p += 1
        elif buf[p] == 43:
            p += 1
        while 48 <= buf[p] <= 57:
            exp_raw = exp_raw * 10 + (buf[p] - 48)
            p += 1
    end_pos = p
    signed_exp = frac_exp - exp_raw if exp_neg else frac_exp + exp_raw
    abs_exp = abs(signed_exp)
    require(abs_exp <= 63, f"Out-of-bounds powersOf10 exponent: {abs_exp}")
    scale = Fraction(10) ** abs_exp
    mag = Fraction(mant_val, scale) if signed_exp < 0 else Fraction(mant_val) * scale
    val = -mag if neg else mag
    overflow = (val <= -2147483649) or (val >= 2147483648)
    int_ret = None if overflow else (int(val))  # Python int(Fraction) truncates toward zero!
    return {
        "digits": mant_size,
        "endPos": end_pos,
        "usedNonStdExpMark": used_nonstd,
        "absExp": abs_exp,
        "val": val,
        "int32OverflowUB": overflow,
        "intReturn": int_ret,
    }


def eval_strtodx_double(buf: bytes) -> float:
    """Exact IEEE 754 binary64 (Python float) mirror of strtodx.c for |exp| <= 63."""
    info = eval_strtodx_real(buf)
    if info["digits"] == 0:
        return 0.0
    # Re-run exact powersOf10[0..5] bit-loop in binary64
    p = 0
    while buf[p] in (32, 9):
        p += 1
    neg = False
    if buf[p] == 45:
        neg = True
        p += 1
    elif buf[p] == 43:
        p += 1
    dec_pt = -1
    mant_start = p
    mant_size = 0
    while True:
        c = buf[p]
        if not (48 <= c <= 57):
            if c != 46 or dec_pt >= 0:
                break
            dec_pt = mant_size
        mant_size += 1
        p += 1
    p_exp = p
    if dec_pt < 0:
        dec_pt = mant_size
    else:
        mant_size -= 1
    frac_exp = dec_pt - mant_size
    mant_val = 0
    q = mant_start
    for _ in range(mant_size):
        if buf[q] == 46:
            q += 1
        mant_val = mant_val * 10 + (buf[q] - 48)
        q += 1
    fraction = float(mant_val)
    p = p_exp
    exp_raw = 0
    exp_neg = False
    if buf[p] in ALL_EXP_MARKERS:
        p += 1
        if buf[p] == 45:
            exp_neg = True
            p += 1
        elif buf[p] == 43:
            p += 1
        while 48 <= buf[p] <= 57:
            exp_raw = exp_raw * 10 + (buf[p] - 48)
            p += 1
    exp = frac_exp - exp_raw if exp_neg else frac_exp + exp_raw
    if exp < 0:
        exp_sign = True
        exp = -exp
    else:
        exp_sign = False
    dbl_exp = 1.0
    i = 0
    while exp:
        if exp & 1:
            dbl_exp *= POWERS_OF_10[i]
        exp >>= 1
        i += 1
    fraction = fraction / dbl_exp if exp_sign else fraction * dbl_exp
    return -fraction if neg else fraction


def _parse_real_json(val) -> Fraction:
    if isinstance(val, dict) and val.get("type") == "real" and isinstance(val.get("exact"), str):
        return Fraction(val["exact"])
    if isinstance(val, int):
        return Fraction(val)
    if isinstance(val, float):
        return Fraction(str(val))
    if isinstance(val, str):
        return Fraction(val)
    raise ValueError(f"Unsupported real JSON value: {val!r}")


def decode_strtodx_real(inst: dict) -> tuple[bytes, dict]:
    roots = named(inst.get("elements", []))
    require("eval" in roots, "Missing eval root")
    ee = named(roots["eval"].get("elements", []))
    raw = []
    for i in range(7):
        bk = f"b{i}"
        require(bk in ee, f"Missing {bk}")
        be = named(ee[bk].get("elements", []))
        require("idx" in be and be["idx"].get("value") == i, f"Bad idx on {bk}")
        require("val" in be and type(be["val"].get("value")) is int and 0 <= be["val"]["value"] <= 255,
                f"Bad val on {bk}")
        raw.append(be["val"]["value"])
    for key in ("digits", "endPos", "absExp", "resultVal"):
        require(key in ee, f"Missing {key} in eval")
    overflow = "int32OverflowUB" in ee
    int_ret = None
    if "intReturn" in ee:
        require(not overflow and type(ee["intReturn"].get("value")) is int, "Bad intReturn")
        int_ret = ee["intReturn"]["value"]
    else:
        require(overflow, "Missing intReturn when no overflow")
    return bytes(raw), {
        "digits": ee["digits"]["value"],
        "endPos": ee["endPos"]["value"],
        "usedNonStdExpMark": "usedNonStdExpMark" in ee,
        "absExp": ee["absExp"]["value"],
        "val": _parse_real_json(ee["resultVal"]["value"]),
        "int32OverflowUB": overflow,
        "intReturn": int_ret,
    }


def check_strtodx_conversion_real(encoding: dict, root: Path, temporary, run) -> None:
    sdir = root / "strtodx"
    scenarios = [
        ("conv-nonstd-42.cfr", lambda d: d["usedNonStdExpMark"] and d["val"] == 42 and d["intReturn"] == 42),
        ("conv-neg-trunc.cfr", lambda d: d["val"] == Fraction(-39, 10) and d["intReturn"] == -3),
        ("conv-int32-overflow.cfr", lambda d: d["int32OverflowUB"] and d["usedNonStdExpMark"]),
        ("conv-empty-marker.cfr", lambda d: d["digits"] == 0 and d["endPos"] == 0 and d["val"] == 0),
    ]
    for fname, pred in scenarios:
        sols = run(sdir / fname, fname.removesuffix(".cfr"), 1, False)
        require(len(sols) == 1, f"Expected conversion witness for {fname}")
        buf, decoded = decode_strtodx_real(sols[0])
        expected = eval_strtodx_real(buf)
        require(decoded == expected, f"{fname}: model {decoded} != oracle {expected} on {buf!r}")
        require(pred(decoded), f"{fname}: witness {decoded} failed scenario predicate")
    unsat = run(sdir / "conv-no-exp-overflow-unsat.cfr", "no-exp-overflow-unsat", 2, True)
    require(not unsat, "conv-no-exp-overflow-unsat must be UNSAT")


def decode_strtodx_double(inst: dict) -> dict[str, float]:
    roots = named(inst.get("elements", []))
    out: dict[str, float] = {}
    for cname in ("case42", "caseNegFrac", "caseOverflow", "caseNonStdL", "caseNonStdS"):
        require(cname in roots, f"Missing {cname}")
        ce = named(roots[cname].get("elements", []))
        require("result" in ce and isinstance(ce["result"].get("value"), (int, float)), f"Bad result in {cname}")
        out[cname] = float(ce["result"]["value"])
    return out


def check_strtodx_conversion_double(encoding: dict, root: Path, temporary, run) -> None:
    sdir = root / "strtodx"
    sols = run(sdir / "conversion-double.cfr", "double-cases", 2, True)
    require(len(sols) == 1, f"Expected unique binary64 instance, got {len(sols)}")
    got = decode_strtodx_double(sols[0])
    expected_inputs = {
        "case42": b"4.2d1\x00\x00",
        "caseNegFrac": b"-3.9\x00\x00\x00",
        "caseOverflow": b"1e10\x00\x00\x00",
        "caseNonStdL": b"3l-1\x00\x00\x00",
        "caseNonStdS": b"1s-2\x00\x00\x00",
    }
    for cname, buf in expected_inputs.items():
        exp_val = eval_strtodx_double(buf)
        require(got[cname] == exp_val, f"{cname}: Clafer binary64 {got[cname]!r} != oracle {exp_val!r}")


# ---------------------------------------------------------------------------
# 4. SSBE 12.2.3 (Thirty-six officers): Normalized 2-MOLS(6) UNSAT
# ---------------------------------------------------------------------------

def decode_latin_pair6(inst: dict) -> tuple[tuple[tuple[int, ...], ...], tuple[tuple[int, ...], ...]]:
    roots = named(inst.get("elements", []))
    squares = []
    for sk in ("first", "mate"):
        require(sk in roots, f"Missing {sk}")
        re_el = named(roots[sk].get("elements", []))
        rows = []
        for r in range(6):
            rk = f"r_{r}"
            require(rk in re_el, f"Missing {sk}.{rk}")
            ce = named(re_el[rk].get("elements", []))
            row = []
            for c in range(6):
                ck = f"c_{c}"
                require(ck in ce and type(ce[ck].get("value")) is int, f"Missing {sk}.{rk}.{ck}")
                row.append(ce[ck]["value"])
            rows.append(row)
        squares.append(validate_latin(rows))
    return squares[0], squares[1]


def check_mols_order6(encoding: dict, root: Path, temporary, run) -> None:
    odir = root / "orthogonal-latin"
    base_sols = run(odir / "arithmetic-6-consistency.cfr", "consistency", 1, False)
    require(len(base_sols) == 1, "Order-6 normalized consistency base has no instance")
    first, mate = decode_latin_pair6(base_sols[0])
    require(first[0] == tuple(range(6)) and tuple(r[0] for r in first) == tuple(range(6))
            and tuple(r[0] for r in mate) == tuple(range(6)),
            "Order-6 consistency base broke source normalization")
    unsat = run(odir / "arithmetic-6-normalized.cfr", "unsat", 2, True)
    require(not unsat, "2-MOLS(6) is impossible by Tarry's 1901 theorem, yet solver returned an instance!")


CASES = {
    "calc-general-parser": check_calc_general,
    "lzss-memory-errors": check_lzss_memory_errors,
    "strtodx-conversion-real": check_strtodx_conversion_real,
    "strtodx-conversion-double": check_strtodx_conversion_double,
    "mols-order6-unsat": check_mols_order6,
}


def check_case(encoding: dict, root: Path, temporary, run) -> None:
    cid = encoding["id"]
    require(cid in CASES, f"Unknown Wave 6C case: {cid}")
    CASES[cid](encoding, root, temporary, run)
