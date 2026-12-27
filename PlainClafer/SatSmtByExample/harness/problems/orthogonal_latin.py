"""Independent ordered-pair validation and strict decoders for two full Latin squares."""
import json
from functools import lru_cache
from pathlib import Path
from harness.problems.latin_squares import validate, squares, decode as decode_square, named, require


def validate_pair(first, mate, normalized=False):
    a, b = validate(first, normalized), validate(mate)
    n = len(a)
    require(len(b) == n, 'Orthogonal squares must have equal order')
    if normalized:
        require(tuple(row[0] for row in b) == tuple(range(n)), 'Mate first column must be ascending')
    require({(a[r][c], b[r][c]) for r in range(n) for c in range(n)}
            == {(i, j) for i in range(n) for j in range(n)}, 'Ordered symbol pairs are repeated or missing')
    return a, b


@lru_cache(maxsize=None)
def pairs(size, normalized=False):
    require(size <= 4, 'Complete orthogonal-pair oracle is for explicit small diagnostics')
    firsts, mates = squares(size, normalized), squares(size)
    if normalized:
        mates = [b for b in mates if tuple(row[0] for row in b) == tuple(range(size))]
    return frozenset((a, b) for a in firsts for b in mates
                     if len({(a[r][c], b[r][c]) for r in range(size) for c in range(size)}) == size*size)


def plain(element):
    require('value' not in element and not element.get('elements'), 'Expected a plain symbol instance')


def decode(instance, size, kind, normalized=False):
    fields = named(instance['elements'])
    if kind == 'arithmetic':
        require(set(fields) == {'first', 'mate'} | {f'code_{r}_{c}' for r in range(size) for c in range(size)},
                'Arithmetic orthogonal-square structure changed')
        for name in ('first', 'mate'):
            require('value' not in fields[name], 'Square must contain its rows')
        a = decode_square(fields['first'], size, 'integers', normalized)
        b = decode_square(fields['mate'], size, 'integers')
        for r in range(size):
            for c in range(size):
                code = fields[f'code_{r}_{c}']
                require(type(code.get('value')) is int and not code.get('elements')
                        and code['value'] == size*a[r][c]+b[r][c], 'Pair code differs from decoded symbols')
    else:
        require(kind == 'references', 'Unknown orthogonal-square encoding')
        expected = {f's_{i}' for i in range(size)} | {f'p_{i}_{j}' for i in range(size) for j in range(size)}
        require(set(fields) == expected | {f'r_{i}' for i in range(size)}, 'Pair-object structure changed')
        symbols = {}
        objects = {}
        for i in range(size):
            symbol = fields[f's_{i}']
            plain(symbol)
            symbols[i] = symbol['uid']
        require(len(set(symbols.values())) == size, 'Symbol identities must be distinct')
        for i in range(size):
            for j in range(size):
                obj = fields[f'p_{i}_{j}']
                require('value' not in obj, 'Pair object must contain two symbol references')
                sides = named(obj.get('elements', []))
                require(set(sides) == {'first', 'second'}, 'Pair fields changed')
                for side, value in (('first', i), ('second', j)):
                    require(sides[side].get('value') == symbols[value] and not sides[side].get('elements'),
                            'Pair object has the wrong symbol target')
                require(obj['uid'] not in objects, 'Pair identities must be distinct')
                objects[obj['uid']] = (i, j)
        a, b = [], []
        for r in range(size):
            row = fields[f'r_{r}']
            require('value' not in row, 'Row must contain its cells')
            cells = named(row.get('elements', []))
            require(set(cells) == {f'c_{i}' for i in range(size)}, 'Pair-grid columns changed')
            left, right = [], []
            for c in range(size):
                cell = cells[f'c_{c}']
                require(cell.get('value') in objects and not cell.get('elements'), 'Cell must target one known pair object')
                i, j = objects[cell['value']]
                left.append(i)
                right.append(j)
            a.append(tuple(left))
            b.append(tuple(right))
    return validate_pair(a, b, normalized)


def fixed(kind, first, mate):
    # This checker uses independently decoded coordinates, not generator output.
    return '\n'.join(f'[ first.r[{r}].c[{c}] = {a} && mate.r[{r}].c[{c}] = {mate[r][c]} ]'
                     if kind == 'arithmetic' else f'[ r[{r}].c[{c}].dref = p[{a}][{mate[r][c]}] ]'
                     for r, row in enumerate(first) for c, a in enumerate(row))+'\n'


def check_case(encoding, root, temporary, run):
    n, kind = encoding['order'], encoding['mols_encoding']
    case, normalized = encoding['mols_case'], encoding['normalized']
    require(case in ('complete', 'synthesis', 'witness'), 'Unknown orthogonal-square workload')
    expected = None
    if case == 'complete':
        expected = pairs(n, normalized)
    elif case == 'witness':
        data = json.loads((root/'orthogonal-latin/instances.json').read_text())['witnesses'][str(n)]
        expected = {validate_pair(data['first'], data['mate'], normalized)}
    cap = max(len(expected)+1, encoding.get('enumeration_cap', 2)) if expected is not None else 1
    rows = run(root/encoding['model'], 'solutions', cap, expected is not None)
    actual = {decode(row, n, kind, normalized) for row in rows}
    require(actual, 'Orthogonal-square profile requires a validated witness')
    if expected is not None:
        require(actual == expected, 'Complete orthogonal-square solution set differs')
    # Both cyclic squares satisfy their Latin and normalization constraints.
    # They repeat ordered pairs, so only orthogonality should reject this probe.
    cyclic = tuple(tuple((r+c) % n for c in range(n)) for r in range(n))
    base = root/encoding['consistency_model']
    invalid = Path(temporary)/(encoding['id']+'-identical.cfr')
    invalid.write_text(f'//# OPTIONS --import="{base.as_posix()}"\n'+fixed(kind, cyclic, cyclic))
    require(not run(invalid, 'identical', 2, True), 'Identical Latin squares were accepted as orthogonal')
