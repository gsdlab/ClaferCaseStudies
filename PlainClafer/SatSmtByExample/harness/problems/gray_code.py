"""Independent Gray-code oracles, published witnesses, and strict static/temporal decoders."""
from functools import lru_cache
from pathlib import Path
from harness.common import named, require

# Published 4-bit balanced Gray code from book pp. 206-207 (MSB first as printed)
PRINTED_4 = (
    0b0101, 0b0001, 0b0011, 0b0010,
    0b1010, 0b1011, 0b1111, 0b1101,
    0b1001, 0b1000, 0b0000, 0b0100,
    0b1100, 0b1110, 0b0110, 0b0111,
)

# Published 5-bit and 6-bit tables from gray_code/SMT/5.txt and 6.txt
PUBLISHED_5 = (
    29, 31, 15, 11, 27, 26, 10, 14, 30, 22, 18, 19, 23, 7, 6, 2,
    3, 1, 5, 13, 12, 4, 0, 16, 17, 25, 9, 8, 24, 28, 20, 21,
)
PUBLISHED_6 = (
    59, 63, 62, 60, 56, 24, 8, 0, 2, 10, 42, 43, 41, 40, 44, 12,
    14, 6, 4, 5, 21, 53, 37, 36, 52, 48, 32, 34, 35, 51, 55, 54,
    22, 30, 26, 58, 50, 18, 16, 20, 28, 29, 13, 15, 11, 3, 19, 17,
    49, 33, 1, 9, 25, 27, 31, 23, 7, 39, 38, 46, 47, 45, 61, 57,
)


def popcount(x):
    return bin(x).count('1')


def validate_gray_code(seq, bits, changes_max=None, fix_zero=False):
    n = 1 << bits
    require(len(seq) == n, f'Expected {n} Gray-code rows')
    require(all(type(v) is int and 0 <= v < n for v in seq), 'Gray-code word out of range')
    require(len(set(seq)) == n, 'Gray-code words are not all distinct')
    if fix_zero:
        require(seq[0] == 0, 'Normalized Gray code must start at 0')
    counts = [0] * bits
    for i in range(n):
        diff = seq[i] ^ seq[(i + 1) % n]
        require(popcount(diff) == 1, f'Rows {i} and {(i + 1) % n} do not have Hamming distance 1')
        for b in range(bits):
            if (diff >> b) & 1:
                counts[b] += 1
    require(sum(counts) == n and all(c % 2 == 0 for c in counts), 'Cyclic Gray-code transitions invariant failed')
    if changes_max is not None:
        require(max(counts) <= changes_max, f'Bit change count {max(counts)} exceeds {changes_max}')
    return tuple(seq), tuple(counts)


@lru_cache(maxsize=None)
def gray_3_starting_zero():
    """Complete enumeration of all cyclic 3-bit Gray codes starting at 000."""
    out = []
    path = [0]
    used = {0}

    def dfs():
        if len(path) == 8:
            if popcount(path[-1] ^ path[0]) == 1:
                out.append(tuple(path))
            return
        cur = path[-1]
        for b in range(3):
            nxt = cur ^ (1 << b)
            if nxt not in used:
                used.add(nxt)
                path.append(nxt)
                dfs()
                path.pop()
                used.remove(nxt)

    dfs()
    return frozenset(out)


