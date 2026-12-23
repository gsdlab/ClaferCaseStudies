"""Integer cells and the source's three-axis one-hot incidence cube."""
from pathlib import Path

PRINTED = ('012345', '154230', '245013', '301524', '430152', '523401')


def fixed(kind, row, column, value):
    path = f'r{row}.c{column}'
    return f'[ {path}.v{value} ]\n' if kind.startswith('cube') else f'[ {path} = {value} ]\n'


def model(size, kind):
    cube = kind.startswith('cube')
    columns = kind == 'cube-columns'
    lines = [f'//# OPTIONS --minint=0 --maxint={size}',
             '// SSBE 12.1: all symbols are 0..order-1; row and column labels remain fixed.']
    if cube and not columns:
        lines += ['// One chosen symbol per cell is the first one-hot axis.', 'abstract xor Cell']
        lines += [f'  v{i}' for i in range(size)]
    elif not cube:
        lines += ['abstract Cell -> integer', f'  [ 0 <= this && this < {size} ]']
    lines += ['abstract Row']
    if columns:
        for i in range(size):
            lines += [f'  xor c{i}']+[f'    v{value}' for value in range(size)]
    else:
        lines += [f'  c{i} : Cell' for i in range(size)]
    if cube:
        for value in range(size):
            lines.append('  [ one ('+' ++ '.join(f'c{i}.v{value}' for i in range(size))+') ]')
    else:
        lines.append('  [ #('+' ++ '.join(f'c{i}.dref' for i in range(size))+f') = {size} ]')
    lines += [f'r{i} : Row' for i in range(size)]
    for column in range(size):
        if cube:
            lines += [f'[ one Row.c{column}.v{value} ]' for value in range(size)]
        else:
            lines += [f'[ #Row.c{column}.dref = {size} ]']
    return '\n'.join(lines)+'\n'


def generated():
    files = {}
    for kind in ('integers', 'cube', 'cube-columns'):
        for size in (3, 4, 6, 8):
            name = f'{kind}-{size}'
            files[name+'.cfr'] = model(size, kind)
            if size in (4, 8):
                files[name+'-reduced.cfr'] = (f'//# OPTIONS --import={name}.cfr\n'
                    '// Reduction is an explicit restriction, not part of the unrestricted problem.\n'
                    +''.join(fixed(kind, 0, i, i)+fixed(kind, i, 0, i) for i in range(size)))
        files[kind+'-6-witness.cfr'] = (f'//# OPTIONS --import={kind}-6.cfr\n'
            '// The order-six square printed in the book.\n'
            +''.join(fixed(kind, r, c, int(value)) for r, row in enumerate(PRINTED) for c, value in enumerate(row)))
    return files


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    for name, text in generated().items():
        (root/name).write_text(text)
