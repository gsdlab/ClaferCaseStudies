"""Integer cells and the source's three-axis one-hot incidence cube."""
from pathlib import Path

PRINTED = ('012345', '154230', '245013', '301524', '430152', '523401')


def fixed(kind, row, column, value):
    path = f'r[{row}].c[{column}]'
    return f'[ {path}.v[{value}] ]\n' if kind.startswith('cube') else f'[ {path} = {value} ]\n'


def model(size, kind):
    cube = kind.startswith('cube')
    columns = kind == 'cube-columns'
    lines = [
        f'//# OPTIONS --minint=0 --maxint={size}',
        '// SSBE 12.1: all symbols are 0..order-1; compile-time indexed row and column sequences.',
    ]
    if cube and not columns:
        lines += [
            '// One chosen symbol per cell is the first one-hot axis.',
            'abstract xor Cell',
            f'  v[{size}]',
        ]
    elif not cube:
        lines += [
            'abstract Cell -> integer',
            f'  [ 0 <= this && this < {size} ]',
        ]
    lines += ['abstract Row']
    if columns:
        lines += [
            f'  xor c[{size}]',
            f'    v[{size}]',
        ]
    else:
        lines += [f'  c[{size}] : Cell']
    if cube:
        lines += [
            f'  for val in 0..{size - 1}',
            '    [ one c[*].v[val] ]',
        ]
    else:
        lines += [f'  [ #c.dref = {size} ]']
    lines += [f'r[{size}] : Row']
    if cube:
        lines += [
            f'for col in 0..{size - 1}',
            f'  for val in 0..{size - 1}',
            '    [ one Row.c[col].v[val] ]',
        ]
    else:
        lines += [
            f'for col in 0..{size - 1}',
            f'  [ #Row.c[col].dref = {size} ]',
        ]
    return '\n'.join(lines) + '\n'


def generated():
    files = {}
    for kind in ('integers', 'cube', 'cube-columns'):
        for size in (3, 4, 6, 8):
            name = f'{kind}-{size}'
            files[name + '.cfr'] = model(size, kind)
            if size in (4, 8):
                files[name + '-reduced.cfr'] = (
                    f'//# OPTIONS --import={name}.cfr\n'
                    '// Reduction is an explicit restriction, not part of the unrestricted problem.\n'
                    f'for i in 0..{size - 1}\n'
                    + (
                        '  [ r[0].c[i].v[i] && r[i].c[0].v[i] ]\n'
                        if kind.startswith('cube')
                        else '  [ r[0].c[i] = i && r[i].c[0] = i ]\n'
                    )
                )
        files[kind + '-6-witness.cfr'] = (
            f'//# OPTIONS --import={kind}-6.cfr\n'
            '// The order-six square printed in the book.\n'
            + ''.join(fixed(kind, r, c, int(value)) for r, row in enumerate(PRINTED) for c, value in enumerate(row))
        )
    return files


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    for name, text in generated().items():
        (root / name).write_text(text)
