"""Original fixed-square CNF helpers, including the current driver's normalization."""
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch
from harness.common import STUDY_ROOT, require
from harness.native.latin_native import load
from harness.problems.latin_squares import validate
from harness.problems.latin_mates import canonical_mate
from harness.problems.knuth_mates import complete_mates, validate_fixture
from harness.problems.orthogonal_latin import validate_pair


def check(z3, kind, path):
    _, _, case, convention, *suffix = kind.split('-')
    witness = suffix == ['witness']
    require(not suffix or witness, 'Unknown fixed-square native profile')
    root = path.parents[2]
    helper = load('my_utils', root/'libs/my_utils.py')
    with patch.dict(sys.modules, {'my_utils': helper}):
        library = load('SAT_lib', root/'libs/SAT_lib.py')
    with patch.dict(sys.modules, {'my_utils': helper, 'SAT_lib': library}):
        latin = load('latin_utils', root/'latin/latin_utils.py')
    data = json.loads((STUDY_ROOT/'knuth-mates/instances.json').read_text())['cases'][case]
    validate_fixture(data)
    original = getattr(latin, 'tst_DEK_'+case)
    require(original == data['original'], 'Source fixed square differs from fixture')
    require(latin.normalize(original) == data['normalized'], 'Native driver normalization differs')
    first = validate(data[convention])
    n = len(first)
    printed = validate(data['published_mates_'+convention][0]) if witness else None

    def build(mate=None, orthogonal=True):
        sat = library.SAT_lib(SAT_solver='kissat', seed=0)
        a, b = [[[sat.alloc_BV(n) for _ in range(n)] for _ in range(n)] for _ in range(2)]
        latin.latin_add_constraints(n, sat, a)
        latin.latin_add_constraints(n, sat, b)
        latin.fix_square_to_hardcoded(sat, a, first, n)
        latin.fix_first_col_increasing(sat, b, n)
        if orthogonal:
            latin.make_mutually_orthogonal(n, sat, a, b)
        if mate is not None:
            latin.fix_square_to_hardcoded(sat, b, mate, n)
        variables = {i: z3.Bool(f'knuth_{i}') for i in range(1, sat.last_var+1)}
        solver = z3.Solver()
        solver.set(timeout=45000)
        solver.add([z3.Or([variables[i] if i > 0 else z3.Not(variables[-i]) for i in clause])
                    for clause in sat.CNF_clauses.values()])
        return solver, variables, b

    cyclic = tuple(tuple((r+c) % n for c in range(n)) for r in range(n))
    consistent, _, _ = build(cyclic, orthogonal=False)
    require(consistent.check() == z3.sat, 'Native fixed-square Latin base is inconsistent')
    expected = {printed} if witness else complete_mates(first) if case != 'e' else None
    solver, variables, cube = build(printed)
    actual = set()
    status = None
    for _ in range(len(expected)+1 if expected is not None else 1):
        status = solver.check()
        if status != z3.sat:
            break
        model = solver.model()
        rows = []
        for row in cube:
            values = []
            for bits in row:
                selected = [i for i, bit in enumerate(bits) if z3.is_true(model.eval(variables[bit]))]
                require(len(selected) == 1, 'Native mate cell is not one-hot')
                values.append(n-1-selected[0])
            rows.append(tuple(values))
        mate = validate_pair(first, rows)[1]
        require(mate == canonical_mate(mate), 'Native mate first column changed')
        require(mate not in actual, 'Native projection blocking repeated a mate')
        require(expected is None or mate in expected, 'Native mate differs from independent set')
        actual.add(mate)
        solver.add(z3.Or([z3.Not(variables[cube[r][c][n-1-mate[r][c]]])
                         for r in range(n) for c in range(n)]))
    reason = solver.reason_unknown() if status == z3.unknown else None
    if not reason:
        if expected is not None:
            require(status == z3.unsat and actual == expected, 'Native complete mate set differs')
        else:
            require(status == z3.sat and actual, 'Native mate synthesis has no witness')
    negative, _, _ = build(canonical_mate(first))
    require(negative.check() == z3.unsat, 'Native constraints accept repeated ordered pairs')
    return {'case': kind, 'status': 'inconclusive' if reason else 'passed',
            'source': 'latin/MOLS_naive/MOLS2_par.py', 'convention': convention,
            'workload': 'complete-projected-enumeration' if expected is not None else 'synthesis-witness',
            'solutions_checked': len(actual), 'reason_unknown': reason,
            'latin_base_consistent': True, 'repeated_pairs_rejected': True,
            'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'adaptation': 'Execute original Latin, fixed-square, first-column and orthogonality CNF helpers; Z3 solves unchanged clauses. Check actual normalize() against driver-coordinate fixtures. Original-coordinate profiles reproduce published output conventions. External SAT executables and proof certificates are not run.'}
