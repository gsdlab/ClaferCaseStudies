"""Generate Chapter 6 (Regular Expressions) Clafer models for SSBE 6.1 and 6.2.5-6.2.18."""
from __future__ import annotations

from pathlib import Path

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def render_klee_div3(full_regex: bool, mode: str) -> str:
    # Exact 9-bit DFA models for section 6.1 (regexp/KLEE/1.c.part, 2.c.part, main.tex):
    # - full_regex=True:  (0|(1(01*0)*1))*   -> 3-state DFA (s0, s1, s2), all binary multiples of 3.
    # - full_regex=False: ^(1(01*0)*1)*$     -> 4-state DFA (s0, s1, s2, dead), drops '0' loop at s0!
    #   From s0 on '0' -> dead! From s0 on '1' -> s1.
    #   From s1 on '0' -> s2, on '1' -> s0.
    #   From s2 on '0' -> s1, on '1' -> s2.
    #   Wait: let's verify! (1(01*0)*1) starts at s0:
    #     '1' -> s1. At s1: '1' returns to s0 (completing 11); '0' goes to s2 (entering 01*0).
    #     At s2: '1' loops in s2 (1*); '0' returns to s1 (completing 01*0).
    #     At s0: '0' is NOT allowed in (1(01*0)*1)* -> dead!
    #   Notice s0, s1, s2 are STILL mod-3 residues 0, 1, 2 (since 2*0+1=1, 2*1+0=2, 2*1+1=0, 2*2+0=1, 2*2+1=2),
    #   EXCEPT bit '0' is forbidden whenever residue == 0!
    L = 9
    kind = "full (0|(1(01*0)*1))*" if full_regex else "source ^(1(01*0)*1)*$"
    lines = [
        f"// SSBE 6.1 (regexp/KLEE): 9-bit binary string under {kind} ({mode}).",
        "KleeRegex",
    ]
    for i in range(L):
        lines.append(f"    b{i} ?")
    # States st_0 .. st_L; st_0 = s0, st_L = s0 (accepting)
    for t in range(L + 1):
        lines.append(f"    xor st{t}")
        lines.append("        s0")
        lines.append("        s1")
        lines.append("        s2")
        if not full_regex:
            lines.append("        dead")
    lines.append("    [ st0.s0 ]")
    lines.append(f"    [ st{L}.s0 ]")
    for t in range(L):
        bit = f"b{t}"
        if full_regex:
            lines.append(f"    [ st{t}.s0 => (( !{bit} => st{t+1}.s0 ) && ( {bit} => st{t+1}.s1 )) ]")
        else:
            lines.append(f"    [ st{t}.s0 => (( !{bit} => st{t+1}.dead ) && ( {bit} => st{t+1}.s1 )) ]")
            lines.append(f"    [ st{t}.dead => st{t+1}.dead ]")
        lines.append(f"    [ st{t}.s1 => (( !{bit} => st{t+1}.s2 ) && ( {bit} => st{t+1}.s0 )) ]")
        lines.append(f"    [ st{t}.s2 => (( !{bit} => st{t+1}.s1 ) && ( {bit} => st{t+1}.s2 )) ]")
    if mode == "two-zeros":
        # 2.c.part: s[BUF_SIZE-3]=='0' && s[BUF_SIZE-4]=='0' -> indices 6 and 7 of 0..8
        lines.append("    [ !b6 && !b7 ]")
    elif mode == "end-zero":
        # Last bit (index 8) is '0' -> even number!
        lines.append("    [ !b8 ]")
        # Require non-zero number (at least one '1' bit) so witness is a positive even multiple of 3!
        lines.append("    [ " + " || ".join(f"b{i}" for i in range(L)) + " ]")
    return "\n".join(lines) + "\n"


def render_months() -> str:
    lines = [
        "// SSBE 6.2.5: (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec).",
        "xor month",
    ]
    for m in MONTHS:
        lines.append(f"    {m.lower()}")
    expr = f'"{MONTHS[-1]}"'
    for m in reversed(MONTHS[:-1]):
        expr = f'(if month.{m.lower()} then "{m}" else {expr})'
    lines.append(f"word -> string = {expr}")
    return "\n".join(lines) + "\n"


