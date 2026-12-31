"""Independent oracles, strict decoders, and workload checker for Chapter 6 (Regular Expressions)."""
from __future__ import annotations

import itertools
import re
from pathlib import Path

from harness.common import named, require

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
RE_KLEE_ODD = re.compile(r"^(1(01*0)*1)*$")
RE_DIV3_FULL = re.compile(r"^(0|(1(01*0)*1))*$")
RE_CSV_AZ = re.compile(r"^([az]+ *,)+[az]+ *$")


def _root_elems(inst: dict, name: str) -> dict:
    roots = named(inst.get("elements", []))
    require(name in roots, f"Missing root clafer {name}")
    return named(roots[name].get("elements", []))


def _plain_bit(elems: dict, name: str) -> bool:
    if name not in elems:
        return False
    node = elems[name]
    require("value" not in node and not node.get("elements"), f"Bit {name} must be plain presence")
    return True


def _int_val(elems: dict, name: str) -> int:
    require(name in elems, f"Missing integer {name}")
    node = elems[name]
    require(type(node.get("value")) is int and not node.get("elements"), f"Invalid integer {name}")
    return node["value"]


def _str_val(elems: dict, name: str) -> str:
    require(name in elems, f"Missing string {name}")
    node = elems[name]
    require(type(node.get("value")) is str and not node.get("elements"), f"Invalid string {name}")
    return node["value"]


def _xor_choice(elems: dict, group: str) -> str:
    require(group in elems, f"Missing xor group {group}")
    ch = named(elems[group].get("elements", []))
    require(len(ch) == 1, f"xor group {group} must have 1 choice, got {list(ch)}")
    return next(iter(ch))


def _mux_choice(elems: dict, group: str) -> str | None:
    if group not in elems:
        return None
    ch = named(elems[group].get("elements", []))
    require(len(ch) <= 1, f"mux group {group} must have <=1 choice, got {list(ch)}")
    return next(iter(ch)) if ch else None


def decode_bitstring(inst: dict, root: str, length: int) -> str:
    e = _root_elems(inst, root)
    return "".join("1" if _plain_bit(e, f"b{i}") else "0" for i in range(length))


def decode_config_tokens(inst: dict, length: int) -> tuple[str, ...]:
    e = _root_elems(inst, "ConfigVerify")
    toks = []
    seen_nul = False
    for i in range(length):
        t = _xor_choice(e, f"c{i}")
        if seen_nul:
            require(t == "nul", f"Non-nul {t} after nul at index {i}")
        if t == "nul":
            seen_nul = True
        else:
            toks.append(t)
    return tuple(toks)


def ref_fsm_config(toks: tuple[str, ...]) -> bool:
    s = "".join({"sp": " ", "tab": "\t", "alpha": "a", "digit": "0", "eq": "=", "other": "?"}[t] for t in toks)
    return bool(re.match(r"^[ \t]*[a-z]+[ \t]*=[ \t]*[0-9]+[ \t]*$", s))


def ref_naive_config(toks: tuple[str, ...], stage: int) -> bool:
    ws = {"sp", "tab"} if stage >= 3 else {"sp"}
    i, n = 0, len(toks)
    while i < n and toks[i] in ws:
        i += 1
    t0 = i
    while i < n and toks[i] == "alpha":
        i += 1
    if stage >= 2 and i == t0:
        return False
    while i < n and toks[i] in ws:
        i += 1
    if i >= n or toks[i] != "eq":
        return False
    i += 1
    while i < n and toks[i] in ws:
        i += 1
    t1 = i
    while i < n and toks[i] == "digit":
        i += 1
    if stage >= 2 and i == t1:
        return False
    if stage >= 4:
        while i < n:
            if toks[i] not in ws:
                return False
            i += 1
    return True


def csv_az_ref(max_len: int) -> set[str]:
    out = set()
    for L in range(1, max_len + 1):
        for tup in itertools.product(("a", "z", " ", ","), repeat=L):
            s = "".join(tup)
            if RE_CSV_AZ.match(s):
                out.add(s)
    return out


def decode_csv_word(inst: dict, max_len: int) -> str:
    e = _root_elems(inst, "CsvAZ")
    m = {"a": "a", "z": "z", "sp": " ", "comma": ","}
    out = []
    seen_nul = False
    for i in range(max_len):
        t = _xor_choice(e, f"c{i}")
        if seen_nul:
            require(t == "nul", f"Non-nul {t} after nul")
        elif t == "nul":
            seen_nul = True
        else:
            out.append(m[t])
    return "".join(out)


