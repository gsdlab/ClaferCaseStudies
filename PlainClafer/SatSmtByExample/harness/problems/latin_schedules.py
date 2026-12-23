"""Check published experimental designs without conflating pairs and triples."""
import json
from itertools import combinations, product
from pathlib import Path
from harness.problems.latin_squares import named, require, validate, squares
from harness.problems.orthogonal_latin import pairs, validate_pair


FACTORS = ('optimization', 'framework', 'system')


def validate_schedule(matrices):
    require(1 <= len(matrices) <= 3, 'Unknown schedule size')
    matrices = tuple(validate(m) for m in matrices)
    require(all(len(m) == 4 for m in matrices), 'Schedule must have four days and computers')
    for a, b in combinations(matrices, 2):
        validate_pair(a, b)
    return matrices


def runs(matrices):
    matrices = validate_schedule(matrices)
    return tuple((r, c, *(m[r][c] for m in matrices)) for r in range(4) for c in range(4))


def coverage(matrices, columns):
    rows = runs(matrices)
    require(len(columns) == len(set(columns)) and all(0 <= c < len(rows[0]) for c in columns),
            'Invalid factor projection')
    return frozenset(tuple(row[c] for c in columns) for row in rows)


def complete(count):
    if count == 1:
        return {(a,) for a in squares(4, True)}
    if count == 2:
        return set(pairs(4, True))
    require(count == 3, 'Unknown schedule size')
    # The complete normalized pair oracle fixes the same first square and
    # each mate's first column. Try every pair of those mates, independently.
    return {(a, b, d) for a, b in pairs(4, True) for c, d in pairs(4, True)
            if a == c and len({(b[r][col], d[r][col]) for r in range(4) for col in range(4)}) == 16}


def decode(instance, count):
    fields = named(instance['elements'])
    require(set(fields) == {f'l{i}' for i in range(4)} | {f'day{i}' for i in range(4)},
            'Schedule structure changed')
    levels = {}
    for i in range(4):
        symbol = fields[f'l{i}']
        require('value' not in symbol and not symbol.get('elements'), 'Level must be a plain symbol')
        require(symbol['uid'] not in levels, 'Level identities repeat')
        levels[symbol['uid']] = i
    matrices = [[[None]*4 for _ in range(4)] for _ in range(count)]
    for r in range(4):
        day = fields[f'day{r}']
        require('value' not in day, 'Day must contain runs')
        computers = named(day.get('elements', []))
        require(set(computers) == {f'computer{i}' for i in range(4)}, 'Computer slots changed')
        for c in range(4):
            run = computers[f'computer{c}']
            require('value' not in run, 'Run must contain parameter references')
            parameters = named(run.get('elements', []))
            require(set(parameters) == {'compiler', *FACTORS[:count]}, 'Parameter structure changed')
            for p in parameters.values():
                require(p.get('value') in levels and not p.get('elements'), 'Unknown parameter target')
            require(levels[parameters['compiler']['value']] == c, 'Compiler moved between computers')
            for k, f in enumerate(FACTORS[:count]):
                matrices[k][r][c] = levels[parameters[f]['value']]
    return validate_schedule(matrices)


def binding(matrices):
    return '\n'.join(f'[ day{r}.computer{c}.{FACTORS[k]} = l{value} ]'
                     for k, square in enumerate(matrices)
                     for r, row in enumerate(square) for c, value in enumerate(row))+'\n'


def check_case(encoding, root, temporary, run):
    count = encoding['schedule_factors']
    data = json.loads((root/'latin-schedules/instances.json').read_text())
    published = validate_schedule(data['witnesses'][str(count)])
    expected = {published} if encoding['schedule_case'] == 'witness' else complete(count)
    rows = run(root/encoding['model'], 'schedules', len(expected)+1, True)
    actual = {decode(row, count) for row in rows}
    require(actual == expected, 'Complete schedule set differs from independent oracle')
    for matrices in actual:
        for columns in combinations(range(count+2), 2):
            require(coverage(matrices, columns) == frozenset(product(range(4), repeat=2)),
                    'Schedule does not cover a pair of factor values')
        if count >= 2:
            require(len(coverage(matrices, (1, 2, 3))) == 16,
                    'Compiler/optimization/framework coverage changed')
    invalid = [[list(row) for row in m] for m in published]
    if count >= 2:
        invalid[1] = invalid[0]  # Each square remains Latin; orthogonality alone fails.
    else:
        invalid[0][0][1] = invalid[0][0][0]
    path = Path(temporary)/(encoding['id']+'-repeated.cfr')
    path.write_text(f'//# OPTIONS --import="{(root/encoding["consistency_model"]).as_posix()}"\n'
                    +binding(invalid))
    require(not run(path, 'repeated', 2, True), 'Repeated parameter pair accepted')
