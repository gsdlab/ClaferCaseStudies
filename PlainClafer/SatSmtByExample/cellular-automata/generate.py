"""Generate static and temporal Clafer models for Chapter 21 (Cellular Automata)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DIAMOND = (
    ' * ',
    '* *',
    ' * ',
)

INVADER = (
    '             ',
    '   *     *   ',
    '    *   *    ',
    '   *******   ',
    '  ** *** **  ',
    ' *********** ',
    ' * ******* * ',
    ' * *     * * ',
    '    ** **    ',
    '             ',
)

# 9x11 Steven Eker Garden of Eden from CA/GoL/eden.py
EDEN = (
    '..OO.OOO.O.',
    '.O..O.O.O..',
    'O.OOO..OOO.',
    '.O.O.O..O.O',
    '.OOO..OO..O',
    'OO...OO..O.',
    'O.O.O.OOO..',
    'O..O.O..O..',
    '.OOO..OOOO.',
)

# Satisfiable 9x11 target (2x2 block in center) for Eden consistency check before UNSAT.
EDEN_CONSISTENT = tuple(
    '....OO.....' if r in (4, 5) else '...........'
    for r in range(9)
)


def _neighbors(r, c, h, w):
    out = []
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            nr, nc = r + dr, c + dc
            if 0 <= nr < h and 0 <= nc < w:
                out.append(f'r{nr}.c{nc}')
    return out


def _union(names):
    return ' ++ '.join(names)


def render_gol_reverse(target_rows, infinite_border=False):
    h, w = len(target_rows), len(target_rows[0])
    ph, pw = (h + 2, w + 2) if infinite_border else (h, w)
    lines = ['//# OPTIONS --minint=0 --maxint=10']
    for r in range(ph):
        lines.append(f'r{r}')
        for c in range(pw):
            lines.append(f'  c{c} ?')
    # Target cells
    for r in range(h):
        for c in range(w):
            pr, pc = (r + 1, c + 1) if infinite_border else (r, c)
            nbs = _neighbors(pr, pc, ph, pw)
            cnt = f'#({_union(nbs)})'
            cell = f'r{pr}.c{pc}'
            alive = target_rows[r][c] in ('*', 'O')
            if alive:
                lines.append(f'[ {cnt} = 3 || ({cell} && {cnt} = 2) ]')
            else:
                lines.append(f'[ !({cnt} = 3 || ({cell} && {cnt} = 2)) ]')
    if not infinite_border:
        # Source zero-border rule: cells immediately outside the HxW box must stay dead.
        border_coords = (
            [(r, c) for r in (-1, h) for c in range(-1, w + 1)]
            + [(r, c) for c in (-1, w) for r in range(0, h)]
        )
        for r, c in border_coords:
            nbs = _neighbors(r, c, h, w)
            if len(nbs) >= 3:
                lines.append(f'[ #({_union(nbs)}) != 3 ]')
    return '\n'.join(lines) + '\n'


def render_gol_reverse_temporal(target_rows):
    """Two-state temporal GoL reversal: state 0 is predecessor, state 1 loops at target."""
    h, w = len(target_rows), len(target_rows[0])
    lines = [
        '//# OPTIONS --minint=0 --maxint=10',
        'xor phase',
        '  initial start --> goal',
        '  goal --> goal',
    ]
    for r in range(h):
        lines.append(f'final r{r}')
        for c in range(w):
            lines.append(f'  c{c} ?')
    # State 0 -> State 1 GoL transition rules (scoped to phase.before via implication)
    for r in range(h):
        for c in range(w):
            nbs = _neighbors(r, c, h, w)
            cnt = f'#({_union(nbs)})'
            cell = f'r{r}.c{c}'
            lines.append(f'[ phase.start => (X {cell} <=> ({cnt} = 3 || ({cell} && {cnt} = 2))) ]')
    border_coords = (
        [(r, c) for r in (-1, h) for c in range(-1, w + 1)]
        + [(r, c) for c in (-1, w) for r in range(0, h)]
    )
    for r, c in border_coords:
        nbs = _neighbors(r, c, h, w)
        if len(nbs) >= 3:
            lines.append(f'[ phase.start => #({_union(nbs)}) != 3 ]')
    # State 1 (and absorbing loop): grid equals target_rows
    for r in range(h):
        for c in range(w):
            cell = f'r{r}.c{c}'
            if target_rows[r][c] in ('*', 'O'):
                lines.append(f'[ phase.goal => {cell} ]')
            else:
                lines.append(f'[ phase.goal => no {cell} ]')
    return '\n'.join(lines) + '\n'


def render_gol_still(h, w, optimize=False):
    maxint = max(10, h * w + 2)
    lines = [f'//# OPTIONS --minint=0 --maxint={maxint}']
    if optimize:
        lines.append('abstract Live')
    for r in range(h):
        lines.append(f'r{r}')
        for c in range(w):
            lines.append(f'  c{c} : Live ?' if optimize else f'  c{c} ?')
    for r in range(h):
        for c in range(w):
            nbs = _neighbors(r, c, h, w)
            cnt = f'#({_union(nbs)})'
            cell = f'r{r}.c{c}'
            lines.append(f'[ {cell} <=> ({cnt} = 3 || ({cell} && {cnt} = 2)) ]')
    border_coords = (
        [(r, c) for r in (-1, h) for c in range(-1, w + 1)]
        + [(r, c) for c in (-1, w) for r in range(0, h)]
    )
    for r, c in border_coords:
        nbs = _neighbors(r, c, h, w)
        if len(nbs) >= 3:
            lines.append(f'[ #({_union(nbs)}) != 3 ]')
    if optimize:
        lines.append('<< maximize #Live >>')
    return '\n'.join(lines) + '\n'


def _rule_expr(wolfram_rule, left, center, right):
    clauses = []
    for k in range(8):
        if (wolfram_rule >> k) & 1:
            l = left if (k >> 2) & 1 else f'no {left}'
            c = center if (k >> 1) & 1 else f'no {center}'
            r = right if k & 1 else f'no {right}'
            clauses.append(f'({l} && {c} && {r})')
    return ' || '.join(clauses) if clauses else '1 = 0'


def render_ca1d_static(wolfram_rule, steps, width=15, shifted=0):
    """Unrolled static 1D wrapped CA over states s0..s{steps} with non-empty/non-full guard."""
    lines = ['//# OPTIONS --minint=0 --maxint=20']
    # steps+1 states when shifted != 0; when shifted == 0, s{steps} == s0 so only s0..s{steps-1}
    num_states = steps if shifted == 0 else steps + 1
    for t in range(num_states):
        lines.append(f's{t}')
        for i in range(width):
            lines.append(f'  c{i} ?')
        all_cells = _union([f's{t}.c{i}' for i in range(width)])
        lines.append(f'[ some ({all_cells}) ]')
        lines.append(f'[ !(' + ' && '.join(f's{t}.c{i}' for i in range(width)) + ') ]')
    for t in range(steps):
        nxt = (t + 1) % steps if shifted == 0 else t + 1
        for i in range(width):
            left = f's{t}.c{(i - 1) % width}'
            center = f's{t}.c{i}'
            right = f's{t}.c{(i + 1) % width}'
            rhs = _rule_expr(wolfram_rule, left, center, right)
            lines.append(f'[ s{nxt}.c{i} <=> ({rhs}) ]')
    if shifted in (1, 2):
        # Match 1D_CA.py lines 86-89:
        # SHIFTED=1: S[0][i] == S[steps][(i - 1) % width]
        # SHIFTED=2: S[0][i] == S[steps][(i + 1) % width]
        delta = -1 if shifted == 1 else 1
        for i in range(width):
            lines.append(f'[ s0.c{i} <=> s{steps}.c{(i + delta) % width} ]')
    return '\n'.join(lines) + '\n'


def render_ca1d_temporal(wolfram_rule, period, width=15):
    """Temporal lasso 1D wrapped CA with exact cyclic tick enforcing loop=0 at --tl period."""
    lines = [
        '//# OPTIONS --minint=0 --maxint=20',
        'xor tick',
    ]
    for t in range(period):
        nxt = (t + 1) % period
        prefix = 'initial ' if t == 0 else ''
        lines.append(f'  {prefix}t{t} --> t{nxt}')
    lines.append('final tape')
    for i in range(width):
        lines.append(f'  c{i} ?')
    # Non-empty and non-full in every state (implicit G).
    lines.append('[ ' + ' || '.join(f'tape.c{i}' for i in range(width)) + ' ]')
    lines.append('[ !(' + ' && '.join(f'tape.c{i}' for i in range(width)) + ') ]')
    for i in range(width):
        left = f'tape.c{(i - 1) % width}'
        center = f'tape.c{i}'
        right = f'tape.c{(i + 1) % width}'
        rhs = _rule_expr(wolfram_rule, left, center, right)
        lines.append(f'[ X tape.c{i} <=> ({rhs}) ]')
    return '\n'.join(lines) + '\n'


def bitrev8(n):
    return sum(((n >> i) & 1) << (7 - i) for i in range(8))


def models():
    return {
        'gol-reverse-diamond.cfr': render_gol_reverse(DIAMOND, False),
        'gol-reverse-diamond-temporal.cfr': render_gol_reverse_temporal(DIAMOND),
        'gol-reverse-invader.cfr': render_gol_reverse(INVADER, False),
        'gol-eden-source.cfr': render_gol_reverse(EDEN, False),
        'gol-eden-source-consistent.cfr': render_gol_reverse(EDEN_CONSISTENT, False),
        'gol-eden-infinite.cfr': render_gol_reverse(EDEN, True),
        'gol-eden-infinite-consistent.cfr': render_gol_reverse(EDEN_CONSISTENT, True),
        'gol-still-3x3.cfr': render_gol_still(3, 3, False),
        'gol-still-4x4.cfr': render_gol_still(4, 4, False),
        'gol-still-max-4x4.cfr': render_gol_still(4, 4, True),
        'gol-still-max-5x5.cfr': render_gol_still(5, 5, True),
        'ca1d-rule90-p3-static.cfr': render_ca1d_static(90, 3, 15, 0),
        'ca1d-rule90-p3-temporal.cfr': render_ca1d_temporal(90, 3, 15),
        'ca1d-rule30-source-shift1.cfr': render_ca1d_static(bitrev8(30), 3, 15, 1),
        'ca1d-rule30-wolfram-shift1.cfr': render_ca1d_static(30, 3, 15, 1),
        'ca1d-rule110-source-p3-static.cfr': render_ca1d_static(bitrev8(110), 3, 15, 0),
        'ca1d-rule110-source-p3-temporal.cfr': render_ca1d_temporal(bitrev8(110), 3, 15),
        'ca1d-rule110-wolfram-p3-static.cfr': render_ca1d_static(110, 3, 15, 0),
        'ca1d-rule110-wolfram-p3-temporal.cfr': render_ca1d_temporal(110, 3, 15),
    }


if __name__ == '__main__':
    for name, text in models().items():
        (ROOT / name).write_text(text)
    print(f'Generated {len(models())} cellular-automata models in {ROOT}')