def render_month_num() -> str:
    lines = [
        "// SSBE 6.2.6: (1|2|3|4|5|6|7|8|9|10|11|12).",
        "xor num",
    ]
    for n in range(1, 13):
        lines.append(f"    m{n}")
    expr = '"12"'
    for n in range(11, 0, -1):
        expr = f'(if num.m{n} then "{n}" else {expr})'
    lines.append(f"word -> string = {expr}")
    return "\n".join(lines) + "\n"


def render_month_num_zero() -> str:
    lines = [
        "// SSBE 6.2.7: (01|02|03|04|05|06|07|08|09|1|2|3|4|5|6|7|8|9|10|11|12).",
        "xor num",
    ]
    for n in range(1, 13):
        lines.append(f"    m{n}")
    lines.append("leadingZero ?")
    lines.append("[ leadingZero => !(num.m10 || num.m11 || num.m12) ]")
    expr = '"12"'
    for n in range(11, 0, -1):
        expr = f'(if num.m{n} then "{n}" else {expr})'
    lines.append(f'word -> string = (if leadingZero then "0" else "") + {expr}')
    return "\n".join(lines) + "\n"


def render_ampm_time() -> str:
    # SSBE 6.2.8: (01|...|12):[0-5][0-9]:[0-5][0-9] (A|P)M
    lines = [
        "//# OPTIONS --minint=0 --maxint=59",
        "// SSBE 6.2.8: (01|...|12):[0-5][0-9]:[0-5][0-9] (A|P)M.",
        "Time",
        "    hour -> integer",
        "        [ this >= 1 && this <= 12 ]",
        "    minTens -> integer",
        "        [ this >= 0 && this <= 5 ]",
        "    minOnes -> integer",
        "        [ this >= 0 && this <= 9 ]",
        "    secTens -> integer",
        "        [ this >= 0 && this <= 5 ]",
        "    secOnes -> integer",
        "        [ this >= 0 && this <= 9 ]",
        "    xor meridiem",
        "        AM",
        "        PM",
    ]
    return "\n".join(lines) + "\n"


def render_date(allow_opt_dash: bool, allow_ymd: bool, consistent_dash: bool, comment: str) -> str:
    lines = [
        "//# OPTIONS --minint=0 --maxint=9",
        f"// {comment}",
        "Date",
        "    dayTens -> integer",
        "        [ this >= 0 && this <= 3 ]",
        "    dayOnes -> integer",
        "        [ this >= 0 && this <= 9 ]",
        "    xor month",
    ]
    for m in MONTHS:
        lines.append(f"        {m.lower()}")
    lines.extend([
        "    xor century",
        "        c19",
        "        c20",
        "    yearTens -> integer",
        "        [ this >= 0 && this <= 9 ]",
        "    yearOnes -> integer",
        "        [ this >= 0 && this <= 9 ]",
    ])
    if allow_opt_dash:
        lines.append("    dash1 ?")
        lines.append("    dash2 ?")
        if consistent_dash:
            lines.append("    [ dash1 <=> dash2 ]")
    if allow_ymd:
        lines.extend([
            "    xor order",
            "        dmy",
            "        ymd",
        ])
    return "\n".join(lines) + "\n"


def render_var_spaces() -> str:
    # SSBE 6.2.13: var1 +var2 bounded to 1..6 spaces matching main.tex enumeration.
    lines = [
        "//# OPTIONS --minint=0 --maxint=7",
        "// SSBE 6.2.13: var1 +var2 (bounded 1..6 spaces matching main.tex enum_strings.rkt).",
        "Spaces",
        "    count -> integer",
        "        [ this >= 1 && this <= 6 ]",
    ]
    return "\n".join(lines) + "\n"


