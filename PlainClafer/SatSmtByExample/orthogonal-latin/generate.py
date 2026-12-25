"""Preserve the source's two Latin squares, ordered-pair coverage and asymmetric normalization."""
import json
from pathlib import Path


def arithmetic(size):
    lines = [f'//# OPTIONS --minint=0 --maxint={size*size}',
             '// SSBE 12.2.1: each ordered symbol pair occurs at exactly one coordinate.',
             'abstract Cell -> integer', f'  [ 0 <= this && this < {size} ]',
             'abstract Row', *[f'  c{i} : Cell' for i in range(size)],
             '  [ #('+' ++ '.join(f'c{i}.dref' for i in range(size))+f') = {size} ]',
             'abstract Square', *[f'  r{i} : Row' for i in range(size)]]
    for c in range(size):
        lines.append('  [ #('+' ++ '.join(f'r{r}.c{c}.dref' for r in range(size))+f') = {size} ]')
    lines += ['first : Square', 'mate : Square', 'abstract PairCode -> integer',
              f'  [ 0 <= this && this < {size*size} ]']
    for r in range(size):
        for c in range(size):
            lines += [f'code{r}_{c} : PairCode',
                      f'  [ this = {size} * first.r{r}.c{c}.dref + mate.r{r}.c{c}.dref ]']
    lines += [f'[ #PairCode.dref = {size*size} ]']
    return '\n'.join(lines)+'\n'


def references(size, type_union=False):
    lines = [f'//# OPTIONS --minint=0 --maxint={size*size}',
             '// Every cell chooses an ordered pair; all pair objects must be used.',
             'enum Symbol = '+' | '.join(f's{i}' for i in range(size)),
             'abstract Pair', '  first -> Symbol', '  second -> Symbol']
    for a in range(size):
        for b in range(size):
            lines += [f'p{a}_{b} : Pair', f'  [ first.dref = s{a} && second.dref = s{b} ]']
    lines += ['abstract Cell -> Pair', 'abstract Row', *[f'  c{i} : Cell' for i in range(size)]]
    for side in ('first', 'second'):
        lines += ['  [ #('+' ++ '.join(f'c{i}.dref.{side}.dref' for i in range(size))+f') = {size} ]']
    lines += [f'r{i} : Row' for i in range(size)]
    for c in range(size):
        for side in ('first', 'second'):
            lines += ['[ #('+' ++ '.join(f'r{r}.c{c}.dref.{side}.dref' for r in range(size))+f') = {size} ]']
    cells = [f'r{r}.c{c}.dref' for r in range(size) for c in range(size)]
    lines += ([f'[ #Cell.dref = {size*size} ]'] if type_union else
              ['[ #('+' ++ '.join(cells)+f') = {size*size} ]'])
    return '\n'.join(lines)+'\n'


def fixed(kind, first, mate):
    lines = []
    for r, row in enumerate(first):
        for c, a in enumerate(row):
            b = mate[r][c]
            lines.append(f'[ first.r{r}.c{c} = {a} && mate.r{r}.c{c} = {b} ]' if kind == 'arithmetic'
                         else f'[ r{r}.c{c}.dref = p{a}_{b} ]')
    return '\n'.join(lines)+'\n'


def normalization(size, kind):
    lines = ['// The source reduces the first square and fixes only the mate\'s first column.']
    for i in range(size):
        if kind == 'arithmetic':
            lines += [f'[ first.r0.c{i} = {i} && first.r{i}.c0 = {i} && mate.r{i}.c0 = {i} ]']
        else:
            lines += [f'[ r0.c{i}.dref.first.dref = s{i} && r{i}.c0.dref.first.dref = s{i} && r{i}.c0.dref.second.dref = s{i} ]']
    return '\n'.join(lines)+'\n'


def generated(data):
    files = {}
    for kind, render in (('arithmetic', arithmetic), ('references', references)):
        for size in (3, 7, 8, 9, 10):
            base = f'{kind}-{size}'
            files[base+'.cfr'] = render(size)
            files[base+'-normalized.cfr'] = f'//# OPTIONS --import={base}.cfr\n'+normalization(size, kind)
            if size > 3:
                case = data['witnesses'][str(size)]
                files[base+'-witness.cfr'] = (f'//# OPTIONS --import={base}-normalized.cfr\n'
                    '// Both full squares are fixed to the original published witness.\n'
                    +fixed(kind, case['first'], case['mate']))
    for size in (3, 8, 10, 11, 12, 13):
        base = f'references-type-{size}'
        files[base+'.cfr'] = references(size, type_union=True)
        files[base+'-normalized.cfr'] = (f'//# OPTIONS --import={base}.cfr\n'
                                       +normalization(size, 'references'))
        if size > 3:
            case = data['witnesses'][str(size)]
            files[base+'-witness.cfr'] = (f'//# OPTIONS --import={base}-normalized.cfr\n'
                +fixed('references', case['first'], case['mate']))
    for size in (11, 12, 13):
        base = f'arithmetic-{size}'
        case = data['witnesses'][str(size)]
        files[base+'.cfr'] = arithmetic(size)
        files[base+'-normalized.cfr'] = f'//# OPTIONS --import={base}.cfr\n'+normalization(size, 'arithmetic')
        files[base+'-witness.cfr'] = (f'//# OPTIONS --import={base}-normalized.cfr\n'
            +fixed('arithmetic', case['first'], case['mate']))
    return files


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    for name, text in generated(json.loads((root/'instances.json').read_text())).items():
        path = root/name
        if not path.exists() or path.read_text() != text:
            path.write_text(text)
