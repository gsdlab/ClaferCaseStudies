"""Read the book's literal schedule tables; this source has no executable solver."""
import json
import re
from itertools import combinations, product
from pathlib import Path
from harness.common import STUDY_ROOT, require
from harness.problems.latin_schedules import validate_schedule, coverage


def extract(text):
    tables = re.findall(r'\\begin\{tabular\}(.*?)\\end\{tabular\}', text, re.S)
    listings = re.findall(r'\\begin\{lstlisting\}(.*?)\\end\{lstlisting\}', text, re.S)
    require(len(tables) == 3 and len(listings) == 2, 'Published schedule layout changed')
    options = list(map(int, re.findall(r'Opt\.options ([1-4])', tables[0])))
    require(len(options) == 16, 'Single-parameter table changed')
    result = {'1': validate_schedule([[[v-1 for v in options[r*4:r*4+4]] for r in range(4)]])}
    for count, listing, table in zip((2, 3), listings, tables[1:]):
        lines = listing.strip().splitlines()
        require(lines[0].startswith('first:'), 'Published square heading changed')
        grids = [[[] for _ in range(4)] for _ in range(count)]
        for r, line in enumerate(lines[1:5]):
            cells = line.split('|')
            require(len(cells) == count, 'Published square columns changed')
            for k, cell in enumerate(cells):
                grids[k][r] = list(map(int, cell.split()))
        matrices = validate_schedule(grids)
        combined = re.findall(r'[0-3](?:\+[0-3]){'+str(count-1)+'}', table)
        require(combined == ['+'.join(str(m[r][c]) for m in matrices)
                             for r in range(4) for c in range(4)],
                'Printed schedule differs from its Latin squares')
        result[str(count)] = matrices
    return result


def check(path):
    actual = extract(path.read_text())
    fixture = json.loads((STUDY_ROOT/'latin-schedules/instances.json').read_text())
    require(actual == {k: validate_schedule(v) for k, v in fixture['witnesses'].items()},
            'Source tables differ from retained fixtures')
    profiles = []
    for k, matrices in actual.items():
        count = int(k)
        for cols in combinations(range(count+2), 2):
            require(coverage(matrices, cols) == frozenset(product(range(4), repeat=2)),
                    'Source schedule misses factor pairs')
        profiles.append({'parameters': count, 'runs': 16, 'all_factor_pairs_covered': True,
                         'compiler_optimization_framework_triples':
                             len(coverage(matrices, (1, 2, 3))) if count >= 2 else None})
    return {'case': 'latin-schedules', 'status': 'passed', 'profiles': profiles,
            'adaptation': 'Parse original LaTeX grids and schedule tables, compare every value with fixtures, and enumerate factor coverage. No native solver execution is claimed.',
            'source_discrepancy': 'Sixteen runs cover sixteen of sixty-four compiler/optimization/framework triples, despite the prose claim of all triples. Pairwise coverage holds.'}
