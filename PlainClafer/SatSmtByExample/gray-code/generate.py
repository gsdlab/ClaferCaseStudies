"""Generate static, optimization, and 16-state temporal Clafer models for Chapter 7 (Gray code)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _union(names):
    return ' ++ '.join(names)


def render_gray_values(bits, changes_max=None, fix_zero=False, optimize=False):
    """Integer-valued row encoding using `all disj a; b : Row | a.val != b.val`."""
    rows = 1 << bits
    maxint = max(rows + 2, 20)
    lines = [
        f'//# OPTIONS --minint=0 --maxint={maxint}',
        'abstract Row',
        '  val -> integer',
    ]
    for r in range(rows):
        lines.append(f'r{r} : Row')
        for b in range(bits):
            lines.append(f'  b{b} ?')
        for b in range(bits):
            lines.append(f'  ch{b} ?')
        terms = [f'{1 << b} * (#b{b})' if b > 0 else '(#b0)' for b in range(bits)]
        lines.append('  [ val = ' + ' + '.join(terms) + ' ]')
        lines.append(f'  [ one ({_union([f"ch{b}" for b in range(bits)])}) ]')
    lines.append('[ all disj a; b : Row | a.val != b.val ]')
    if fix_zero:
        lines.append('[ r0.val = 0 ]')
    for r in range(rows):
        nxt = (r + 1) % rows
        for b in range(bits):
            lines.append(f'[ r{r}.ch{b} <=> ((r{r}.b{b} && no r{nxt}.b{b}) || (no r{r}.b{b} && r{nxt}.b{b})) ]')
    if optimize:
        lines.append('maxChanges -> integer')
        lines.append(f'  [ this >= 0 && this <= {rows} ]')
        for b in range(bits):
            col = _union([f'r{r}.ch{b}' for r in range(rows)])
            lines.append(f'[ #({col}) <= maxChanges ]')
        lines.append('<< minimize maxChanges >>')
    elif changes_max is not None:
        for b in range(bits):
            col = _union([f'r{r}.ch{b}' for r in range(rows)])
            lines.append(f'[ #({col}) <= {changes_max} ]')
    return '\n'.join(lines) + '\n'


def render_gray_bitwise(bits, changes_max, fix_zero=False):
    """Pure-Boolean bitwise encoding faithful to gray_code/SMT/gray.py."""
    rows = 1 << bits
    maxint = max(rows + 2, 20)
    lines = [f'//# OPTIONS --minint=0 --maxint={maxint}']
    for r in range(rows):
        lines.append(f'r{r}')
        for b in range(bits):
            lines.append(f'  b{b} ?')
        for b in range(bits):
            lines.append(f'  ch{b} ?')
        lines.append(f'  [ one ({_union([f"ch{b}" for b in range(bits)])}) ]')
    if fix_zero:
        lines.append('[ ' + ' && '.join(f'no r0.b{b}' for b in range(bits)) + ' ]')
    for i in range(rows):
        for j in range(i + 1, rows):
            clauses = [f'(r{i}.b{b} && no r{j}.b{b}) || (no r{i}.b{b} && r{j}.b{b})' for b in range(bits)]
            lines.append('[ ' + ' || '.join(clauses) + ' ]')
    for r in range(rows):
        nxt = (r + 1) % rows
        for b in range(bits):
            lines.append(f'[ r{r}.ch{b} <=> ((r{r}.b{b} && no r{nxt}.b{b}) || (no r{r}.b{b} && r{nxt}.b{b})) ]')
    for b in range(bits):
        col = _union([f'r{r}.ch{b}' for r in range(rows)])
        lines.append(f'[ #({col}) <= {changes_max} ]')
    return '\n'.join(lines) + '\n'


def render_gray_temporal_fsm(bits=4, changes_max=4):
    """16-state temporal lasso Gray code with per-bit `xor` finite-state change counters."""
    rows = 1 << bits
    lines = ['xor tick']
    for t in range(rows):
        nxt = (t + 1) % rows
        prefix = 'initial ' if t == 0 else ''
        lines.append(f'  {prefix}t{t} --> t{nxt}')
    lines.append('final reg')
    for b in range(bits):
        lines.append(f'  b{b} ?')
    for b in range(bits):
        lines.append(f'  ch{b} ?')
    lines.append(f'  [ one ({_union([f"ch{b}" for b in range(bits)])}) ]')
    for b in range(bits):
        lines.append(f'  [ ch{b} <=> ((b{b} && !(X b{b})) || (!b{b} && X b{b})) ]')
    for b in range(bits):
        lines.append(f'  xor c{b}')
        for k in range(changes_max + 1):
            lines.append(f'    {"initial " if k == 0 else ""}k{k}')
        for k in range(changes_max):
            lines.append(f'    [ !tick.t{rows - 1} => (k{k} -[ ch{b} ]-> k{k + 1}) ]')
            lines.append(f'    [ !tick.t{rows - 1} => (k{k} -[ !ch{b} ]-> k{k}) ]')
        lines.append(f'    [ k{changes_max} => !ch{b} ]')
        lines.append(f'    [ !tick.t{rows - 1} => (k{changes_max} -[ !ch{b} ]-> k{changes_max}) ]')
    reach = []
    for v in range(rows):
        lit = ' && '.join((f'reg.b{b}' if (v >> b) & 1 else f'!reg.b{b}') for b in range(bits))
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
    lines.append('final reg')
    for b in range(bits):
        lines.append(f'  b{b} ?')
    for b in range(bits):
        lines.append(f'  ch{b} ?')
    lines.append(f'  [ one ({_union([f"ch{b}" for b in range(bits)])}) ]')
    for b in range(bits):
        lines.append(f'  [ ch{b} <=> ((b{b} && !(X b{b})) || (!b{b} && X b{b})) ]')
    for b in range(bits):
        lines.append(f'  c{b} -> integer := 0')
        lines.append(f'    [ this >= 0 && this <= {changes_max} ]')
        lines.append(f'  [ !tick.t{rows - 1} => (let nxt = c{b}.dref + (if ch{b} then 1 else 0) in X (c{b} = nxt)) ]')
        lines.append(f'  [ tick.t{rows - 1} => (c{b} + (if ch{b} then 1 else 0) <= {changes_max}) ]')
    if fix_zero:
        lines.append('[ initially (' + ' && '.join(f'!reg.b{b}' for b in range(bits)) + ') ]')
    reach = []
    for v in range(rows):
        lit = ' && '.join((f'reg.b{b}' if (v >> b) & 1 else f'!reg.b{b}') for b in range(bits))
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
