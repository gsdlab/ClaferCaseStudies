"""Generate static, optimization, and 16-state temporal Clafer models for Chapter 7 (Gray code)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def render_gray_values(bits, changes_max=None, fix_zero=False, optimize=False):
    """Integer-valued row encoding using indexed Row sequence and `all disj a; b : Row`."""
    rows = 1 << bits
    maxint = max(rows + 2, 20)
    terms = [f'{1 << b} * (#b[{b}])' if b > 0 else '(#b[0])' for b in range(bits)]
    lines = [
        f'//# OPTIONS --minint=0 --maxint={maxint}',
        'abstract Row',
        '  val -> integer',
        f'  b[{bits}] ?',
        f'  ch[{bits}] ?',
        '  [ val = ' + ' + '.join(terms) + ' ]',
        '  [ one ch ]',
        f'r[{rows}] : Row',
        '[ all disj a; b : Row | a.val != b.val ]',
    ]
    if fix_zero:
        lines.append('[ r[0].val = 0 ]')
    lines += [
        f'for row in 0..{rows - 1}',
        f'  for bit in 0..{bits - 1}',
        f'    [ r[row].ch[bit] <=> ((r[row].b[bit] && no r[(row + 1) % {rows}].b[bit]) || (no r[row].b[bit] && r[(row + 1) % {rows}].b[bit])) ]',
    ]
    if optimize:
        lines += [
            'maxChanges -> integer',
            f'  [ this >= 0 && this <= {rows} ]',
            f'for bit in 0..{bits - 1}',
            '  [ #r[*].ch[bit] <= maxChanges ]',
            '<< minimize maxChanges >>',
        ]
    elif changes_max is not None:
        lines += [
            f'for bit in 0..{bits - 1}',
            f'  [ #r[*].ch[bit] <= {changes_max} ]',
        ]
    return '\n'.join(lines) + '\n'


def render_gray_bitwise(bits, changes_max, fix_zero=False):
    """Pure-Boolean bitwise encoding faithful to gray_code/SMT/gray.py using indexed sequences."""
    rows = 1 << bits
    maxint = max(rows + 2, 20)
    diff_clause = ' || '.join(
        f'(r[i].b[{b}] && no r[j].b[{b}]) || (no r[i].b[{b}] && r[j].b[{b}])'
        for b in range(bits)
    )
    lines = [
        f'//# OPTIONS --minint=0 --maxint={maxint}',
        'abstract Row',
        f'  b[{bits}] ?',
        f'  ch[{bits}] ?',
        '  [ one ch ]',
        f'r[{rows}] : Row',
    ]
    if fix_zero:
        lines.append('[ no r[0].b ]')
    lines += [
        f'for i in 0..{rows - 2}',
        f'  for j in 0..{rows - 1}',
        '    if j > i',
        f'      [ {diff_clause} ]',
        f'for row in 0..{rows - 1}',
        f'  for bit in 0..{bits - 1}',
        f'    [ r[row].ch[bit] <=> ((r[row].b[bit] && no r[(row + 1) % {rows}].b[bit]) || (no r[row].b[bit] && r[(row + 1) % {rows}].b[bit])) ]',
        f'for bit in 0..{bits - 1}',
        f'  [ #r[*].ch[bit] <= {changes_max} ]',
    ]
    return '\n'.join(lines) + '\n'


def render_gray_temporal_fsm(bits=4, changes_max=4):
    """16-state temporal lasso Gray code with per-bit `xor` finite-state change counters."""
    rows = 1 << bits
    lines = ['xor tick']
    for t in range(rows):
        nxt = (t + 1) % rows
        prefix = 'initial ' if t == 0 else ''
        lines.append(f'  {prefix}t{t} --> t{nxt}')
    lines += [
        'final reg',
        f'  b[{bits}] ?',
        f'  ch[{bits}] ?',
        '  [ one ch ]',
        f'  for bit in 0..{bits - 1}',
        '    [ ch[bit] <=> ((b[bit] && !(X b[bit])) || (!b[bit] && X b[bit])) ]',
        f'  xor c[{bits}]',
        '    initial k0',
        *[f'    k{k}' for k in range(1, changes_max + 1)],
        f'  for bit in 0..{bits - 1}',
        *[
            line
            for k in range(changes_max)
            for line in (
                f'    [ !tick.t{rows - 1} => (c[bit].k{k} -[ ch[bit] ]-> c[bit].k{k + 1}) ]',
                f'    [ !tick.t{rows - 1} => (c[bit].k{k} -[ !ch[bit] ]-> c[bit].k{k}) ]',
            )
        ],
        f'    [ c[bit].k{changes_max} => !ch[bit] ]',
        f'    [ !tick.t{rows - 1} => (c[bit].k{changes_max} -[ !ch[bit] ]-> c[bit].k{changes_max}) ]',
    ]
    reach = []
    for v in range(rows):
        lit = ' && '.join((f'reg.b[{b}]' if (v >> b) & 1 else f'!reg.b[{b}]') for b in range(bits))
        reach.append(f'F ({lit})')
    lines.append('[ initially (' + ' && '.join(reach) + ') ]')
    return '\n'.join(lines) + '\n'


def render_gray_temporal_let(bits=4, changes_max=4, fix_zero=True):
    """16-state temporal lasso Gray code with `let`-captured per-bit integer change counters."""
    rows = 1 << bits
    maxint = max(rows + 2, 20)
    lines = [
        f'//# OPTIONS --minint=0 --maxint={maxint}',
        'xor tick',
    ]
    for t in range(rows):
        nxt = (t + 1) % rows
        prefix = 'initial ' if t == 0 else ''
        lines.append(f'  {prefix}t{t} --> t{nxt}')
    lines += [
        'final reg',
        f'  b[{bits}] ?',
        f'  ch[{bits}] ?',
        '  [ one ch ]',
        f'  for bit in 0..{bits - 1}',
        '    [ ch[bit] <=> ((b[bit] && !(X b[bit])) || (!b[bit] && X b[bit])) ]',
        f'  c[{bits}] -> integer := 0',
        f'    [ this >= 0 && this <= {changes_max} ]',
        f'  for bit in 0..{bits - 1}',
        f'    [ !tick.t{rows - 1} => (let nxt = c[bit].dref + (if ch[bit] then 1 else 0) in X (c[bit] = nxt)) ]',
        f'    [ tick.t{rows - 1} => (c[bit] + (if ch[bit] then 1 else 0) <= {changes_max}) ]',
    ]
    if fix_zero:
        lines.append('[ initially (' + ' && '.join(f'!reg.b[{b}]' for b in range(bits)) + ') ]')
    reach = []
    for v in range(rows):
        lit = ' && '.join((f'reg.b[{b}]' if (v >> b) & 1 else f'!reg.b[{b}]') for b in range(bits))
        reach.append(f'F ({lit})')
    lines.append('[ initially (' + ' && '.join(reach) + ') ]')
    return '\n'.join(lines) + '\n'


def models():
    return {
        'gray-3-all.cfr': render_gray_values(3, changes_max=None, fix_zero=True, optimize=False),
        'gray-4-balanced.cfr': render_gray_bitwise(4, changes_max=4, fix_zero=False),
        'gray-4-optimize.cfr': render_gray_values(4, changes_max=None, fix_zero=True, optimize=True),
        'gray-4-balanced-temporal.cfr': render_gray_temporal_fsm(4, changes_max=4),
        'gray-4-balanced-temporal-let.cfr': render_gray_temporal_let(4, changes_max=4, fix_zero=True),
        'gray-5-balanced-bitwise.cfr': render_gray_bitwise(5, changes_max=8, fix_zero=False),
        'gray-5-balanced-values.cfr': render_gray_values(5, changes_max=8, fix_zero=False, optimize=False),
        'gray-6-balanced.cfr': render_gray_bitwise(6, changes_max=12, fix_zero=False),
    }


if __name__ == '__main__':
    expected = models()
    for stale in ROOT.glob('*.cfr'):
        if stale.name not in expected:
            stale.unlink()
    for name, text in expected.items():
        (ROOT / name).write_text(text)
    print(f'Generated {len(expected)} gray-code models in {ROOT}')