def render_var_space_tab() -> str:
    # SSBE 6.2.14: var1[ \t]+var2 bounded to separator length 1..3 (exact 2+4+8 = 14 strings).
    lines = [
        "// SSBE 6.2.14: var1[ \\t]+var2 (separator length 1..3 -> exact 14 strings).",
        "Sep",
        "    xor s0",
        "        sp",
        "        tab",
        "    mux s1",
        "        sp",
        "        tab",
        "    mux s2",
        "        sp",
        "        tab",
        "    [ (s2.sp || s2.tab) => (s1.sp || s1.tab) ]",
    ]
    return "\n".join(lines) + "\n"


def render_var_assign() -> str:
    # SSBE 6.2.15:  *var1 *= *var2 * (4 Kleene-star slots bounded 0..2 -> exact 81 strings).
    lines = [
        "//# OPTIONS --minint=0 --maxint=3",
        "// SSBE 6.2.15: ' *var1 *= *var2 *' with 4 bounded Kleene-star space slots (0..2 -> 81 strings).",
        "Assign",
        "    lead -> integer",
        "        [ this >= 0 && this <= 2 ]",
        "    beforeEq -> integer",
        "        [ this >= 0 && this <= 2 ]",
        "    afterEq -> integer",
        "        [ this >= 0 && this <= 2 ]",
        "    trail -> integer",
        "        [ this >= 0 && this <= 2 ]",
    ]
    return "\n".join(lines) + "\n"


def render_div3_dfa_8bit(check_disagreement: bool) -> str:
    # SSBE 6.2.16: (0|(1(01*0)*1))* exact 3-state DFA over 8-bit binary strings
    # proved equivalent to value % 3 == 0.
    L = 8
    tag = "disagreement UNSAT proof" if check_disagreement else "accepted 8-bit strings (86 total)"
    lines = [
        "//# OPTIONS --minint=0 --maxint=255",
        f"// SSBE 6.2.16: (0|(1(01*0)*1))* 3-state DFA over 8-bit binary strings ({tag}).",
        "Div3",
    ]
    for i in range(L):
        lines.append(f"    b{i} ?")
    for t in range(L + 1):
        lines.append(f"    xor st{t}")
        lines.append("        s0")
        lines.append("        s1")
        lines.append("        s2")
    lines.append("    [ st0.s0 ]")
    for t in range(L):
        bit = f"b{t}"
        lines.append(f"    [ st{t}.s0 => (( !{bit} => st{t+1}.s0 ) && ( {bit} => st{t+1}.s1 )) ]")
        lines.append(f"    [ st{t}.s1 => (( !{bit} => st{t+1}.s2 ) && ( {bit} => st{t+1}.s0 )) ]")
        lines.append(f"    [ st{t}.s2 => (( !{bit} => st{t+1}.s1 ) && ( {bit} => st{t+1}.s2 )) ]")
    # Arithmetic value = sum b_i * 2^(7-i)
    terms = [f"(if b{i} then {1 << (L - 1 - i)} else 0)" for i in range(L)]
    lines.append("    val -> integer")
    lines.append("        [ this >= 0 && this <= 255 ]")
    lines.append(f"    [ val = {' + '.join(terms)} ]")
    lines.append("    q -> integer")
    lines.append("        [ this >= 0 && this <= 85 ]")
    lines.append("    r -> integer")
    lines.append("        [ this >= 0 && this <= 2 ]")
    lines.append("    [ val = 3 * q + r ]")
    if check_disagreement:
        lines.append("    [ (st8.s0 && r != 0) || (!st8.s0 && r = 0) ]")
    else:
        lines.append("    [ st8.s0 ]")
    return "\n".join(lines) + "\n"


