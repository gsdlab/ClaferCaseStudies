"""Generate full 32-bit arithmetic using optional bits and bounded carries."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WIDTH = 32


def product(name, left, right, columns=False):
    lines = [name, '  bits : Word']
    for k in range(WIDTH+1):
        lines += [f'  carry{k} -> integer', '    [ this >= 0 && this <= 31 ]']
    lines += ['  [ carry0 = 0 ]']
    for k in range(WIDTH):
        if columns:
            lines += [f'  column{k}', '    abstract term']
            for i in range(k+1):
                lines += [f'    p{i} : term ?', f'    [ p{i} <=> ({left}.b{i} && {right}.b{k-i}) ]']
            lines += [f'  [ #column{k}.term + carry{k} = #bits.b{k} + 2*carry{k+1} ]']
            continue
        parts = [f'p{i}_{k-i}' for i in range(k+1)]
        for i, part in enumerate(parts):
            lines += [f'  {part} ?', f'  [ {part} <=> ({left}.b{i} && {right}.b{k-i}) ]']
        lines += ['  [ #('+' ++ '.join(parts)+f') + carry{k} = #bits.b{k} + 2*carry{k+1} ]']
    return lines


def addition(name, left, right, output):
    lines = [name, *[f'  carry{k} ?' for k in range(WIDTH+1)], '  [ no carry0 ]']
    for k in range(WIDTH):
        result = str((output >> k) & 1) if type(output) is int else f'#{output}.b{k}'
        lines += [f'  [ #{left}.b{k} + #{right}.b{k} + #carry{k} = {result} + 2*#carry{k+1} ]']
    return lines


def fixed_circle():
    return [f'[ {"" if (5 >> k) & 1 else "no "}circle.b{k} ]' for k in range(WIDTH)]


def generated():
    result = {}
    result['word.cfr'] = '\n'.join([
        '//# OPTIONS --minint=0 --maxint=64',
        '// A full unsigned 32-bit word. Each bit is an optional feature.',
        '// Arithmetic intermediates are at most 63; final carries are discarded.',
        'abstract Word', *[f'  b{k} ?' for k in range(WIDTH)]])+'\n'
    result['prefix-a-bits.cfr'] = '\n'.join([
        '//# OPTIONS --import=word.cfr', 'circle : Word',
        *addition('doubleCircle', 'circle', 'circle', 10)])+'\n'
    result['prefix-b-bits.cfr'] = '\n'.join([
        '//# OPTIONS --import=prefix-a-bits.cfr', 'square : Word',
        *product('cs', 'circle', 'square'),
        *addition('addSquare', 'cs.bits', 'square', 12)])+'\n'
    result['unsigned-bits.cfr'] = '\n'.join([
        '//# OPTIONS --import=prefix-b-bits.cfr', 'triangle : Word',
        *product('ct', 'circle', 'triangle'),
        *addition('addCircle', 'ct.bits', 'circle', 'cs.bits')])+'\n'
    result['signed-bits.cfr'] = ('//# OPTIONS --import=unsigned-bits.cfr\n'
        '// The same word equations; interpret each output as signed two\'s complement.\n')
    result['nonnegative-bits.cfr'] = ('//# OPTIONS --import=unsigned-bits.cfr\n'
        '// CBMC eq2 adds nonnegativity under signed interpretation.\n'
        '[ no circle.b31 && no square.b31 && no triangle.b31 ]\n')
    for query, base in ((0, 'word.cfr'), (1, 'prefix-b-bits.cfr'), (2, 'unsigned-bits.cfr')):
        result[f'klee-q{query}-bits.cfr'] = '\n'.join([
            f'//# OPTIONS --import={base}',
            '// Match the exported KLEE query; its circle value is already fixed to 5.',
            *(['circle : Word'] if query == 0 else []), *fixed_circle()])+'\n'
    result['prefix-b-columns.cfr'] = '\n'.join([
        '//# OPTIONS --import=prefix-a-bits.cfr',
        '// Columns own partial products; their common subtype supplies the count.',
        'square : Word', *product('cs', 'circle', 'square', columns=True),
        *addition('addSquare', 'cs.bits', 'square', 12)])+'\n'
    result['unsigned-columns.cfr'] = '\n'.join([
        '//# OPTIONS --import=prefix-b-columns.cfr', 'triangle : Word',
        *product('ct', 'circle', 'triangle', columns=True),
        *addition('addCircle', 'ct.bits', 'circle', 'cs.bits')])+'\n'
    for name in ('signed', 'nonnegative', 'klee-q1', 'klee-q2'):
        result[name+'-columns.cfr'] = (result[name+'-bits.cfr']
            .replace('unsigned-bits.cfr', 'unsigned-columns.cfr')
            .replace('prefix-b-bits.cfr', 'prefix-b-columns.cfr'))
    return result


if __name__ == '__main__':
    for name, text in generated().items():
        (ROOT/name).write_text(text)
