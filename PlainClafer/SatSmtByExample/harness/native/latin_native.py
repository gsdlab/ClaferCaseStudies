"""Check original Latin CNF generation, retaining the source's bit-vector convention."""
import ast
import hashlib
import importlib.util
import sys
from unittest.mock import patch
from harness.problems.latin_squares import PRINTED, require, squares, validate


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(z3, path):
    libraries = path.parents[1]/'libs'
    helper = load('my_utils', libraries/'my_utils.py')
    with patch.dict(sys.modules, {'my_utils': helper}):
        library = load('SAT_lib', libraries/'SAT_lib.py')
    with patch.dict(sys.modules, {'my_utils': helper, 'SAT_lib': library}):
        latin = load('latin_utils', path)
    driver = path.parent/'simple/LS.py'
    declarations = [node for node in ast.walk(ast.parse(driver.read_text())) if isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute) and node.func.attr == 'add_argument']
    size_option = next(node for node in declarations if node.args and isinstance(node.args[0], ast.Constant)
                       and node.args[0].value == '--size')
    require(next(ast.literal_eval(k.value) for k in size_option.keywords if k.arg == 'default') == 8,
            'Original Latin driver default changed')
    outcomes = []
    for n, reduced, printed in ((3, False, False), (4, False, False), (4, True, False),
                               (6, True, True), (8, False, False), (8, True, False)):
        sat = library.SAT_lib(SAT_solver='kissat', seed=0)
        cube = [[sat.alloc_BV(n) for _ in range(n)] for _ in range(n)]
        latin.latin_add_constraints(n, sat, cube)
        if reduced:
            latin.fix_first_row_increasing(sat, cube, n)
            latin.fix_first_col_increasing(sat, cube, n)
        if printed:
            latin.fix_square_to_hardcoded(sat, cube, PRINTED, n)
        variables = {i: z3.Bool(f'latin{n}_{i}') for i in range(1, sat.last_var+1)}
        solver = z3.Solver()
        solver.set(timeout=45000)
        solver.add([z3.Or([variables[i] if i > 0 else z3.Not(variables[-i]) for i in clause])
                    for clause in sat.CNF_clauses.values()])
        # SAT_lib alloc_BV, n_to_BV and get_square all use most-significant-bit first.
        cells = [[z3.Sum([z3.If(variables[v], n-1-i, 0) for i, v in enumerate(bits)])
                  for bits in row] for row in cube]
        expected = squares(n, reduced) if n <= 4 else {PRINTED} if printed else None
        actual = set()
        limit = len(expected)+1 if expected is not None else 1
        for _ in range(limit):
            status = solver.check()
            if status == z3.unsat:
                break
            require(status == z3.sat, 'Native Latin CNF check is inconclusive')
            model = solver.model()
            square = tuple(tuple(model.eval(cell).as_long() for cell in row) for row in cells)
            validate(square, reduced)
            require(square not in actual, 'Repeated native square after projection blocking')
            actual.add(square)
            solver.add(z3.Or([cell != square[r][c] for r, row in enumerate(cells) for c, cell in enumerate(row)]))
        require(actual, 'Native Latin profile has no witness')
        if expected is not None:
            require(status == z3.unsat and actual == expected, 'Complete native Latin solution set differs')
        outcomes.append({'order': n, 'reduced': reduced, 'printed_witness': printed,
                         'workload': 'complete-enumeration' if expected is not None else 'synthesis-witness',
                         'solutions_checked': len(actual)})
    large_path = path.parent/'simple/L180.txt'
    large = [tuple(map(int, words)) for line in large_path.read_text().splitlines()
             if len(words := line.split()) == 180 and all(word.isdecimal() for word in words)]
    require(len(large) == 180, 'Expected one complete published order-180 square')
    validate(large)
    return {'source': 'latin/latin_utils.py', 'status': 'passed',
            'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'profiles': outcomes,
            'supplied_order_180': 'Every row and column validated independently; no Clafer model claimed.',
            'adaptation': 'Original library and Latin constraint functions generate unchanged CNF. Z3 solves those clauses. External Kissat/CaDiCaL/Gimsatul executables and randomized driver modes are not run.'}