def render_div3_temporal(bits: list[int], expect_accept: bool) -> str:
    # Temporal Clafer 3-state DFA reading a concrete binary stream via X-transitions.
    word = "".join(str(b) for b in bits)
    lines = [
        f"// SSBE 6.2.16 temporal Clafer 3-state DFA for (0|(1(01*0)*1))* on '{word}'.",
        "final DFA",
        "    bit1 ?",
        "    done ?",
        "    xor state",
        "        s0",
        "        s1",
        "        s2",
        "    [ initially (state.s0) ]",
        "    [ !done => (state.s0 => ((!bit1 => X state.s0) && (bit1 => X state.s1))) ]",
        "    [ !done => (state.s1 => ((!bit1 => X state.s2) && (bit1 => X state.s0))) ]",
        "    [ !done => (state.s2 => ((!bit1 => X state.s1) && (bit1 => X state.s2))) ]",
        "    [ done => (X done && (state.s0 <=> X state.s0) && (state.s1 <=> X state.s1) && (state.s2 <=> X state.s2)) ]",
    ]
    end_cond = "(done && state.s0)" if expect_accept else "(done && !state.s0)"
    chain = end_cond
    for b in reversed(bits):
        blit = "bit1" if b == 1 else "!bit1"
        chain = f"(!done && {blit} && X {chain})"
    lines.append(f"    [ initially {chain} ]")
    return "\n".join(lines) + "\n"


