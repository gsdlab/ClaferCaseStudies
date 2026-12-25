"""Generate Wave 6 extra Cellular Automata models (SSBE 21.1.2 20x20 SL2/SL3 & 21.2 unwrapped/periods)."""
from __future__ import annotations

from pathlib import Path


def render_gol_still_nxn(n: int, chunk_len: int | None, comment: str) -> str:
    # Mirrors CA/GoL/SL2.py (non-empty rows & cols) and SL3.py (+ chunk density).
    # Uses exact integer neighbor counts via (if cell then 1 else 0) sum <= 8!
    lines = [
        "//# OPTIONS --minint=0 --maxint=8",
        f"// {comment}",
        "StillLife",
    ]
    for r in range(n):
        for c in range(n):
            lines.append(f"    c_{r}_{c} ?")

    def nbr_sum(r: int, c: int) -> str:
        terms = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < n and 0 <= nc < n:
                    terms.append(f"(if c_{nr}_{nc} then 1 else 0)")
        return " + ".join(terms) if terms else "0"

    # Interior still-life rule: live cell has 2 or 3 neighbors; dead cell does NOT have 3 neighbors.
    for r in range(n):
        for c in range(n):
            s = nbr_sum(r, c)
            lines.append(f"    [ c_{r}_{c} => (({s}) = 2 || ({s}) = 3) ]")
            lines.append(f"    [ !c_{r}_{c} => (({s}) != 3) ]")

    # Zero-border outer halo rule (SL2.py lines 23-33): no dead cell at r=-1, r=n, c=-1, c=n may have 3 live neighbors!
    # A halo cell adjacent to a 3-cell border run has 3 neighbors iff all 3 adjacent border cells are live.
    for c in range(n - 2):
        lines.append(f"    [ !(c_0_{c} && c_0_{c+1} && c_0_{c+2}) ]")
        lines.append(f"    [ !(c_{n-1}_{c} && c_{n-1}_{c+1} && c_{n-1}_{c+2}) ]")
    for r in range(n - 2):
        lines.append(f"    [ !(c_{r}_0 && c_{r+1}_0 && c_{r+2}_0) ]")
        lines.append(f"    [ !(c_{r}_{n-1} && c_{r+1}_{n-1} && c_{r+2}_{n-1}) ]")

    # Every row and every column has at least one live cell (SL2.py lines 36-43)
    for r in range(n):
        lines.append("    [ " + " || ".join(f"c_{r}_{c}" for c in range(n)) + " ]")
    for c in range(n):
        lines.append("    [ " + " || ".join(f"c_{r}_{c}" for r in range(n)) + " ]")

    if chunk_len is not None:
        # SL3.py lines 44-51: flatten row-major and partition into chunks of size `chunk_len`
        flat = [f"c_{r}_{c}" for r in range(n) for c in range(n)]
        for i in range(0, len(flat) - chunk_len + 1, chunk_len):
            chunk = flat[i : i + chunk_len]
            lines.append("    [ " + " || ".join(chunk) + " ]")
    return "\n".join(lines) + "\n"


def render_ca1d(rule: int, states: int, width: int, wrapped: bool, shifted: int,
                reversed_bits: bool, comment: str) -> str:
    # Mirrors CA/1D/1D_CA.py (both WRAPPED=False unwrapped and WRAPPED=True, arbitrary period STATES).
    bits = [bool((rule >> i) & 1) for i in range(8)]
    if reversed_bits:
        bits = list(reversed(bits))

    lines = [
        f"// {comment}",
        "CA1D",
    ]
    for st in range(states):
        for i in range(width):
            lines.append(f"    s_{st}_{i} ?")
    if not wrapped:
        for st in range(states):
            lines.append(f"    [ !s_{st}_0 && !s_{st}_{width-1} ]")

    def cell_trans(st: int, i: int, li: int, ri: int) -> str:
        l, m, r = f"s_{st-1}_{li}", f"s_{st-1}_{i}", f"s_{st-1}_{ri}"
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
            return f"!s_{st}_{i}"
        if len(on) == 8:
            return f"s_{st}_{i}"
        return f"s_{st}_{i} <=> ({' || '.join(on)})"

    for st in range(1, states):
        rng = range(width) if wrapped else range(1, width - 1)
        for i in rng:
            li = (i - 1) % width
            ri = (i + 1) % width
            lines.append(f"    [ {cell_trans(st, i, li, ri)} ]")

    # Non-empty & non-full states (1D_CA.py lines 69-71)
    for st in range(states):
        lines.append("    [ " + " || ".join(f"s_{st}_{i}" for i in range(width)) + " ]")
        lines.append("    [ " + " || ".join(f"!s_{st}_{i}" for i in range(width)) + " ]")

    # Periodicity / shift condition (1D_CA.py lines 74-89)
    rng = range(width) if wrapped else range(1, width - 1)
    for i in rng:
        if shifted == 0:
            j = i
        elif shifted == 1:
            j = (i - 1) % width if wrapped else i - 1
        else:
            j = (i + 1) % width if wrapped else i + 1
        lines.append(f"    [ s_0_{i} <=> s_{states-1}_{j} ]")

    # Require genuine oscillation (state 0 != state 1) when states > 2
    if states > 2:
        lines.append("    [ " + " || ".join(f"(s_0_{i} <=> !s_1_{i})" for i in range(width)) + " ]")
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
