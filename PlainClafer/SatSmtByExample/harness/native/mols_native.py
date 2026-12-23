"""Run the original pair-orthogonality CNF generators at the selected source parameters."""
import ast
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch
from harness.native.latin_native import load
from harness.common import STUDY_ROOT, require
from harness.problems.orthogonal_latin import pairs, validate_pair


def check(z3, kind, path):
    parts = kind.split('-')
    n = int(parts[1])
    witness = parts[-1] == 'witness'
    normalized = witness or parts[-1] == 'normalized'
    root = path.parents[2]
    helper = load('my_utils', root/'libs/my_utils.py')
    with patch.dict(sys.modules, {'my_utils': helper}):
        library = load('SAT_lib', root/'libs/SAT_lib.py')
    with patch.dict(sys.modules, {'my_utils': helper, 'SAT_lib': library}):
        latin = load('latin_utils', root/'latin/latin_utils.py')
    tree = ast.parse(path.read_text())
    options = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
               and isinstance(node.func, ast.Attribute) and node.func.attr == 'add_argument']
    defaults = {node.args[0].value: {kw.arg: ast.literal_eval(kw.value) for kw in node.keywords
                                    if kw.arg in ('default', 'action') and isinstance(kw.value, ast.Constant)}
                for node in options if node.args and isinstance(node.args[0], ast.Constant)}
    require(defaults['--size']['default'] == 8 and defaults['--normalize']['default'] is False,
            'Original orthogonal-square defaults changed')
    printed = None
    if witness:
        data = json.loads((STUDY_ROOT/'orthogonal-latin/instances.json').read_text())['witnesses'][str(n)]
        printed = validate_pair(data['first'], data['mate'], normalized)

    def build(binding=None):
        sat = library.SAT_lib(SAT_solver='kissat', seed=0)
        cubes = [[[sat.alloc_BV(n) for _ in range(n)] for _ in range(n)] for _ in range(2)]
        a, b = cubes
        latin.latin_add_constraints(n, sat, a)
        latin.latin_add_constraints(n, sat, b)
        latin.make_mutually_orthogonal(n, sat, a, b)
        if normalized:
            latin.fix_first_row_increasing(sat, a, n)
            latin.fix_first_col_increasing(sat, a, n)
            latin.fix_first_col_increasing(sat, b, n)
        if binding is not None:
            for cube, square in zip(cubes, binding):
                latin.fix_square_to_hardcoded(sat, cube, square, n)
        variables = {i: z3.Bool(f'mols_{i}') for i in range(1, sat.last_var+1)}
        solver = z3.Solver()
        solver.set(timeout=45000)
        solver.add([z3.Or([variables[i] if i > 0 else z3.Not(variables[-i]) for i in clause])
                    for clause in sat.CNF_clauses.values()])
        return solver, variables, cubes

    solver, variables, cubes = build(printed)
    expected = pairs(n, normalized) if n <= 3 else {printed} if printed is not None else None
    actual = set()
    status = None
    for _ in range(len(expected)+1 if expected is not None else 1):
        status = solver.check()
        if status != z3.sat:
            break
        model = solver.model()
        matrices = []
        for cube in cubes:
            matrix = []
            for row in cube:
                values = []
                for bits in row:
                    selected = [i for i, bit in enumerate(bits) if z3.is_true(model.eval(variables[bit]))]
                    require(len(selected) == 1, 'Native incidence cell is not one-hot')
                    values.append(n-1-selected[0])
                matrix.append(tuple(values))
            matrices.append(tuple(matrix))
        pair = validate_pair(*matrices, normalized)
        require(pair not in actual, 'Native projection blocking repeated an orthogonal pair')
        actual.add(pair)
        # Block the chosen symbols, not auxiliary Boolean identities.
        solver.add(z3.Or([z3.Not(variables[cubes[k][r][c][n-1-pair[k][r][c]]])
                          for k in range(2) for r in range(n) for c in range(n)]))
    if expected is not None and status != z3.unknown:
        require(status == z3.unsat and actual == expected, 'Complete native orthogonal-pair set differs')
    elif expected is None and status != z3.unknown:
        require(status == z3.sat and actual, 'Native synthesis did not find an orthogonal pair')
    reason = solver.reason_unknown() if status == z3.unknown else None
    cyclic = tuple(tuple((r+c) % n for c in range(n)) for r in range(n))
    negative, _, _ = build((cyclic, cyclic))
    require(negative.check() == z3.unsat, 'Original native constraints accept identical Latin squares')
    return {'case': kind, 'source': 'latin/MOLS_naive/MOLS2_par.py',
            'status': 'inconclusive' if reason else 'passed', 'order': n, 'normalized': normalized,
            'workload': 'complete-projected-enumeration' if expected is not None else 'synthesis-witness',
            'solutions_checked': len(actual), 'identical_pair_rejected': True,
            'reason_unknown': reason, 'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'adaptation': 'Invoke the original Latin, ordered-pair and normalization CNF generators with matching parameters; Z3 solves unchanged clauses. Witness profiles also use the original fixed-square helper. External SAT engines and --first preprocessing are not run.'}