def decode_static(instance, bits, changes_max=None, fix_zero=False, has_val=True, has_max_var=False):
    n = 1 << bits
    roots = named(instance['elements'])
    expected_roots = {f'r_{i}' for i in range(n)} | ({'maxChanges'} if has_max_var else set())
    require(set(roots) == expected_roots, 'Gray-code root declarations changed')
    seq = []
    ch_rows = []
    for i in range(n):
        row = roots[f'r_{i}']
        require('value' not in row, 'Gray row must be an object')
        elems = named(row.get('elements', []))
        allowed = ({'val'} if has_val else set()) | {f'b_{b}' for b in range(bits)} | {f'ch_{b}' for b in range(bits)}
        require(set(elems) <= allowed, 'Unknown Gray row child')
        word = 0
        ch_mask = 0
        for b in range(bits):
            if f'b_{b}' in elems:
                require('value' not in elems[f'b_{b}'] and not elems[f'b_{b}'].get('elements'), 'Bit must be plain presence')
                word |= (1 << b)
            if f'ch_{b}' in elems:
                require('value' not in elems[f'ch_{b}'] and not elems[f'ch_{b}'].get('elements'), 'ch must be plain presence')
                ch_mask |= (1 << b)
        if has_val:
            require('val' in elems, 'Gray row missing val')
            val_node = elems['val']
            require(type(val_node.get('value')) is int and not val_node.get('elements'), 'Invalid row val')
            require(word == val_node['value'], f'Row {i} bit value {word} disagrees with val {val_node["value"]}')
        seq.append(word)
        ch_rows.append(ch_mask)
    seq_t, counts = validate_gray_code(seq, bits, changes_max, fix_zero)
    for i in range(n):
        require(ch_rows[i] == (seq_t[i] ^ seq_t[(i + 1) % n]), f'Row {i} ch flags disagree with cyclic XOR')
    if has_max_var:
        mc = roots['maxChanges']
        require(type(mc.get('value')) is int and not mc.get('elements'), 'Invalid maxChanges')
        require(mc['value'] >= max(counts), 'maxChanges below actual bit transition maximum')
        return seq_t, counts, mc['value']
    return seq_t, counts


def decode_temporal(trace, bits, changes_max, counter_kind='fsm', fix_zero=False):
    n = 1 << bits
    states = trace.get('states', [])
    require(len(states) == n and trace.get('loop') == 0, f'Expected {n}-state cyclic lasso with loop=0')
    seq = []
    ch_rows = []
    reg_uid = None
    running = [0] * bits
    allowed_reg = ({f'b_{b}' for b in range(bits)}
                   | {f'ch_{b}' for b in range(bits)}
                   | {f'c_{b}' for b in range(bits)})
    for t in range(n):
        roots = named(states[t]['elements'])
        require(set(roots) == {'tick', 'reg'}, 'Temporal Gray root changed')
        ticks = named(roots['tick'].get('elements', []))
        require(set(ticks) == {f't{t}'}, f'Expected tick.t{t} at state {t}')
        reg = roots['reg']
        if reg_uid is None:
            reg_uid = reg.get('uid')
        else:
            require(reg.get('uid') == reg_uid, 'Temporal Gray reg identity changed across states')
        elems = named(reg.get('elements', []))
        require(set(elems) <= allowed_reg, 'Unknown temporal Gray reg child')
        word = 0
        ch_mask = 0
        for b in range(bits):
            if f'b_{b}' in elems:
                require('value' not in elems[f'b_{b}'] and not elems[f'b_{b}'].get('elements'), 'Temporal bit must be plain')
                word |= (1 << b)
            if f'ch_{b}' in elems:
                require('value' not in elems[f'ch_{b}'] and not elems[f'ch_{b}'].get('elements'), 'Temporal ch must be plain')
                ch_mask |= (1 << b)
        require(popcount(ch_mask) == 1, 'Temporal Gray ch_mask must have Hamming weight 1')
        for b in range(bits):
            require(f'c_{b}' in elems, f'Missing temporal counter c_{b} at state {t}')
            c_node = elems[f'c_{b}']
            if counter_kind == 'fsm':
                c_states = named(c_node.get('elements', []))
                require(set(c_states) == {f'k{running[b]}'},
                        f'Temporal Gray FSM counter c{b} mismatch at state {t}: expected k{running[b]}, got {set(c_states)}')
            else:
                require(type(c_node.get('value')) is int and not c_node.get('elements') and c_node['value'] == running[b],
                        f'Temporal Gray integer counter c{b} mismatch at state {t}')
            if (ch_mask >> b) & 1:
                running[b] += 1
        seq.append(word)
        ch_rows.append(ch_mask)
    seq_t, counts = validate_gray_code(seq, bits, changes_max, fix_zero)
    require(tuple(running) == counts, 'Temporal Gray final counters disagree with actual changes')
    for t in range(n):
        require(ch_rows[t] == (seq_t[t] ^ seq_t[(t + 1) % n]), f'Temporal Gray ch flags mismatch at state {t}')
    return seq_t, counts


def _fix_bits_constraints(seq, bits, prefix='r'):
    lines = []
    for i, w in enumerate(seq):
        lits = [(f'{prefix}[{i}].b[{b}]' if (w >> b) & 1 else f'no {prefix}[{i}].b[{b}]') for b in range(bits)]
        lines.append('[ ' + ' && '.join(lits) + ' ]')
    return '\n'.join(lines) + '\n'


