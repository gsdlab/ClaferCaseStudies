"""Generate presence/cardinality models for the source's discrete rotations."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def model(case):
    lines = ['//# OPTIONS --minint=0 --maxint=11',
             '// SSBE 3.12: optional pixels; a detector counts present source pixels.',
             '// The source rotation omits the final row and column. Keep them free.',
             'abstract Row']
    lines += [f'  c{c} ?' for c in range(11)]
    lines += [f'r{r} : Row' for r in range(11)]
    for angle, (rays, readings) in enumerate(zip(case['rays'], case['vectors'])):
        lines += [f'// Detector rows after rotation by {angle} * pi / {len(case["rays"])}.']
        for ray, reading in zip(rays, readings):
            if len(ray) != len(set(ray)):
                raise ValueError('Cardinality requires distinct pixels in each detector row')
            count = '#('+' ++ '.join(f'r{i//11}.c{i%11}' for i in ray)+')' if ray else '0'
            lines += [f'[ {count} = {reading} ]']
    return '\n'.join(lines)+'\n'


def fixed_model(base, rows):
    lines = [f'//# OPTIONS --import={base}.cfr', '// Validate the supplied image against every detector constraint.']
    for r, row in enumerate(rows):
        lines += [f'[ {"" if mark == "*" else "no "}r{r}.c{c} ]' for c, mark in enumerate(row)]
    return '\n'.join(lines)+'\n'


def different_interior(rows):
    return '[ '+' || '.join(f'{"no " if rows[r][c] == "*" else ""}r{r}.c{c}'
                             for r in range(10) for c in range(10))+' ]'


def generated(data):
    result = {}
    for angles, case in data['cases'].items():
        base = 'angles-'+angles
        result[base+'.cfr'] = model(case)
        result[base+'-witness.cfr'] = fixed_model(base, data['witness'])
    result['angles-3-alternative.cfr'] = ('//# OPTIONS --import=angles-3.cfr\n'
        '// Require an alternative among the pixels actually read by the source.\n'
        + different_interior(data['witness'])+'\n')
    changed = list(data['witness'])
    changed[-1] = changed[-1][:-1]+'*'
    result['angles-4-border.cfr'] = fixed_model('angles-4', changed)
    return result


if __name__ == '__main__':
    data = json.loads((ROOT/'instance.json').read_text())
    for name, contents in generated(data).items():
        (ROOT/name).write_text(contents)
