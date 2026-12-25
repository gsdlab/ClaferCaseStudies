"""Fixed first squares turn orthogonality into distinct mate symbols in each symbol class."""
import json
from pathlib import Path


def base(n):
    lines = [f'//# OPTIONS --minint=0 --maxint={n}',
             '// The unknown mate is Latin and its first column is ascending.',
             'abstract Cell -> integer', f'  [ 0 <= this && this < {n} ]',
             'abstract Row', *[f'  c{i} : Cell' for i in range(n)],
             '  [ #('+' ++ '.join(f'c{i}.dref' for i in range(n))+f') = {n} ]',
             *[f'r{i} : Row' for i in range(n)],
             *[f'[ #Row.c{c}.dref = {n} ]' for c in range(n)],
             *[f'[ r{r}.c0 = {r} ]' for r in range(n)]]
    return '\n'.join(lines)+'\n'


def fixed(square):
    return ''.join(f'[ r{r}.c{c} = {v} ]\n' for r, row in enumerate(square) for c, v in enumerate(row))


def generated(data):
    n = data['order']
    files = {'mate.cfr': base(n)}
    for case, values in data['cases'].items():
        for convention in ('original', 'normalized'):
            first = values[convention]
            name = f'{case}-{convention}'
            lines = ['//# OPTIONS --import=mate.cfr',
                     f'// SSBE 12.2.2: Knuth ({case}), {convention} first square.',
                     '// Each symbol class of the fixed square sees every mate symbol once.']
            for symbol in range(n):
                cells = [f'r{r}.c{c}.dref' for r, row in enumerate(first)
                         for c, value in enumerate(row) if value == symbol]
                if len(cells) != n:
                    raise ValueError('Fixed square symbol class has the wrong size')
                lines += [f'// First-square symbol {symbol}.', '[ #('+' ++ '.join(cells)+f') = {n} ]']
            files[name+'.cfr'] = '\n'.join(lines)+'\n'
            if case == 'e':
                witness = values['published_mates_'+convention][0]
                files[name+'-witness.cfr'] = (f'//# OPTIONS --import={name}.cfr\n'
                    '// One published mate; this does not enumerate all mates of (e).\n'+fixed(witness))
    return files


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    for name, text in generated(json.loads((root/'instances.json').read_text())).items():
        (root/name).write_text(text)