def _fix_temporal_constraints(seq, bits):
    lines = []
    for t, w in enumerate(seq):
        lits = [(f'reg.b[{b}]' if (w >> b) & 1 else f'!reg.b[{b}]') for b in range(bits)]
        lines.append(f'[ tick.t{t} => (' + ' && '.join(lits) + ') ]')
    return '\n'.join(lines) + '\n'


def check_case(encoding, root, temporary, run):
    model = root / encoding['model']
    header = f'//# OPTIONS --import="{model.as_posix()}"\n'
    kind = encoding['gray_case']

    def scenario(label, text, cap=2, complete=True):
        path = Path(temporary) / (encoding['id'] + '-' + label + '.cfr')
        path.write_text(header + text)
        return run(path, label, cap, complete)

    if kind == 'gray-3-all':
        expected = gray_3_starting_zero()
        rows = run(model, 'complete', len(expected) + 2, True)
        actual = {decode_static(r, 3, None, True, has_val=True)[0] for r in rows}
        require(actual == expected, '3-bit cyclic Gray-code enumeration differs')
        bound = 'for b in 0..2\n  [ #r[*].ch[b] <= 2 ]\n'
        require(not scenario('impossible-balance', bound), '3-bit Gray code cannot have <=2 changes per bit')
    elif kind == 'gray-4-balanced':
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, 'Missing 4-bit balanced Gray code witness')
        seq, counts = decode_static(rows[0], 4, 4, False, has_val=False)
        require(counts == (4, 4, 4, 4), '4-bit balanced Gray code must have (4,4,4,4) changes')
        pub_rows = scenario('published-4bit', _fix_bits_constraints(PRINTED_4, 4), cap=2, complete=True)
        require(len(pub_rows) == 1 and decode_static(pub_rows[0], 4, 4, False, has_val=False) == (PRINTED_4, (4, 4, 4, 4)),
                'Published 4-bit balanced Gray code witness (pp. 206-207) failed validation')
        # Direct constraint negative checks: two-bit jump and >4 changes on bit 0
        require(not scenario('two-bit-jump', '[ r[0].b[0] && no r[1].b[0] && r[0].b[1] && no r[1].b[1] ]\n'),
                'Adjacent Gray rows cannot flip two bits simultaneously')
        over5 = ' && '.join(f'r[{r}].ch[0]' for r in range(5))
        require(not scenario('exceed-balance', f'[ {over5} ]\n'),
                '4-bit balanced Gray code cannot exceed 4 changes on bit 0')
    elif kind == 'gray-4-optimize':
        rows = run(model, 'optimal', 1, False)
        require(len(rows) == 1, 'Missing 4-bit minimax Gray code witness')
        seq, counts, mc = decode_static(rows[0], 4, 4, True, has_val=True, has_max_var=True)
        require(mc == 4 and counts == (4, 4, 4, 4), '4-bit minimax Gray code optimum must be 4')
        require(not scenario('below-optimum', '[ maxChanges < 4 ]\n'),
                '4-bit Gray code cannot achieve maxChanges < 4')
    elif kind == 'gray-4-balanced-temporal':
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, 'Missing 16-state temporal FSM 4-bit balanced Gray code witness')
        seq, counts = decode_temporal(rows[0], 4, 4, counter_kind='fsm', fix_zero=False)
        require(counts == (4, 4, 4, 4), 'Temporal FSM 4-bit balanced Gray code must have (4,4,4,4) changes')
        pub_rows = scenario('published-4bit', _fix_temporal_constraints(PRINTED_4, 4), cap=2, complete=True)
        require(len(pub_rows) == 1 and decode_temporal(pub_rows[0], 4, 4, counter_kind='fsm', fix_zero=False) == (PRINTED_4, (4, 4, 4, 4)),
                'Published 4-bit witness rejected by temporal FSM model')
        require(not scenario('duplicate-start',
                             '[ initially (!reg.b[0] && !reg.b[1] && !reg.b[2] && !reg.b[3] && X (!reg.b[0] && !reg.b[1] && !reg.b[2] && !reg.b[3])) ]\n'),
                'Consecutive identical states must be rejected in temporal Gray code')
    elif kind == 'gray-4-balanced-temporal-let':
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, 'Missing 16-state temporal let 4-bit balanced Gray code witness')
        seq, counts = decode_temporal(rows[0], 4, 4, counter_kind='let', fix_zero=True)
        require(counts == (4, 4, 4, 4), 'Temporal let 4-bit balanced Gray code must have (4,4,4,4) changes')
        z_idx = PRINTED_4.index(0)
        rot4 = PRINTED_4[z_idx:] + PRINTED_4[:z_idx]
        pub_rows = scenario('published-4bit-rot0', _fix_temporal_constraints(rot4, 4), cap=2, complete=True)
        require(len(pub_rows) == 1 and decode_temporal(pub_rows[0], 4, 4, counter_kind='let', fix_zero=True) == (rot4, (4, 4, 4, 4)),
                'Rotated published 4-bit witness rejected by temporal let model')
        require(not scenario('duplicate-start',
                             '[ initially (!reg.b[0] && !reg.b[1] && !reg.b[2] && !reg.b[3] && X (!reg.b[0] && !reg.b[1] && !reg.b[2] && !reg.b[3])) ]\n'),
                'Consecutive identical states must be rejected in temporal let Gray code')
    elif kind == 'gray-5-balanced-bitwise':
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, 'Missing 5-bit bitwise balanced Gray code witness')
        decode_static(rows[0], 5, 8, False, has_val=False)
        pub_rows = scenario('published-5txt', _fix_bits_constraints(PUBLISHED_5, 5), cap=2, complete=True)
        require(len(pub_rows) == 1 and decode_static(pub_rows[0], 5, 8, False, has_val=False)[0] == PUBLISHED_5,
                'Published 5.txt witness rejected by bitwise model')
        require(not scenario('two-bit-jump', '[ r[0].b[0] && no r[1].b[0] && r[0].b[1] && no r[1].b[1] ]\n'),
                'Adjacent 5-bit Gray rows cannot flip two bits simultaneously')
        over9 = ' && '.join(f'r[{r}].ch[0]' for r in range(9))
        require(not scenario('exceed-balance', f'[ {over9} ]\n'),
                '5-bit balanced Gray code cannot exceed 8 changes on bit 0')
    elif kind == 'gray-5-balanced-values':
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, 'Missing 5-bit values balanced Gray code witness')
        decode_static(rows[0], 5, 8, False, has_val=True)
        pub_rows = scenario('published-5txt', '\n'.join(f'[ r[{i}].val = {w} ]' for i, w in enumerate(PUBLISHED_5)) + '\n',
                            cap=2, complete=True)
        require(len(pub_rows) == 1 and decode_static(pub_rows[0], 5, 8, False, has_val=True)[0] == PUBLISHED_5,
                'Published 5.txt witness rejected by values model')
        require(not scenario('two-bit-jump', '[ r[0].b[0] && no r[1].b[0] && r[0].b[1] && no r[1].b[1] ]\n'),
                'Adjacent 5-bit Gray rows cannot flip two bits simultaneously')
        over9 = ' && '.join(f'r[{r}].ch[0]' for r in range(9))
        require(not scenario('exceed-balance', f'[ {over9} ]\n'),
                '5-bit balanced Gray code cannot exceed 8 changes on bit 0')
    elif kind == 'gray-6-balanced':
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, 'Missing 6-bit balanced Gray code witness')
        decode_static(rows[0], 6, 12, False, has_val=False)
        pub_rows = scenario('published-6txt', _fix_bits_constraints(PUBLISHED_6, 6), cap=2, complete=True)
        require(len(pub_rows) == 1 and decode_static(pub_rows[0], 6, 12, False, has_val=False)[0] == PUBLISHED_6,
                'Published 6.txt witness rejected by 6-bit model')
        require(not scenario('two-bit-jump', '[ r[0].b[0] && no r[1].b[0] && r[0].b[1] && no r[1].b[1] ]\n'),
                'Adjacent 6-bit Gray rows cannot flip two bits simultaneously')
        over13 = ' && '.join(f'r[{r}].ch[0]' for r in range(13))
        require(not scenario('exceed-balance', f'[ {over13} ]\n'),
                '6-bit balanced Gray code cannot exceed 12 changes on bit 0')
    else:
        raise ValueError(f'Unknown gray-code case: {kind}')
