"""Decode selected transversal features into a canonical, independently validated mate."""
import json
from pathlib import Path
from harness.problems.latin_squares import named, require, validate
from harness.problems.latin_mates import transversals
from harness.problems.knuth_mates import complete_mates
from harness.problems.orthogonal_latin import validate_pair


def selection(instance, count, order):
    fields = named(instance['elements'])
    require(set(fields) == {'cover'} and 'value' not in fields['cover'], 'Transversal cover container changed')
    chosen = named(fields['cover'].get('elements', []))
    require(len(chosen) == order and set(chosen) <= {f't{i}' for i in range(count)},
            'Transversal feature selection has invalid candidates or cardinality')
    require(all('value' not in e and not e.get('elements') for e in chosen.values()),
            'Selected transversals must use plain presence')
    return tuple(sorted(int(name[1:]) for name in chosen))


def decode(first, candidates, selected):
    n = len(first)
    require(len(selected) == n and len(set(selected)) == n, 'A cover needs distinct transversals')
    board = [[None]*n for _ in range(n)]
    for i in selected:
        require(type(i) is int and 0 <= i < len(candidates), 'Unknown transversal')
        _, columns = candidates[i]
        require(len(columns) == n and set(columns) == set(range(n)), 'Transversal columns repeat')
        require({first[r][c] for r, c in enumerate(columns)} == set(range(n)), 'Transversal symbols repeat')
        symbol = columns.index(0)
        for r, c in enumerate(columns):
            require(board[r][c] is None, 'Selected transversals overlap')
            board[r][c] = symbol
    require(all(v is not None for row in board for v in row), 'Selected transversals leave cells uncovered')
    mate = validate_pair(first, board)[1]
    require(tuple(row[0] for row in mate) == tuple(range(n)), 'Canonical mate labels differ')
    return mate


def check_case(encoding, root, temporary, run):
    data = json.loads((root/'knuth-mates/instances.json').read_text())['cases'][encoding['knuth_case']]
    first = validate(data['original'])
    n = len(first)
    candidates = transversals(first)
    expected = complete_mates(first)
    require(expected == {validate(m) for m in data['published_mates_original']},
            'Independent complete mates differ from published result')
    # A satisfiable feature base rules out accidental contradictions in the declarations.
    chosen = tuple(range(n))
    forced = '[ '+' && '.join(f'cover.t{i}' for i in chosen)+' ]\n'
    base = root/encoding['consistency_model']
    path = Path(temporary)/(encoding['id']+'-base.cfr')
    path.write_text(f'//# OPTIONS --import="{base.as_posix()}"\n'+forced)
    rows = run(path, 'consistency', 2, True)
    require(rows and {selection(row, len(candidates), n) for row in rows} == {chosen},
            'Feature base is inconsistent with its selected candidates')
    rows = run(root/encoding['model'], 'covers', len(expected)+1 if expected else 2, True)
    actual = {decode(first, candidates, selection(row, len(candidates), n)) for row in rows}
    require(actual == expected, 'Complete Clafer covers differ from independent mates')
    require(len({cell for i in chosen for cell in enumerate(candidates[i][1])}) < n*n,
            'Negative cover probe must overlap')
    model = root/encoding['model']
    path = Path(temporary)/(encoding['id']+'-overlap.cfr')
    path.write_text(f'//# OPTIONS --import="{model.as_posix()}"\n'+forced)
    require(not run(path, 'overlap', 2, True), 'Overlapping transversals were accepted')
