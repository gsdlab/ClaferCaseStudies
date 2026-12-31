"""Permutation-based Latin-square enumeration and strict Clafer instance validation."""
from functools import lru_cache
from itertools import permutations
from pathlib import Path
from harness.common import named, require

PRINTED = tuple(tuple(map(int, row)) for row in ('012345', '154230', '245013', '301524', '430152', '523401'))


def validate(square, reduced=False):
    n = len(square)
    require(n > 0 and all(len(row) == n for row in square), 'Latin square dimensions differ')
    symbols = set(range(n))
    require(all(type(value) is int for row in square for value in row), 'Latin symbols must be integers')
    require(all(set(row) == symbols for row in square), 'Latin row contains missing or repeated symbols')
    require(all({row[c] for row in square} == symbols for c in range(n)), 'Latin column contains repeated symbols')
    if reduced:
        require(tuple(square[0]) == tuple(range(n)) and tuple(row[0] for row in square) == tuple(range(n)),
                'Reduced Latin square must fix the first row and column')
    return tuple(map(tuple, square))


@lru_cache(maxsize=None)
def squares(size, reduced=False):
    require(type(size) is int and 1 <= size <= 4, 'Complete oracle is limited to explicitly small instances')
    candidates = tuple(permutations(range(size)))
    answers, rows = set(), []
    columns = [set() for _ in range(size)]

    def visit():
        if len(rows) == size:
            answers.add(tuple(rows))
            return
        for row in candidates:
            if reduced and (row[0] != len(rows) or (not rows and row != tuple(range(size)))):
                continue
            if any(value in columns[c] for c, value in enumerate(row)):
                continue
            rows.append(row)
            for c, value in enumerate(row):
                columns[c].add(value)
            visit()
            for c, value in enumerate(row):
                columns[c].remove(value)
            rows.pop()

    visit()
    return frozenset(answers)


def decode(instance, size, kind, reduced=False):
    require(kind in ('integers', 'cube'), 'Unknown Latin encoding')
    rows = named(instance['elements'])
    require(set(rows) == {f'r_{i}' for i in range(size)}, 'Latin row population changed')
    square = []
    for i in range(size):
        row = rows[f'r_{i}']
        require('value' not in row, 'Latin row must contain its cells')
        cells = named(row.get('elements', []))
        require(set(cells) == {f'c_{k}' for k in range(size)}, 'Latin cell population changed')
        values = []
        for j in range(size):
            cell = cells[f'c_{j}']
            if kind == 'integers':
                require(type(cell.get('value')) is int and not cell.get('elements'), 'Invalid integer Latin cell')
                values.append(cell['value'])
            else:
                require('value' not in cell, 'Incidence-cube cell must contain a symbol choice')
                choices = named(cell.get('elements', []))
                require(len(choices) == 1 and set(choices) <= {f'v_{k}' for k in range(size)},
                        'Incidence-cube cell must have exactly one symbol')
                name, choice = next(iter(choices.items()))
                require('value' not in choice and not choice.get('elements'), 'Symbol choice must use plain presence')
                values.append(int(name[2:]))
        square.append(tuple(values))
    return validate(tuple(square), reduced)


def check_case(encoding, root, temporary, run):
    n, kind = encoding['order'], encoding['latin_encoding']
    case = encoding['latin_case']
    require(case in ('complete', 'synthesis', 'printed-witness'), 'Unknown Latin workload')
    reduced = encoding.get('reduced', False)
    expected = squares(n, reduced) if case == 'complete' else {PRINTED} if case == 'printed-witness' else None
    model = root/encoding['model']
    cap = max(len(expected)+1, encoding.get('enumeration_cap', 2)) if expected is not None else 1
    rows = run(model, 'solutions', cap, expected is not None)
    results = {decode(row, n, kind, reduced) for row in rows}
    # Internal atom identities may yield several instances of one square.
    # Completeness still requires the CLI to finish below the enumeration cap.
    require(rows, 'Latin workload requires a valid instance')
    if expected is not None:
        require(results == expected, 'Complete Latin solution set differs')
    # Refute a repeated symbol in the first row, including on unrestricted models.
    path = Path(temporary)/(encoding['id']+'-duplicate.cfr')
    duplicate = '[ r[0].c[0].v[0] && r[0].c[1].v[0] ]' if kind == 'cube' else '[ r[0].c[0] = 0 && r[0].c[1] = 0 ]'
    path.write_text(f'//# OPTIONS --import="{model.as_posix()}"\n'+duplicate+'\n')
    require(not run(path, 'duplicate', 2, True), 'A duplicated row symbol was accepted')
