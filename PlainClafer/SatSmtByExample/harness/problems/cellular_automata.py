"""Independent Game of Life and 1D CA simulation oracles and strict decoders."""
from functools import lru_cache
from pathlib import Path
from harness.common import named, require

DIAMOND = (' * ', '* *', ' * ')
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

PRINTED_1D = {
    'rule90-p3': ('..*.**..**.*...', '.*..******..*..', '*.***....***.*.'),
    'rule110-source-p3': ('*...**.****...*', '**.*.**...**.*.', '.****.**.*.****'),
    'rule30-source-shift1': (
        '**..***..***..*', '.**.*.**.*.**.*', '****.****.****.', '*..***..***..**',
    ),
}


def bitrev8(n):
    return sum(((n >> i) & 1) << (7 - i) for i in range(8))


def parse_grid(rows):
    return tuple(tuple(1 if ch in ('*', 'O') else 0 for ch in row) for row in rows)


def gol_step(grid, check_border=True):
    """Advance GoL one generation with dead cells outside grid."""
    h, w = len(grid), len(grid[0])

    def at(r, c):
        return grid[r][c] if 0 <= r < h and 0 <= c < w else 0

    nxt = tuple(
        tuple(
            1 if (nb := sum(at(r + dr, c + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if dr or dc)) == 3
            or (at(r, c) and nb == 2) else 0
            for c in range(w)
        )
        for r in range(h)
    )
    if not check_border:
        return nxt, False
    border_alive = any(
        sum(at(r + dr, c + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if dr or dc) == 3
        for r in range(-1, h + 1)
        for c in range(-1, w + 1)
        if not (0 <= r < h and 0 <= c < w)
    )
    return nxt, border_alive


def gol_step_inner(padded_grid):
    """Advance an (H+2)x(W+2) predecessor grid and return the inner HxW next state."""
    ph, pw = len(padded_grid), len(padded_grid[0])
    h, w = ph - 2, pw - 2
    return tuple(
        tuple(
            1 if (nb := sum(padded_grid[r + 1 + dr][c + 1 + dc]
                            for dr in (-1, 0, 1) for dc in (-1, 0, 1) if dr or dc)) == 3
            or (padded_grid[r + 1][c + 1] and nb == 2) else 0
            for c in range(w)
        )
        for r in range(h)
    )


def d4_canonical(grid):
    h, w = len(grid), len(grid[0])
    require(h == w, 'D4 canonicalization requires a square grid')

    def rot(g):
        return tuple(tuple(g[h - 1 - c][r] for c in range(h)) for r in range(w))

    def flip(g):
        return tuple(tuple(reversed(row)) for row in g)

    variants = []
    cur = grid
    for _ in range(4):
        variants.append(cur)
        variants.append(flip(cur))
        cur = rot(cur)
    return min(variants)


@lru_cache(maxsize=None)
def gol_reverse_small(target_rows):
    target = parse_grid(target_rows)
    h, w = len(target), len(target[0])
    require(h * w <= 16, 'Exhaustive GoL predecessor search is limited to small grids')
    out = set()
    for mask in range(1 << (h * w)):
        grid = tuple(tuple((mask >> (r * w + c)) & 1 for c in range(w)) for r in range(h))
        nxt, border = gol_step(grid, True)
        if not border and nxt == target:
            out.add(grid)
    return frozenset(out)


@lru_cache(maxsize=None)
def gol_still_small(h, w):
    require(h * w <= 16, 'Exhaustive still-life search is limited to small grids')
    out = set()
    for mask in range(1 << (h * w)):
        grid = tuple(tuple((mask >> (r * w + c)) & 1 for c in range(w)) for r in range(h))
        nxt, border = gol_step(grid, True)
        if not border and nxt == grid:
            out.add(grid)
    return frozenset(out)


def gol_live_count(grid):
    return sum(sum(row) for row in grid)


def step_1d(mask, width, wolfram_rule):
    out = 0
    for i in range(width):
        l = (mask >> ((i - 1) % width)) & 1
        c = (mask >> i) & 1
        r = (mask >> ((i + 1) % width)) & 1
        if (wolfram_rule >> ((l << 2) | (c << 1) | r)) & 1:
            out |= (1 << i)
    return out


def parse_row_1d(text):
    return sum((1 << i) for i, ch in enumerate(text) if ch == '*')


@lru_cache(maxsize=None)
def ca1d_solutions(wolfram_rule, steps, width=15, shifted=0):
    require(1 <= width <= 16, 'Exhaustive 1D CA oracle is limited to small widths')
    full = (1 << width) - 1
    out = set()
    for m0 in range(1, full):
        trace = [m0]
        m = m0
        ok = True
        for _ in range(steps):
            m = step_1d(m, width, wolfram_rule)
            if m == 0 or m == full:
                ok = False
                break
            trace.append(m)
        if not ok:
            continue
        if shifted == 0:
            if trace[-1] == m0:
                out.add(tuple(trace[:-1]))
        else:
            delta = -1 if shifted == 1 else 1
            if all(((m0 >> i) & 1) == ((trace[-1] >> ((i + delta) % width)) & 1) for i in range(width)):
                out.add(tuple(trace))
    return frozenset(out)


def decode_gol_grid(instance, h, w):
    rows = named(instance['elements'])
    require(set(rows) == {f'r{r}' for r in range(h)}, 'GoL row structure changed')
    grid = []
    for r in range(h):
        row = rows[f'r{r}']
        require('value' not in row, 'GoL row must be an object')
        cells = named(row.get('elements', []))
        require(set(cells) <= {f'c{c}' for c in range(w)}, 'Unknown GoL cell')
        for cell in cells.values():
            require('value' not in cell and not cell.get('elements'), 'GoL cell must be plain presence')
        grid.append(tuple(1 if f'c{c}' in cells else 0 for c in range(w)))
    return tuple(grid)


def decode_gol_temporal(trace, target_rows):
    h, w = len(target_rows), len(target_rows[0])
    target = parse_grid(target_rows)
    states = trace.get('states', [])
    require(len(states) == 2 and trace.get('loop') == 1, 'Expected two-state absorbing temporal trace')
    grids = []
    for idx, expected_phase in ((0, 'start'), (1, 'goal')):
        roots = named(states[idx]['elements'])
        require(set(roots) == {'phase'} | {f'r{r}' for r in range(h)}, 'Temporal GoL root changed')
        phase_children = named(roots['phase'].get('elements', []))
        require(set(phase_children) == {expected_phase}, f'Expected phase.{expected_phase} at state {idx}')
        row_elems = {'elements': [roots[f'r{r}'] for r in range(h)]}
        grids.append(decode_gol_grid(row_elems, h, w))
    # Verify stable row object identities across states (final r0..r{h-1})
    uids0 = {e['ident']: e.get('uid') for e in states[0]['elements'] if e['ident'].startswith('r')}
    uids1 = {e['ident']: e.get('uid') for e in states[1]['elements'] if e['ident'].startswith('r')}
    require(uids0 == uids1, 'Temporal GoL row identities changed across states')
    require(grids[1] == target, 'Temporal GoL state 1 does not match target')
    nxt, border = gol_step(grids[0], True)
    require(not border and nxt == target, 'Temporal GoL state 0 does not step cleanly to target')
    return grids[0]


def decode_ca1d_static(instance, num_states, width, wolfram_rule, shifted):
    roots = named(instance['elements'])
    require(set(roots) == {f's{t}' for t in range(num_states)}, '1D CA state structure changed')
    masks = []
    full = (1 << width) - 1
    for t in range(num_states):
        st = roots[f's{t}']
        require('value' not in st, '1D CA state must be an object')
        cells = named(st.get('elements', []))
        require(set(cells) <= {f'c{i}' for i in range(width)}, 'Unknown 1D CA cell')
        for cell in cells.values():
            require('value' not in cell and not cell.get('elements'), '1D CA cell must be plain presence')
        mask = sum((1 << i) for i in range(width) if f'c{i}' in cells)
        require(0 < mask < full, '1D CA state must be non-empty and non-full')
        masks.append(mask)
    steps = num_states if shifted == 0 else num_states - 1
    for t in range(steps):
        nxt = (t + 1) % steps if shifted == 0 else t + 1
        require(step_1d(masks[t], width, wolfram_rule) == masks[nxt], '1D CA transition violated')
    if shifted in (1, 2):
        delta = -1 if shifted == 1 else 1
        require(all(((masks[0] >> i) & 1) == ((masks[-1] >> ((i + delta) % width)) & 1) for i in range(width)),
                '1D CA shift boundary violated')
    return tuple(masks)


def decode_ca1d_temporal(trace, period, width, wolfram_rule):
    states = trace.get('states', [])
    require(len(states) == period and trace.get('loop') == 0,
            f'Expected {period}-state cyclic lasso with loop=0')
    masks = []
    full = (1 << width) - 1
    tape_uid = None
    for t in range(period):
        roots = named(states[t]['elements'])
        require(set(roots) == {'tick', 'tape'}, 'Temporal 1D CA root changed')
        ticks = named(roots['tick'].get('elements', []))
        require(set(ticks) == {f't{t}'}, f'Expected tick.t{t} at state {t}')
        tape = roots['tape']
        if tape_uid is None:
            tape_uid = tape.get('uid')
        else:
            require(tape.get('uid') == tape_uid, 'Temporal 1D CA tape identity changed across states')
        cells = named(tape.get('elements', []))
        require(set(cells) <= {f'c{i}' for i in range(width)}, 'Unknown temporal 1D CA cell')
        for cell in cells.values():
            require('value' not in cell and not cell.get('elements'), 'Temporal 1D CA cell must be plain presence')
        mask = sum((1 << i) for i in range(width) if f'c{i}' in cells)
        require(0 < mask < full, 'Temporal 1D CA state must be non-empty and non-full')
        masks.append(mask)
    for t in range(period):
        require(step_1d(masks[t], width, wolfram_rule) == masks[(t + 1) % period],
                'Temporal 1D CA transition violated')
    return tuple(masks)


def check_case(encoding, root, temporary, run):
    model = root / encoding['model']
    header = f'//# OPTIONS --import="{model.as_posix()}"\n'
    kind = encoding['ca_case']

    def scenario(label, text, cap=2, complete=True):
        path = Path(temporary) / (encoding['id'] + '-' + label + '.cfr')
        path.write_text(header + text)
        return run(path, label, cap, complete)

    if kind == 'gol-reverse-diamond':
        rows = run(model, 'complete', 16, True)
        actual = {decode_gol_grid(r, 3, 3) for r in rows}
        require(actual == gol_reverse_small(DIAMOND), '3x3 diamond predecessors differ')
        require(not scenario('empty-predecessor', '[ no (r0.c0 ++ r0.c1 ++ r0.c2 ++ r1.c0 ++ r1.c1 ++ r1.c2 ++ r2.c0 ++ r2.c1 ++ r2.c2) ]\n'),
                'Empty predecessor cannot yield diamond')
    elif kind == 'gol-reverse-diamond-temporal':
        rows = run(model, 'complete', 16, True)
        actual = {decode_gol_temporal(r, DIAMOND) for r in rows}
        require(actual == gol_reverse_small(DIAMOND), 'Temporal 3x3 diamond predecessors differ')
        require(not scenario('empty-initial', '[ initially (no (r0.c0 ++ r0.c1 ++ r0.c2 ++ r1.c0 ++ r1.c1 ++ r1.c2 ++ r2.c0 ++ r2.c1 ++ r2.c2)) ]\n'),
                'Empty initial predecessor cannot yield diamond')
    elif kind == 'gol-reverse-invader':
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, 'Missing Space Invader predecessor witness')
        grid = decode_gol_grid(rows[0], 10, 13)
        nxt, border = gol_step(grid, True)
        require(not border and nxt == parse_grid(INVADER), 'Decoded Space Invader predecessor invalid')
        require(not scenario('empty-predecessor', '[ ' + ' && '.join(f'no r{r}.c{c}' for r in range(10) for c in range(13)) + ' ]\n'),
                'Empty 10x13 grid cannot produce Space Invader')
    elif kind in ('gol-eden-source', 'gol-eden-infinite'):
        infinite = kind == 'gol-eden-infinite'
        cons_model = root / encoding['consistency_model']
        ph, pw = (11, 13) if infinite else (9, 11)
        cons = run(cons_model, 'consistency', 1, False)
        require(len(cons) == 1, 'Eden consistency base must be satisfiable before trusting UNSAT')
        cgrid = decode_gol_grid(cons[0], ph, pw)
        if infinite:
            inner = gol_step_inner(cgrid)
            require(inner[4][4:6] == (1, 1) and inner[5][4:6] == (1, 1), 'Infinite consistency witness invalid')
        else:
            nxt, border = gol_step(cgrid, True)
            require(not border and nxt[4][4:6] == (1, 1) and nxt[5][4:6] == (1, 1), 'Source consistency witness invalid')
        rows = run(model, 'unsat', 2, True)
        require(not rows, 'Garden of Eden unexpectedly had a predecessor')
    elif kind in ('gol-still-3x3', 'gol-still-4x4'):
        n = 3 if kind == 'gol-still-3x3' else 4
        expected = gol_still_small(n, n)
        rows = run(model, 'complete', len(expected) + 2, True)
        actual = {decode_gol_grid(r, n, n) for r in rows}
        require(actual == expected, f'{n}x{n} still-life set differs')
        require(not scenario('single-live-cell',
                             '[ r0.c0 && ' + ' && '.join(f'no r{r}.c{c}' for r in range(n) for c in range(n) if (r, c) != (0, 0)) + ' ]\n'),
                'A lone live cell is not a still life')
    elif kind == 'gol-still-max-4x4':
        expected_all = gol_still_small(4, 4)
        best = max(gol_live_count(g) for g in expected_all)
        expected_opt = {g for g in expected_all if gol_live_count(g) == best}
        rows = run(model, 'complete', len(expected_opt) + 2, True)
        actual = {decode_gol_grid(r, 4, 4) for r in rows}
        require(actual == expected_opt, '4x4 max-density still-life optima differ')
        require(not scenario('above-optimum', f'[ #Live > {best} ]\n'), 'Exceeding 4x4 still-life optimum must be UNSAT')
    elif kind == 'gol-still-max-5x5':
        rows = run(model, 'optimal', 1, False)
        require(len(rows) == 1, 'Missing 5x5 max-density still-life witness')
        grid = decode_gol_grid(rows[0], 5, 5)
        nxt, border = gol_step(grid, True)
        require(not border and nxt == grid and gol_live_count(grid) == 16,
                '5x5 max-density still life must have 16 live cells')
        require(not scenario('above-optimum', '[ #Live > 16 ]\n'), 'Exceeding 5x5 still-life optimum (16) must be UNSAT')
    elif kind in ('ca1d-rule90-p3-static', 'ca1d-rule30-source-shift1', 'ca1d-rule30-wolfram-shift1',
                  'ca1d-rule110-source-p3-static', 'ca1d-rule110-wolfram-p3-static'):
        spec = {
            'ca1d-rule90-p3-static': (90, 3, 0, True, 'rule90-p3'),
            'ca1d-rule30-source-shift1': (bitrev8(30), 3, 1, True, 'rule30-source-shift1'),
            'ca1d-rule30-wolfram-shift1': (30, 3, 1, True, None),
            'ca1d-rule110-source-p3-static': (bitrev8(110), 3, 0, False, 'rule110-source-p3'),
            'ca1d-rule110-wolfram-p3-static': (110, 3, 0, True, None),
        }[kind]
        wrule, steps, shifted, complete, printed_key = spec
        num_states = steps if shifted == 0 else steps + 1
        expected = ca1d_solutions(wrule, steps, 15, shifted)
        if complete:
            rows = run(model, 'complete', max(2, len(expected) + 2), True)
            actual = {decode_ca1d_static(r, num_states, 15, wrule, shifted) for r in rows}
            require(actual == expected, f'{kind} solution set differs')
        else:
            rows = run(model, 'witness', 1, False)
            require(len(rows) == 1, f'Missing witness for {kind}')
            decoded = decode_ca1d_static(rows[0], num_states, 15, wrule, shifted)
            require(decoded in expected, f'Decoded {kind} witness not in oracle set')
        if printed_key:
            pmasks = tuple(parse_row_1d(s) for s in PRINTED_1D[printed_key])
            require(pmasks in expected, 'Printed 1D CA witness not in oracle set')
            bind = '[ ' + ' && '.join(
                (f's0.c{i}' if (pmasks[0] >> i) & 1 else f'no s0.c{i}') for i in range(15)
            ) + ' ]\n'
            wrows = scenario('printed', bind, 2, True)
            require(len(wrows) == 1 and decode_ca1d_static(wrows[0], num_states, 15, wrule, shifted) == pmasks,
                    f'Printed witness mismatch for {kind}')
    elif kind in ('ca1d-rule90-p3-temporal', 'ca1d-rule110-source-p3-temporal', 'ca1d-rule110-wolfram-p3-temporal'):
        spec = {
            'ca1d-rule90-p3-temporal': (90, 3, True, 'rule90-p3'),
            'ca1d-rule110-source-p3-temporal': (bitrev8(110), 3, False, 'rule110-source-p3'),
            'ca1d-rule110-wolfram-p3-temporal': (110, 3, True, None),
        }[kind]
        wrule, period, complete, printed_key = spec
        expected = ca1d_solutions(wrule, period, 15, 0)
        if complete:
            rows = run(model, 'complete', max(2, len(expected) + 2), True)
            actual = {decode_ca1d_temporal(r, period, 15, wrule) for r in rows}
            require(actual == expected, f'{kind} temporal solution set differs')
        else:
            rows = run(model, 'witness', 1, False)
            require(len(rows) == 1, f'Missing temporal witness for {kind}')
            decoded = decode_ca1d_temporal(rows[0], period, 15, wrule)
            require(decoded in expected, f'Decoded {kind} temporal witness not in oracle set')
        if printed_key:
            pmasks = tuple(parse_row_1d(s) for s in PRINTED_1D[printed_key])
            bind = '[ initially (' + ' && '.join(
                (f'tape.c{i}' if (pmasks[0] >> i) & 1 else f'no tape.c{i}') for i in range(15)
            ) + ') ]\n'
            wrows = scenario('printed', bind, 2, True)
            require(len(wrows) == 1 and decode_ca1d_temporal(wrows[0], period, 15, wrule) == pmasks,
                    f'Printed temporal witness mismatch for {kind}')
    else:
        raise ValueError(f'Unknown cellular-automata case: {kind}')
