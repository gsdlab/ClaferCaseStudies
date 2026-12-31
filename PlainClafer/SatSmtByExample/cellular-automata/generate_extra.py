"""Generate Wave 6 extra Cellular Automata models (SSBE 21.1.2 20x20 SL2/SL3 & 21.2 unwrapped/periods)."""
from __future__ import annotations

from pathlib import Path


def render_gol_still_nxn(n: int, chunk_len: int | None, comment: str) -> str:
    # Mirrors CA/GoL/SL2.py (non-empty rows & cols) and SL3.py (+ chunk density)
    # using compile-time 2D indexed sequence c[N][N] and clamped 3x3 neighborhood slices.
    # Because the 3x3 slice includes c[r][col] itself, live cell has 2..3 neighbors iff
    # 3x3 count is 3..4, and dead cell avoids 3 neighbors iff 3x3 count != 3.
    lines = [
        "//# OPTIONS --minint=0 --maxint=9",
        f"// {comment}",
        "StillLife",
        f"    c[{n}][{n}] ?",
        f"    for r in 0..{n - 1}",
        f"        for col in 0..{n - 1}",
        f"            [ c[r][col] => (#c[(if r > 0 then r - 1 else 0)..(if r + 1 < {n} then r + 1 else {n - 1})][(if col > 0 then col - 1 else 0)..(if col + 1 < {n} then col + 1 else {n - 1})] = 3 || #c[(if r > 0 then r - 1 else 0)..(if r + 1 < {n} then r + 1 else {n - 1})][(if col > 0 then col - 1 else 0)..(if col + 1 < {n} then col + 1 else {n - 1})] = 4) ]",
        f"            [ !c[r][col] => #c[(if r > 0 then r - 1 else 0)..(if r + 1 < {n} then r + 1 else {n - 1})][(if col > 0 then col - 1 else 0)..(if col + 1 < {n} then col + 1 else {n - 1})] != 3 ]",
        f"    for k in 0..{n - 3}",
        "        [ !(c[0][k] && c[0][k + 1] && c[0][k + 2]) ]",
        f"        [ !(c[{n - 1}][k] && c[{n - 1}][k + 1] && c[{n - 1}][k + 2]) ]",
        "        [ !(c[k][0] && c[k + 1][0] && c[k + 2][0]) ]",
        f"        [ !(c[k][{n - 1}] && c[k + 1][{n - 1}] && c[k + 2][{n - 1}]) ]",
        f"    for r in 0..{n - 1}",
        "        [ some c[r][*] ]",
        f"    for col in 0..{n - 1}",
        "        [ some c[*][col] ]",
    ]
    if chunk_len is not None:
        num_chunks = (n * n) // chunk_len
        chunk_terms = " || ".join(
            f"c[({chunk_len} * idx + {off}) / {n}][({chunk_len} * idx + {off}) % {n}]"
            for off in range(chunk_len)
        )
        lines += [
            f"    for idx in 0..{num_chunks - 1}",
            f"        [ {chunk_terms} ]",
        ]
    return "\n".join(lines) + "\n"


def render_ca1d(rule: int, states: int, width: int, wrapped: bool, shifted: int,
                reversed_bits: bool, comment: str) -> str:
    # Mirrors CA/1D/1D_CA.py using compile-time 2D indexed sequence s[STATES][WIDTH] and for loops.
    bits = [bool((rule >> i) & 1) for i in range(8)]
    if reversed_bits:
        bits = list(reversed(bits))

    def cell_trans(li_expr: str, ri_expr: str) -> str:
        l, m, r = f"s[st - 1][{li_expr}]", "s[st - 1][i]", f"s[st - 1][{ri_expr}]"
        on = []
        for idx in range(8):
            if bits[idx]:
                lits = [
                    l if (idx & 4) else f"!{l}",
                    m if (idx & 2) else f"!{m}",
                    r if (idx & 1) else f"!{r}",
                ]
                on.append("(" + " && ".join(lits) + ")")
        if not on:
            return "!s[st][i]"
        if len(on) == 8:
            return "s[st][i]"
        return f"s[st][i] <=> ({' || '.join(on)})"

    lines = [
        f"// {comment}",
        "CA1D",
        f"    s[{states}][{width}] ?",
    ]
    if not wrapped:
        lines += [
            f"    for st in 0..{states - 1}",
            f"        [ !s[st][0] && !s[st][{width - 1}] ]",
        ]
        i_lo, i_hi = 1, width - 2
        li_expr, ri_expr = "i - 1", "i + 1"
    else:
        i_lo, i_hi = 0, width - 1
        li_expr, ri_expr = f"(i + {width - 1}) % {width}", f"(i + 1) % {width}"

    lines += [
        f"    for st in 1..{states - 1}",
        f"        for i in {i_lo}..{i_hi}",
        f"            [ {cell_trans(li_expr, ri_expr)} ]",
        f"    for st in 0..{states - 1}",
        "        [ some s[st][*] ]",
        "        [ !(" + " && ".join(f"s[st][{i}]" for i in range(width)) + ") ]",
    ]

    if shifted == 0:
        j_expr = "i"
    elif shifted == 1:
        j_expr = f"(i + {width - 1}) % {width}" if wrapped else "i - 1"
    else:
        j_expr = f"(i + 1) % {width}" if wrapped else "i + 1"

    lines += [
        f"    for i in {i_lo}..{i_hi}",
        f"        [ s[0][i] <=> s[{states - 1}][{j_expr}] ]",
    ]
    if states > 2:
        lines.append("    [ " + " || ".join(f"(s[0][{i}] <=> !s[1][{i}])" for i in range(width)) + " ]")
    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "gol-still-20x20-sl2.cfr": render_gol_still_nxn(
            20, None,
            "SSBE 21.1.2 (SL2.py): 20x20 Game of Life still life with every row and column non-empty.",
        ),
        "gol-still-20x20-sl3.cfr": render_gol_still_nxn(
            20, 3,
            "SSBE 21.1.2 (SL3.py): 20x20 dense Game of Life still life (non-empty rows/cols + 3-cell chunks).",
        ),
        "ca1d-unwrapped-rule90-p3-unsat.cfr": render_ca1d(
            90, 3, 15, False, 0, False,
            "SSBE 21.2 (1D_CA.py WRAPPED=False): Rule 90 unwrapped zero-border period-2 oscillator is UNSAT on width 15.",
        ),
        "ca1d-unwrapped-rule110-p3.cfr": render_ca1d(
            110, 3, 15, False, 0, False,
            "SSBE 21.2 (1D_CA.py WRAPPED=False): Rule 110 unwrapped zero-border period-2 oscillator (width 15).",
        ),
        "ca1d-unwrapped-rule51-p3.cfr": render_ca1d(
            51, 3, 15, False, 0, False,
            "SSBE 21.2 (1D_CA.py WRAPPED=False): Rule 51 unwrapped zero-border period-2 oscillator (width 15).",
        ),
        "ca1d-wrapped-rule184-p4.cfr": render_ca1d(
            184, 4, 15, True, 0, False,
            "SSBE 21.2 (1D_CA.py WRAPPED=True, STATES=4): Rule 184 period-3 wrapped cycle on width 15.",
        ),
        "ca1d-wrapped-rule110-p4-src.cfr": render_ca1d(
            110, 4, 15, True, 0, True,
            "SSBE 21.2 (1D_CA.py source reversed-bits Rule 110 -> Wolfram Rule 118): period-3 wrapped cycle.",
        ),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
