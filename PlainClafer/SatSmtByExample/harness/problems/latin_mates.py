"""Orthogonal mates as exact covers by independently enumerated transversals."""
import json
import time
from pathlib import Path
from harness.common import STUDY_ROOT, require
from harness.problems.latin_squares import validate
from harness.problems.orthogonal_latin import validate_pair


def normalized(square):
    square = validate(square)
    columns = sorted(range(len(square)), key=lambda c: square[0][c])
    permuted = [tuple(row[c] for c in columns) for row in square]
    return tuple(sorted(permuted, key=lambda row: row[0]))


def canonical_mate(square):
    square = validate(square)
    labels = {row[0]: r for r, row in enumerate(square)}
    return tuple(tuple(labels[v] for v in row) for row in square)


def transform_mate(first, mate, reverse=False):
    """Transport mates between original and driver coordinates, then label by first column."""
    first, mate = validate(first), validate(mate)
    n = len(first)
    require(len(mate) == n, 'Mate order differs')
    columns = sorted(range(n), key=lambda c: first[0][c])
    rows = sorted(range(n), key=lambda r: first[r][columns[0]])
    moved = [[None]*n for _ in range(n)]
    for r, old_r in enumerate(rows):
        for c, old_c in enumerate(columns):
            if reverse:
                moved[old_r][old_c] = mate[r][c]
            else:
                moved[r][c] = mate[old_r][old_c]
    return canonical_mate(moved)


def transversals(square):
    square = validate(square)
    n = len(square)
    selected, result = [], []

    def visit(row, columns, symbols, cells):
        if row == n:
            result.append((cells, tuple(selected)))
            return
        for c in range(n):
            symbol = square[row][c]
            if columns & (1 << c) or symbols & (1 << symbol):
                continue
            selected.append(c)
            visit(row+1, columns | (1 << c), symbols | (1 << symbol), cells | (1 << (row*n+c)))
            selected.pop()

    visit(0, 0, 0, 0)
    return tuple(result)


def mates(square, limit=None, seconds=45):
    """Return canonical mates and an explicit exhaustion flag, never infer UNSAT from a cutoff."""
    first = validate(square)
    require(limit is None or type(limit) is int and limit > 0, 'Mate cap must be positive')
    require(seconds > 0, 'Mate search deadline must be positive')
    started = time.monotonic()
    candidates = transversals(first)
    n = len(first)
    target = (1 << (n*n))-1
    covers = [0]*(n*n)
    for i, (_, columns) in enumerate(candidates):
        for r, c in enumerate(columns):
            covers[r*n+c] |= 1 << i
    conflicts = []
    for _, columns in candidates:
        conflict = 0
        for r, c in enumerate(columns):
            conflict |= covers[r*n+c]
        conflicts.append(conflict)
    result, chosen = set(), []
    nodes, exhausted = 0, True

    def visit(covered, available):
        nonlocal nodes, exhausted
        nodes += 1
        if time.monotonic()-started >= seconds:
            exhausted = False
            return
        if covered == target:
            board = [[None]*n for _ in range(n)]
            for i in chosen:
                _, columns = candidates[i]
                symbol = columns.index(0)
                for r, c in enumerate(columns):
                    board[r][c] = symbol
            mate = validate_pair(first, board)[1]
            require(tuple(row[0] for row in mate) == tuple(range(n)), 'Mate canonical labeling changed')
            require(mate not in result, 'Exact cover enumerated a mate twice')
            result.add(mate)
            if limit is not None and len(result) >= limit:
                exhausted = False
            return
        uncovered = target ^ covered
        best = None
        while uncovered:
            bit = uncovered & -uncovered
            choices = covers[bit.bit_length()-1] & available
            if not choices:
                return
            if best is None or choices.bit_count() < best.bit_count():
                best = choices
            uncovered ^= bit
        while best and exhausted:
            bit = best & -best
            i = bit.bit_length()-1
            chosen.append(i)
            visit(covered | candidates[i][0], available & ~conflicts[i])
            chosen.pop()
            best ^= bit

    visit(0, (1 << len(candidates))-1)
    return {'mates': frozenset(result), 'complete': exhausted,
            'transversals': len(candidates), 'search_nodes': nodes}


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', choices=list('abcde'), required=True)
    parser.add_argument('--seconds', type=float, default=45)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    data = json.loads((STUDY_ROOT/'knuth-mates/instances.json').read_text())['cases'][args.case]
    require(normalized(data['original']) == tuple(map(tuple, data['normalized'])), 'Recorded normalization differs')
    result = mates(data['normalized'], args.limit, args.seconds)
    result['mates'] = sorted(result['mates'])
    result['case'] = args.case
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2)+'\n')
    print(args.case, 'mates', len(result['mates']), 'complete', result['complete'],
          'transversals', result['transversals'], 'nodes', result['search_nodes'])
