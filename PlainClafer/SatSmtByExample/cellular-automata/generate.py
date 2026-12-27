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


def _clamp_box(row_var, col_var, h, w):
    r_lo = f'(if {row_var} > 0 then {row_var} - 1 else 0)'
    r_hi = f'(if {row_var} + 1 < {h} then {row_var} + 1 else {h - 1})'
    c_lo = f'(if {col_var} > 0 then {col_var} - 1 else 0)'
    c_hi = f'(if {col_var} + 1 < {w} then {col_var} + 1 else {w - 1})'
    return f'r[{r_lo}..{r_hi}].c[{c_lo}..{c_hi}]'


def _halo_constraints(h, w, prefix=''):
    lines = []
    if w >= 3:
        lines += [
            f'for col in 0..{w - 3}',
            f'  [ {prefix}!(r[0].c[col] && r[0].c[col + 1] && r[0].c[col + 2]) ]',
            f'  [ {prefix}!(r[{h - 1}].c[col] && r[{h - 1}].c[col + 1] && r[{h - 1}].c[col + 2]) ]',
        ]
    if h >= 3:
        lines += [
            f'for row in 0..{h - 3}',
            f'  [ {prefix}!(r[row].c[0] && r[row + 1].c[0] && r[row + 2].c[0]) ]',
            f'  [ {prefix}!(r[row].c[{w - 1}] && r[row + 1].c[{w - 1}] && r[row + 2].c[{w - 1}]) ]',
        ]
    return lines


def render_gol_reverse(target_rows, infinite_border=False):
    h, w = len(target_rows), len(target_rows[0])
    ph, pw = (h + 2, w + 2) if infinite_border else (h, w)
    lines = [
        '//# OPTIONS --minint=0 --maxint=10',
        f'r[{ph}]',
        f'  c[{pw}] ?',
    ]
    for row in range(h):
        for col in range(w):
            pr, pc = (row + 1, col + 1) if infinite_border else (row, col)
            r_lo, r_hi = max(0, pr - 1), min(ph - 1, pr + 1)
            c_lo, c_hi = max(0, pc - 1), min(pw - 1, pc + 1)
            box = f'#r[{r_lo}..{r_hi}].c[{c_lo}..{c_hi}]'
            cell = f'r[{pr}].c[{pc}]'
            alive = target_rows[row][col] in ('*', 'O')
            # 3x3 box includes cell itself: 3 neighbors (dead) or 2..3 neighbors (live)
            # iff (box = 3) || (cell && box = 4).
            if alive:
                lines.append(f'[ {box} = 3 || ({cell} && {box} = 4) ]')
            else:
                lines.append(f'[ !({box} = 3 || ({cell} && {box} = 4)) ]')
    if not infinite_border:
        lines.extend(_halo_constraints(h, w))
    return '\n'.join(lines) + '\n'


def render_gol_reverse_temporal(target_rows):
    """Two-state temporal GoL reversal: state 0 is predecessor, state 1 loops at target."""
    h, w = len(target_rows), len(target_rows[0])
    box = _clamp_box('row', 'col', h, w)
    lines = [
        '//# OPTIONS --minint=0 --maxint=10',
        'xor phase',
        '  initial start --> goal',
        '  goal --> goal',
        f'final r[{h}]',
        f'  c[{w}] ?',
        f'for row in 0..{h - 1}',
        f'  for col in 0..{w - 1}',
        f'    [ phase.start => (X r[row].c[col] <=> (#{box} = 3 || (r[row].c[col] && #{box} = 4))) ]',
    ]
    lines.extend(_halo_constraints(h, w, prefix='phase.start => '))
    for row in range(h):
        for col in range(w):
            cell = f'r[{row}].c[{col}]'
            if target_rows[row][col] in ('*', 'O'):
                lines.append(f'[ phase.goal => {cell} ]')
            else:
                lines.append(f'[ phase.goal => no {cell} ]')
    return '\n'.join(lines) + '\n'


def render_gol_still(h, w, optimize=False):
    maxint = max(10, h * w + 2)
    box = _clamp_box('row', 'col', h, w)
    lines = [f'//# OPTIONS --minint=0 --maxint={maxint}']
    if optimize:
        lines.append('abstract Live')
    lines += [
        f'r[{h}]',
        f'  c[{w}] : Live ?' if optimize else f'  c[{w}] ?',
        f'for row in 0..{h - 1}',
        f'  for col in 0..{w - 1}',
        f'    [ r[row].c[col] <=> (#{box} = 3 || (r[row].c[col] && #{box} = 4)) ]',
    ]
    lines.extend(_halo_constraints(h, w))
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
    """Unrolled static 1D wrapped CA over indexed states s[T] and cells c[W]."""
    num_states = steps if shifted == 0 else steps + 1
    rhs = _rule_expr(
        wolfram_rule,
        f's[t].c[(i + {width - 1}) % {width}]',
        's[t].c[i]',
        f's[t].c[(i + 1) % {width}]',
    )
    nxt_expr = f'(t + 1) % {steps}' if shifted == 0 else 't + 1'
    lines = [
        '//# OPTIONS --minint=0 --maxint=20',
        f's[{num_states}]',
        f'  c[{width}] ?',
        '  [ some c ]',
        '  [ !(' + ' && '.join(f'c[{i}]' for i in range(width)) + ') ]',
        f'for t in 0..{steps - 1}',
        f'  for i in 0..{width - 1}',
        f'    [ s[{nxt_expr}].c[i] <=> ({rhs}) ]',
    ]
    if shifted in (1, 2):
        delta = width - 1 if shifted == 1 else 1
        lines += [
            f'for i in 0..{width - 1}',
            f'  [ s[0].c[i] <=> s[{steps}].c[(i + {delta}) % {width}] ]',
        ]
    return '\n'.join(lines) + '\n'


def render_ca1d_temporal(wolfram_rule, period, width=15):
    """Temporal lasso 1D wrapped CA with exact cyclic tick enforcing loop=0 at --tl period."""
    rhs = _rule_expr(
        wolfram_rule,
        f'tape.c[(i + {width - 1}) % {width}]',
        'tape.c[i]',
        f'tape.c[(i + 1) % {width}]',
    )
    lines = [
        '//# OPTIONS --minint=0 --maxint=20',
        'xor tick',
    ]
    for t in range(period):
        nxt = (t + 1) % period
        prefix = 'initial ' if t == 0 else ''
        lines.append(f'  {prefix}t{t} --> t{nxt}')
    lines += [
        'final tape',
        f'  c[{width}] ?',
        '[ some tape.c ]',
        '[ !(' + ' && '.join(f'tape.c[{i}]' for i in range(width)) + ') ]',
        f'for i in 0..{width - 1}',
        f'  [ X tape.c[i] <=> ({rhs}) ]',
    ]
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
