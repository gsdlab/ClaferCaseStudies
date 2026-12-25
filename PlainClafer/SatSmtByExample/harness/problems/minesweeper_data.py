"""Independent finite Minesweeper reasoning and witness validation.

The reference search visits Boolean assignments in each connected clue
component. Unconstrained cells remain free components; no total mine count
is inferred from the screenshots or supplied answers.
"""
from functools import lru_cache
from math import prod
from itertools import product


def check_board(rows):
    if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError('Minesweeper board must be a nonempty rectangle')
    if any(mark not in '012345678?' for row in rows for mark in row):
        raise ValueError('Unknown Minesweeper cell marker')


def validate_mines(rows, mines):
    check_board(rows)
    width = len(rows[0])
    if type(mines) is not int or mines < 0 or mines >= 1 << (len(rows)*width):
        raise ValueError('Mine bitmap is outside the board')
    positions = [(i//width, i%width) for i in range(len(rows)*width) if mines & (1 << i)]
    for r, row in enumerate(rows):
        for c, mark in enumerate(row):
            if mark == '?':
                continue
            if mines & (1 << (r*width+c)):
                raise ValueError('A revealed clue contains a mine')
            # Direct geometric counting, separate from the generated offset lists.
            if sum(max(abs(r-a), abs(c-b)) == 1 for a, b in positions) != int(mark):
                raise ValueError('Mine placement violates a clue')
    return mines


@lru_cache(None)
def minesweeper_analysis(rows):
    check_board(rows)
    width = len(rows[0])
    hidden = tuple(r*width+c for r, row in enumerate(rows) for c, mark in enumerate(row) if mark == '?')
    equations = []
    graph = {i: set() for i in hidden}
    for r, row in enumerate(rows):
        for c, mark in enumerate(row):
            if mark == '?':
                continue
            neighbours = frozenset(i for i in hidden if max(abs(r-i//width), abs(c-i%width)) == 1)
            if int(mark) > len(neighbours):
                return None
            if neighbours:
                equations.append((neighbours, int(mark)))
                for i in neighbours:
                    graph[i].update(neighbours-{i})
    components = []
    unseen = set(hidden)
    while unseen:
        pending = [min(unseen)]
        members = set()
        while pending:
            i = pending.pop()
            if i not in members:
                members.add(i)
                pending.extend(graph[i]-members)
        unseen -= members
        constraints = [(scope, target) for scope, target in equations if scope & members]
        order = sorted(members, key=lambda i: (-sum(i in scope for scope, _ in constraints), i))
        incident = {i: [j for j, (scope, _) in enumerate(constraints) if i in scope] for i in order}
        totals = [0]*len(constraints)
        remaining = [len(scope) for scope, _ in constraints]
        solutions = []

        def visit(position, mask):
            if position == len(order):
                solutions.append(mask)
                return
            i = order[position]
            touched = incident[i]
            for value in (0, 1):
                for j in touched:
                    remaining[j] -= 1
                    totals[j] += value
                if all(totals[j] <= constraints[j][1] <= totals[j]+remaining[j] for j in touched):
                    visit(position+1, mask | (value << i))
                for j in touched:
                    remaining[j] += 1
                    totals[j] -= value

        visit(0, 0)
        if not solutions:
            return None
        components.append((tuple(sorted(members)), tuple(solutions)))
    possible, necessary, witness = 0, 0, 0
    for members, solutions in components:
        may, must = 0, sum(1 << i for i in members)
        for mask in solutions:
            may |= mask
            must &= mask
        possible |= may
        necessary |= must
        witness |= solutions[0]
    validate_mines(rows, witness)
    return {
        'hidden': hidden,
        'components': tuple(components),
        'safe': tuple(i for i in hidden if not possible & (1 << i)),
        'mines': tuple(i for i in hidden if necessary & (1 << i)),
        'ambiguous': tuple(i for i in hidden if possible & (1 << i) and not necessary & (1 << i)),
        'count': prod(len(solutions) for _, solutions in components),
        'witness': witness,
    }


def mine_witness(rows, index, value):
    analysis = minesweeper_analysis(tuple(rows))
    if analysis is None or index not in analysis['hidden'] or value not in (0, 1):
        raise ValueError('Invalid mine probe')
    witness = 0
    for members, solutions in analysis['components']:
        choices = [mask for mask in solutions if index not in members or bool(mask & (1 << index)) == bool(value)]
        if not choices:
            return None
        witness |= choices[0]
    return validate_mines(rows, witness)


def mine_layouts(rows):
    analysis = minesweeper_analysis(tuple(rows))
    if analysis is None:
        return set()
    return {(sum(parts),) for parts in product(*(solutions for _,solutions in analysis['components']))}