def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["regex_extra_case"]
    rdir = root / "regular-expressions"

    if case == "regex-klee-div3":
        # 1. Source ^(1(01*0)*1)*$ with b6=b7=0 (2.c.part) -> SAT (includes 111010001 = 465)
        sols = run(rdir / "klee-odd-9bit-00.cfr", "odd-00", 64, True)
        words = {decode_bitstring(s, "KleeRegex", 9) for s in sols}
        expected = {
            f"{v:09b}" for v in range(512)
            if RE_KLEE_ODD.match(f"{v:09b}") and f"{v:09b}"[6] == "0" and f"{v:09b}"[7] == "0"
        }
        require(words == expected and "111010001" in words, f"2.c.part mismatch: got {len(words)} vs {len(expected)}")
        for w in words:
            require(int(w, 2) % 3 == 0, f"{w} not divisible by 3")
        # 2. Source ^(1(01*0)*1)*$ with last bit '0' -> UNSAT (why KLEE failed!)
        require(run(rdir / "klee-odd-9bit-end0-unsat.cfr", "odd-end0", 1, True) == [],
                "^(1(01*0)*1)*$ cannot match any 9-bit word ending in 0!")
        # 3. Full (0|(1(01*0)*1))* with last bit '0' (non-zero) -> SAT (refuting prose claim!)
        w_even = run(rdir / "klee-full-9bit-end0-sat.cfr", "full-end0", 1, False)
        require(len(w_even) == 1, "Full div-3 regex must accept positive even 9-bit multiples of 3!")
        bs = decode_bitstring(w_even[0], "KleeRegex", 9)
        val = int(bs, 2)
        require(val > 0 and bs.endswith("0") and val % 3 == 0 and bool(RE_DIV3_FULL.match(bs)),
                f"Invalid even multiple of 3: {bs} ({val})")

    elif case == "regex-months":
        sols = run(rdir / "months.cfr", "months", 20, True)
        words = {_str_val(named(s.get("elements", [])), "word") for s in sols}
        require(len(sols) == 12 and words == set(MONTHS), f"Months mismatch: {words}")

    elif case == "regex-month-num":
        sols = run(rdir / "month-num.cfr", "month-num", 20, True)
        words = {_str_val(named(s.get("elements", [])), "word") for s in sols}
        require(len(sols) == 12 and words == {str(n) for n in range(1, 13)}, f"Month-num mismatch: {words}")

    elif case == "regex-month-num-zero":
        sols = run(rdir / "month-num-zero.cfr", "month-num-zero", 30, True)
        words = {_str_val(named(s.get("elements", [])), "word") for s in sols}
        exp = {f"{n:02d}" for n in range(1, 10)} | {str(n) for n in range(1, 13)}
        require(len(sols) == 21 and words == exp, f"Month-num-zero mismatch: {words}")

    elif case == "regex-ampm-time":
        w = run(rdir / "ampm-time.cfr", "time", 1, False)
        require(len(w) == 1, "Expected valid AM/PM time witness")
        e = _root_elems(w[0], "Time")
        hr, mt, mo, st, so = (_int_val(e, k) for k in ("hour", "minTens", "minOnes", "secTens", "secOnes"))
        mer = _xor_choice(e, "meridiem")
        s = f"{hr:02d}:{mt}{mo}:{st}{so} {mer}"
        require(bool(re.match(r"^(0[1-9]|1[0-2]):[0-5][0-9]:[0-5][0-9] (A|P)M$", s)), f"Invalid time {s}")

    elif case in ("regex-date-dash", "regex-date-optdash", "regex-date-either-dash", "regex-date-either-optdash"):
        fname = {
            "regex-date-dash": "date-dash.cfr",
            "regex-date-optdash": "date-optdash.cfr",
            "regex-date-either-dash": "date-either-dash.cfr",
            "regex-date-either-optdash": "date-either-optdash.cfr",
        }[case]
        w = run(rdir / fname, case, 1, False)
        require(len(w) == 1, f"Expected date witness for {case}")
        e = _root_elems(w[0], "Date")
        dt, do = _int_val(e, "dayTens"), _int_val(e, "dayOnes")
        mo = _xor_choice(e, "month").capitalize()
        cen = "19" if _xor_choice(e, "century") == "c19" else "20"
        yt, yo = _int_val(e, "yearTens"), _int_val(e, "yearOnes")
        require(0 <= dt <= 3 and 0 <= do <= 9 and mo in MONTHS and 0 <= yt <= 9 and 0 <= yo <= 9, "Date fields out of range")
        if case == "regex-date-either-optdash":
            # Also check consistent-dash Clafer refinement
            wc = run(rdir / "date-either-consistent.cfr", "consistent", 1, False)
            require(len(wc) == 1, "Expected consistent-dash date witness")
            ec = _root_elems(wc[0], "Date")
            require(_plain_bit(ec, "dash1") == _plain_bit(ec, "dash2"), "Consistent dash violated")

    elif case == "regex-var-spaces":
        sols = run(rdir / "var-spaces.cfr", "var-spaces", 10, True)
        counts = {_int_val(_root_elems(s, "Spaces"), "count") for s in sols}
        require(len(sols) == 6 and counts == {1, 2, 3, 4, 5, 6}, f"var-spaces mismatch: {counts}")

    elif case == "regex-var-space-tab":
        sols = run(rdir / "var-space-tab.cfr", "var-sp-tab", 20, True)
        seps = set()
        for s in sols:
            e = _root_elems(s, "Sep")
            seq = [_xor_choice(e, "s0")]
            for k in ("s1", "s2"):
                v = _mux_choice(e, k)
                if v is not None:
                    seq.append(v)
            seps.add(tuple(seq))
        require(len(sols) == 14 and len(seps) == 14, f"Expected 14 space/tab separators of len 1..3, got {len(sols)}")

    elif case == "regex-var-assign":
        sols = run(rdir / "var-assign.cfr", "var-assign", 90, True)
        tuples = {
            tuple(_int_val(_root_elems(s, "Assign"), k) for k in ("lead", "beforeEq", "afterEq", "trail"))
            for s in sols
        }
        require(len(sols) == 81 and len(tuples) == 81, f"Expected 81 bounded assignments, got {len(sols)}")

    elif case == "regex-div3-dfa":
        # 1. Exact equivalence across all 256 8-bit binary strings
        require(run(rdir / "div3-dfa-8bit-equiv.cfr", "equiv", 1, True) == [],
                "3-state DFA disagrees with val % 3 == 0 on some 8-bit word!")
        # 2. Enumerate all 86 accepted 8-bit strings (0, 3, ..., 255)
        sols = run(rdir / "div3-dfa-8bit-accept.cfr", "accept", 100, True)
        vals = {int(decode_bitstring(s, "Div3", 8), 2) for s in sols}
        exp = {v for v in range(256) if v % 3 == 0}
        require(len(sols) == 86 and vals == exp, f"Expected 86 8-bit multiples of 3, got {len(sols)}")

    elif case == "regex-div3-temporal":
        # 6 = 0b110 accepted; 7 = 0b111 rejected
        t6 = run(rdir / "div3-temporal-6-sat.cfr", "t6", 1, False)
        require(len(t6) == 1, "Temporal div3 DFA must accept 110 (6)")
        t7r = run(rdir / "div3-temporal-7-reject.cfr", "t7r", 1, False)
        require(len(t7r) == 1, "Temporal div3 DFA must reject 111 (7)")
        require(run(rdir / "div3-temporal-7-accept-unsat.cfr", "t7a", 1, True) == [],
                "Temporal div3 DFA must NOT accept 111 (7)")

    elif case == "regex-config-cbmc":
        # Stages 1, 2, 3 each expose a genuine bug counterexample; Stage 4 is proved UNSAT (equivalent up to len 6)!
        for stg in (1, 2, 3):
            cex = run(rdir / f"config-cbmc-stage{stg}.cfr", f"stage{stg}", 1, False)
            require(len(cex) == 1, f"Stage {stg} must have a CBMC counterexample against fsm_main!")
            toks = decode_config_tokens(cex[0], 6)
            f_ok = ref_fsm_config(toks)
            n_ok = ref_naive_config(toks, stg)
            require(f_ok != n_ok, f"Stage {stg} witness {toks} is not a real disagreement: fsm={f_ok}, naive={n_ok}")
        require(run(rdir / "config-cbmc-stage4-equiv.cfr", "stage4-equiv", 1, True) == [],
                "Stage 4 (4.c) must be proved equivalent to fsm_main for all strings up to length 6!")

    elif case == "regex-csv-az":
        sols = run(rdir / "csv-az-len5.cfr", "csv5", 150, True)
        words = {decode_csv_word(s, 5) for s in sols}
        exp = csv_az_ref(5)
        require(len(sols) == len(exp) and words == exp,
                f"CSV len<=5 expected {len(exp)} words, got {len(sols)} ({len(words)} unique)")

    else:
        raise AssertionError(f"Unknown regex_extra case: {case}")
