"""Validate original transversal enumeration and the exact-cover CNF builder."""
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch
from harness.common import STUDY_ROOT, require
from harness.native.latin_native import load
from harness.problems.latin_squares import validate
from harness.problems.latin_mates import transversals
from harness.problems.knuth_mates import complete_mates
from harness.problems.transversal_mates import decode


def check(z3, kind, path):
    case = kind.rsplit('-', 1)[1]
    root = path.parents[2]
    helper = load('my_utils', root/'libs/my_utils.py')
    with patch.dict(sys.modules, {'my_utils': helper}):
        library = load('SAT_lib', root/'libs/SAT_lib.py')
    with patch.dict(sys.modules, {'my_utils': helper, 'SAT_lib': library}):
        latin = load('latin_utils', root/'latin/latin_utils.py')
    data = json.loads((STUDY_ROOT/'knuth-mates/instances.json').read_text())['cases'][case]
    first = validate(data['original'])
    require(first == validate(getattr(latin, 'tst_DEK_'+case)), 'Source first square differs')
    n = len(first)
    source = []
    total = latin.find_transversals(first, source)
    require(total == len(source), 'Native transversal count differs from its list')
    candidates = transversals(first)
    columns = []
    for candidate in source:
        require(len(candidate) == n and {r for r, c, s in candidate} == set(range(n)),
                'Native transversal rows repeat')
        require(all(first[r][c] == symbol for r, c, symbol in candidate), 'Native transversal symbol differs')
        columns.append(tuple(c for r, c, s in sorted(candidate)))
    require(len(set(columns)) == total and set(columns) == {c for _, c in candidates},
            'Native and independent complete transversal sets differ')
    if case == 'e':
        return {'case': kind, 'status': 'passed', 'transversals': total,
                'workload': 'complete-candidate-set-comparison',
                'limitation': 'No complete mate or exact-cover enumeration for square (e).'}

    matrix = [[r*n+c in {r0*n+c0 for r0, c0 in enumerate(cols)}
               for r in range(n) for c in range(n)] for cols in columns]
    captured, hot = [], []
    original_one_hot = library.SAT_lib.make_one_hot

    class Captured(Exception):
        pass

    def capture_solve(sat):
        captured.append(sat)
        raise Captured()

    def capture_one_hot(sat, variables):
        hot.append(tuple(variables))
        return original_one_hot(sat, variables)

    with patch.object(library.SAT_lib, 'solve', capture_solve), \
         patch.object(library.SAT_lib, 'make_one_hot', capture_one_hot):
        try:
            next(library.solve_exact_cover(matrix, SAT_solver='kissat', proof=False, threads=1))
        except Captured:
            pass
    require(len(captured) == 1 and len(hot) == n*n, 'Native exact-cover constraint builder changed')
    sat = captured[0]
    by_variable = {}
    for cell, variables in enumerate(hot):
        for var in variables:
            by_variable.setdefault(var, set()).add(cell)
    by_cells = {frozenset(cells): var for var, cells in by_variable.items()}
    require(len(by_cells) == len(candidates), 'Native selector mapping is not bijective')
    selected_vars = [by_cells[frozenset(r*n+c for r, c in enumerate(cols))] for _, cols in candidates]
    variables = {i: z3.Bool(f'cover_{i}') for i in range(1, sat.last_var+1)}
    solver = z3.Solver()
    solver.set(timeout=45000)
    solver.add([z3.Or([variables[i] if i > 0 else z3.Not(variables[-i]) for i in clause])
                for clause in sat.CNF_clauses.values()])
    expected, actual = complete_mates(first), set()
    status = None
    for _ in range(len(expected)+1):
        status = solver.check()
        if status != z3.sat:
            break
        model = solver.model()
        selected = [i for i, v in enumerate(selected_vars) if z3.is_true(model.eval(variables[v]))]
        mate = decode(first, candidates, selected)
        require(mate in expected and mate not in actual, 'Native exact cover differs or repeats')
        actual.add(mate)
        solver.add(z3.Or([z3.Not(variables[selected_vars[i]]) for i in selected]))
    reason = solver.reason_unknown() if status == z3.unknown else None
    if not reason:
        require(status == z3.unsat and actual == expected, 'Native complete exact covers differ')
    return {'case': kind, 'status': 'inconclusive' if reason else 'passed',
            'transversals': total, 'solutions_checked': len(actual), 'reason_unknown': reason,
            'workload': 'complete-projected-enumeration',
            'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'adaptation': 'Run original find_transversals and solve_exact_cover up to the solver call; solve its unchanged CNF with Z3. Candidate sets agree with independent enumeration. Reconstruct the canonical mate directly from selected transversals. External SAT executables, the source second-stage mate solver, and proof certificates are not run.'}