def render_config_cbmc(stage: int, length: int = 8) -> str:
    # SSBE 6.2.17 (regexp/fun/files/CBMC/{1,2,3,4}.c vs config.c fsm_main):
    # Exact character-class abstraction over {sp, tab, alpha, digit, eq, other, nul}
    # (NUL-terminated C string of length <= `length`: once nul appears, all remaining slots are nul).
    # Simultaneously steps libfsm's 6-state DFA (`fsm_main`) and stage `stage` of `naive()`
    # and asserts disagreement (counterexample search!).
    #   stage 1 (1.c): skips only ' ', no empty-opt/num checks, ignores trailing chars after num+spaces.
    #   stage 2 (2.c): skips only ' ', HAS empty-opt/num checks, ignores trailing chars after num+spaces.
    #   stage 3 (3.c): skips ' ' and '\t', HAS empty-opt/num checks, ignores trailing chars after num+spaces.
    #   stage 4 (4.c): skips ' ' and '\t', HAS empty-opt/num checks, rejects non-ws trailing chars -> EQUIVALENT!
    lines = [
        f"// SSBE 6.2.17 (CBMC stage {stage}.c vs libfsm config.c): bounded equivalence up to len {length}.",
        "ConfigVerify",
    ]
    for i in range(length):
        lines.append(f"    xor c{i}")
        for tok in ("sp", "tab", "alpha", "digit", "eq", "other", "nul"):
            lines.append(f"        {tok}")
    # NUL termination monotonicity (C string semantics)
    for i in range(length - 1):
        lines.append(f"    [ c{i}.nul => c{i+1}.nul ]")

    # 1. Exact libfsm config.c DFA states: S0..S5, dead, accept (after NUL)
    for t in range(length + 1):
        lines.append(f"    xor fsm{t}")
        for st in ("s0", "s1", "s2", "s3", "s4", "s5", "dead"):
            lines.append(f"        {st}")
    lines.append("    [ fsm0.s0 ]")
    for t in range(length):
        c = f"c{t}"
        ws = f"({c}.sp || {c}.tab)"
        # On nul, state freezes (for-loop terminates on '\0')
        for st in ("s0", "s1", "s2", "s3", "s4", "s5", "dead"):
            lines.append(f"    [ ({c}.nul && fsm{t}.{st}) => fsm{t+1}.{st} ]")
        lines.append(f"    [ (!{c}.nul && fsm{t}.s0) => (({ws} => fsm{t+1}.s0) && ({c}.alpha => fsm{t+1}.s1) && ((!{ws} && !{c}.alpha) => fsm{t+1}.dead)) ]")
        lines.append(f"    [ (!{c}.nul && fsm{t}.s1) => (({c}.alpha => fsm{t+1}.s1) && ({c}.eq => fsm{t+1}.s2) && ({ws} => fsm{t+1}.s3) && ((!{c}.alpha && !{c}.eq && !{ws}) => fsm{t+1}.dead)) ]")
        lines.append(f"    [ (!{c}.nul && fsm{t}.s2) => (({ws} => fsm{t+1}.s2) && ({c}.digit => fsm{t+1}.s4) && ((!{ws} && !{c}.digit) => fsm{t+1}.dead)) ]")
        lines.append(f"    [ (!{c}.nul && fsm{t}.s3) => (({c}.eq => fsm{t+1}.s2) && ({ws} => fsm{t+1}.s3) && ((!{c}.eq && !{ws}) => fsm{t+1}.dead)) ]")
        lines.append(f"    [ (!{c}.nul && fsm{t}.s4) => (({c}.digit => fsm{t+1}.s4) && ({ws} => fsm{t+1}.s5) && ((!{c}.digit && !{ws}) => fsm{t+1}.dead)) ]")
        lines.append(f"    [ (!{c}.nul && fsm{t}.s5) => (({ws} => fsm{t+1}.s5) && (!{ws} => fsm{t+1}.dead)) ]")
        lines.append(f"    [ (!{c}.nul && fsm{t}.dead) => fsm{t+1}.dead ]")

    # 2. Exact sequential state machine of naive() in stage 1..4
    # Phases:
    #   p0: leading ws loop
    #   p1: option alpha loop (only entered after seeing >=1 alpha when require_nonempty; else p0 can fall through)
    #   p2: post-option ws loop (after alpha ended)
    #   p3: post-'=' ws loop
    #   p4: value digit loop
    #   p5: trailing ws loop
    #   rej: returned -1
    #   ok: returned 1 early (in stages 1..3, trailing loop stops at any non-ws and immediately returns 1!)
    skip_ws = (lambda c: f"({c}.sp || {c}.tab)") if stage >= 3 else (lambda c: f"{c}.sp")
    req_nonempty = stage >= 2
    check_trail = stage >= 4

    for t in range(length + 1):
        lines.append(f"    xor nv{t}")
        for st in ("p0", "p1", "p2", "p3", "p4", "p5", "rej", "ok"):
            lines.append(f"        {st}")
    lines.append("    [ nv0.p0 ]")
    for t in range(length):
        c = f"c{t}"
        ws = skip_ws(c)
        # Freeze on nul (end of C string)
        for st in ("p0", "p1", "p2", "p3", "p4", "p5", "rej", "ok"):
            lines.append(f"    [ ({c}.nul && nv{t}.{st}) => nv{t+1}.{st} ]")
        # p0: leading ws; first non-ws enters alpha loop (or immediately fails/matches '=' if !req_nonempty)
        if req_nonempty:
            lines.append(f"    [ (!{c}.nul && nv{t}.p0) => (({ws} => nv{t+1}.p0) && ({c}.alpha => nv{t+1}.p1) && ((!{ws} && !{c}.alpha) => nv{t+1}.rej)) ]")
        else:
            # In 1.c, 0 alphas is allowed -> falls through to post-option ws (already not ws since p0 exited!), then checks *s != '='!
            lines.append(f"    [ (!{c}.nul && nv{t}.p0) => (({ws} => nv{t+1}.p0) && ({c}.alpha => nv{t+1}.p1) && ({c}.eq => nv{t+1}.p3) && ((!{ws} && !{c}.alpha && !{c}.eq) => nv{t+1}.rej)) ]")
        # p1: inside alpha loop (>=1 alpha seen)
        lines.append(f"    [ (!{c}.nul && nv{t}.p1) => (({c}.alpha => nv{t+1}.p1) && ({ws} => nv{t+1}.p2) && ({c}.eq => nv{t+1}.p3) && ((!{c}.alpha && !{ws} && !{c}.eq) => nv{t+1}.rej)) ]")
        # p2: post-option ws loop before '='
        lines.append(f"    [ (!{c}.nul && nv{t}.p2) => (({ws} => nv{t+1}.p2) && ({c}.eq => nv{t+1}.p3) && ((!{ws} && !{c}.eq) => nv{t+1}.rej)) ]")
        # p3: post-'=' ws loop before digits
        if req_nonempty:
            lines.append(f"    [ (!{c}.nul && nv{t}.p3) => (({ws} => nv{t+1}.p3) && ({c}.digit => nv{t+1}.p4) && ((!{ws} && !{c}.digit) => nv{t+1}.rej)) ]")
        else:
            # In 1.c, 0 digits is allowed -> skips trailing ws (already not ws!) and immediately returns 1!
            lines.append(f"    [ (!{c}.nul && nv{t}.p3) => (({ws} => nv{t+1}.p3) && ({c}.digit => nv{t+1}.p4) && ((!{ws} && !{c}.digit) => nv{t+1}.ok)) ]")
        # p4: inside digit loop (>=1 digit seen)
        if check_trail:
            lines.append(f"    [ (!{c}.nul && nv{t}.p4) => (({c}.digit => nv{t+1}.p4) && ({ws} => nv{t+1}.p5) && ((!{c}.digit && !{ws}) => nv{t+1}.rej)) ]")
            lines.append(f"    [ (!{c}.nul && nv{t}.p5) => (({ws} => nv{t+1}.p5) && (!{ws} => nv{t+1}.rej)) ]")
        else:
            # Stages 1..3: trailing while(*s==ws) stops at first non-ws and returns 1!
            lines.append(f"    [ (!{c}.nul && nv{t}.p4) => (({c}.digit => nv{t+1}.p4) && ({ws} => nv{t+1}.p5) && ((!{c}.digit && !{ws}) => nv{t+1}.ok)) ]")
            lines.append(f"    [ (!{c}.nul && nv{t}.p5) => (({ws} => nv{t+1}.p5) && (!{ws} => nv{t+1}.ok)) ]")
        lines.append(f"    [ (!{c}.nul && nv{t}.rej) => nv{t+1}.rej ]")
        lines.append(f"    [ (!{c}.nul && nv{t}.ok) => nv{t+1}.ok ]")

    # End-of-string acceptance at t = length
    lines.append("    fsmAcc ?")
    lines.append(f"    [ fsmAcc <=> (fsm{length}.s4 || fsm{length}.s5) ]")
    lines.append("    nvAcc ?")
    if req_nonempty:
        lines.append(f"    [ nvAcc <=> (nv{length}.p4 || nv{length}.p5 || nv{length}.ok) ]")
    else:
        # In 1.c, reaching NUL while in p3 (after '=') has 0 digits and returns 1!
        lines.append(f"    [ nvAcc <=> (nv{length}.p3 || nv{length}.p4 || nv{length}.p5 || nv{length}.ok) ]")
    # Search for a counterexample where naive(s) != fsm_main(s)!
    lines.append("    [ fsmAcc <=> !nvAcc ]")
    return "\n".join(lines) + "\n"


