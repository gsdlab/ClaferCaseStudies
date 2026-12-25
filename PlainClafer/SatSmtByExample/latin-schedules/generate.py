"""Experimental schedules from SSBE 12.4, with explicit pairwise coverage."""
import json
from itertools import combinations
from pathlib import Path


FACTORS = ('optimization', 'framework', 'system')


def model(count):
    factors = FACTORS[:count]
    lines = ['//# OPTIONS --minint=0 --maxint=16',
             '// Four days, four computers, one fixed compiler per computer.',
             '// Level denotes a parameter value, not a Boolean.',
             'enum Level = l0 | l1 | l2 | l3', 'abstract Run', '  compiler -> Level']
    lines += [f'  {f} -> Level' for f in factors]
    lines += ['abstract Day']
    for c in range(4):
        lines += [f'  computer{c} : Run', f'    [ compiler = l{c} ]']
    for f in factors:
        lines += ['  [ #('+' ++ '.join(f'computer{c}.{f}.dref' for c in range(4))+') = 4 ]']
    lines += [f'day{r} : Day' for r in range(4)]
    for a, b in combinations(('compiler', *factors), 2):
        lines += [f'[ all disj x; y : Run | x.{a} != y.{a} || x.{b} != y.{b} ]']
    return '\n'.join(lines)+'\n'


def binding(matrices):
    return '\n'.join(f'[ day{r}.computer{c}.{f} = l{v} ]'
                     for f, square in zip(FACTORS, matrices)
                     for r, row in enumerate(square) for c, v in enumerate(row))+'\n'


def generated(data):
    files = {}
    for count in (1, 2, 3):
        stem = str(count)
        files[stem+'.cfr'] = model(count)
        normalized = [f'//# OPTIONS --import={stem}.cfr',
                      '// Remove symbol/row symmetries while retaining every normalized schedule.']
        normalized += [f'[ day0.computer{c}.optimization = l{c} ]' for c in range(4)]
        normalized += [f'[ day{r}.computer0.{f} = l{r} ]'
                       for r in range(4) for f in FACTORS[:count]]
        files[stem+'-normalized.cfr'] = '\n'.join(normalized)+'\n'
        files[stem+'-witness.cfr'] = (f'//# OPTIONS --import={stem}-normalized.cfr\n'
                                    +binding(data['witnesses'][stem]))
    return files


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    for name, text in generated(json.loads((root/'instances.json').read_text())).items():
        (root/name).write_text(text)