def render_csv_az(max_len: int = 5) -> str:
    # SSBE 6.2.18: ([az]+ *,)+[az]+ * over alphabet {a, z, sp, comma, nul} up to length `max_len`.
    # Minimal DFA:
    #   s0 (start): a/z -> s1; else dead
    #   s1 (in first field): a/z -> s1, sp -> s2, comma -> s3
    #   s2 (spaces in first field): sp -> s2, comma -> s3
    #   s3 (after comma, need next field): a/z -> s4
    #   s4 (in >=2nd field, ACCEPT): a/z -> s4, sp -> s5, comma -> s3
    #   s5 (spaces in >=2nd field, ACCEPT): sp -> s5, comma -> s3
    lines = [
        f"// SSBE 6.2.18: ([az]+ *,)+[az]+ * exact DFA up to length {max_len}.",
        "CsvAZ",
    ]
    for i in range(max_len):
        lines.append(f"    xor c{i}")
        for tok in ("a", "z", "sp", "comma", "nul"):
            lines.append(f"        {tok}")
    for i in range(max_len - 1):
        lines.append(f"    [ c{i}.nul => c{i+1}.nul ]")
    for t in range(max_len + 1):
        lines.append(f"    xor st{t}")
        for st in ("s0", "s1", "s2", "s3", "s4", "s5", "dead"):
            lines.append(f"        {st}")
    lines.append("    [ st0.s0 ]")
    for t in range(max_len):
        c = f"c{t}"
        az = f"({c}.a || {c}.z)"
        for st in ("s0", "s1", "s2", "s3", "s4", "s5", "dead"):
            lines.append(f"    [ ({c}.nul && st{t}.{st}) => st{t+1}.{st} ]")
        lines.append(f"    [ (!{c}.nul && st{t}.s0) => (({az} => st{t+1}.s1) && (!{az} => st{t+1}.dead)) ]")
        lines.append(f"    [ (!{c}.nul && st{t}.s1) => (({az} => st{t+1}.s1) && ({c}.sp => st{t+1}.s2) && ({c}.comma => st{t+1}.s3)) ]")
        lines.append(f"    [ (!{c}.nul && st{t}.s2) => (({c}.sp => st{t+1}.s2) && ({c}.comma => st{t+1}.s3) && ({az} => st{t+1}.dead)) ]")
        lines.append(f"    [ (!{c}.nul && st{t}.s3) => (({az} => st{t+1}.s4) && (!{az} => st{t+1}.dead)) ]")
        lines.append(f"    [ (!{c}.nul && st{t}.s4) => (({az} => st{t+1}.s4) && ({c}.sp => st{t+1}.s5) && ({c}.comma => st{t+1}.s3)) ]")
        lines.append(f"    [ (!{c}.nul && st{t}.s5) => (({c}.sp => st{t+1}.s5) && ({c}.comma => st{t+1}.s3) && ({az} => st{t+1}.dead)) ]")
        lines.append(f"    [ (!{c}.nul && st{t}.dead) => st{t+1}.dead ]")
    lines.append(f"    [ st{max_len}.s4 || st{max_len}.s5 ]")
    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "klee-odd-9bit-00.cfr": render_klee_div3(False, "two-zeros"),
        "klee-odd-9bit-end0-unsat.cfr": render_klee_div3(False, "end-zero"),
        "klee-full-9bit-end0-sat.cfr": render_klee_div3(True, "end-zero"),
        "months.cfr": render_months(),
        "month-num.cfr": render_month_num(),
        "month-num-zero.cfr": render_month_num_zero(),
        "ampm-time.cfr": render_ampm_time(),
        "date-dash.cfr": render_date(False, False, False, "SSBE 6.2.9: [0123][0-9]-(Jan|...|Dec)-(19|20)[0-9]{2}."),
        "date-optdash.cfr": render_date(True, False, False, "SSBE 6.2.10: [0123][0-9]-?(Jan|...|Dec)-?(19|20)[0-9]{2}."),
        "date-either-dash.cfr": render_date(False, True, False, "SSBE 6.2.11: DD-Mon-YYYY | YYYY-Mon-DD (mandatory dash)."),
        "date-either-optdash.cfr": render_date(True, True, False, "SSBE 6.2.12: DD-?Mon-?YYYY | YYYY-?Mon-?DD (optional dashes)."),
        "date-either-consistent.cfr": render_date(True, True, True, "SSBE 6.2.12 Clafer refinement: consistent dashes (dash1 <=> dash2)."),
        "var-spaces.cfr": render_var_spaces(),
        "var-space-tab.cfr": render_var_space_tab(),
        "var-assign.cfr": render_var_assign(),
        "div3-dfa-8bit-accept.cfr": render_div3_dfa_8bit(False),
        "div3-dfa-8bit-equiv.cfr": render_div3_dfa_8bit(True),
        "div3-temporal-6-sat.cfr": render_div3_temporal([1, 1, 0], True),
        "div3-temporal-7-reject.cfr": render_div3_temporal([1, 1, 1], False),
        "div3-temporal-7-accept-unsat.cfr": render_div3_temporal([1, 1, 1], True),
        "config-cbmc-stage1.cfr": render_config_cbmc(1, 6),
        "config-cbmc-stage2.cfr": render_config_cbmc(2, 6),
        "config-cbmc-stage3.cfr": render_config_cbmc(3, 6),
        "config-cbmc-stage4-equiv.cfr": render_config_cbmc(4, 6),
        "csv-az-len5.cfr": render_csv_az(5),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
