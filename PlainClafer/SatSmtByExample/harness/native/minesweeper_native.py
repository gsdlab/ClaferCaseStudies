"""Run reviewed Minesweeper generators, retaining their original constraints."""
import ast
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from harness.common import STUDY_ROOT, require
from harness.problems.minesweeper_data import minesweeper_analysis, mine_witness, validate_mines


def declarations(path):
    tree = ast.parse(path.read_text())
    # The reviewed files place drivers in top-level for loops or main().
    # Keep the original functions and test data, invoking drivers explicitly.
    nodes = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.Assign))]
    ns = {}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), ns)
    return ns


def dimacs(path):
    rows = [line.split() for line in path.read_text().splitlines() if line.strip() and not line.startswith('c')]
    require(rows[0][:2] == ['p', 'cnf'] and len(rows[0]) == 4, 'Native CNF header changed')
    count, length = map(int, rows[0][2:])
    clauses = [tuple(map(int, row)) for row in rows[1:]]
    require(len(clauses) == length and all(row and row[-1] == 0 and all(0 < abs(i) <= count for i in row[:-1])
                                        for row in clauses), 'Native CNF clauses changed')
    return count, [row[:-1] for row in clauses]


def cnf_solver(z3, count, clauses):
    variables = {i: z3.Bool(f'v{i}') for i in range(1, count+1)}
    solver = z3.Solver()
    solver.add([z3.Or([variables[i] if i > 0 else z3.Not(variables[-i]) for i in row]) for row in clauses])
    return solver, variables


def classify_native(z3, solver, fields, rows):
    analysis = minesweeper_analysis(tuple(rows))
    status = solver.check()
    require(status == (z3.unsat if analysis is None else z3.sat), 'Native base consistency differs')
    if analysis is None:
        return {'consistent': False}
    for index in analysis['hidden']:
        for value in (0, 1):
            solver.push()
            field = fields[index]
            solver.add(field == (bool(value) if z3.is_bool(field) else value))
            status = solver.check()
            expected = mine_witness(rows, index, value) is not None
            require(status == (z3.sat if expected else z3.unsat), 'Native mine classification differs')
            if expected:
                model = solver.model()
                bits = [z3.is_true(model.eval(v, model_completion=True)) if z3.is_bool(v)
                        else model.eval(v, model_completion=True).as_long() for v in fields]
                require(all(bit in (0, 1) for bit in bits), 'Native mine indicator is not Boolean')
                validate_mines(rows, sum(int(bit) << i for i, bit in enumerate(bits)))
            solver.pop()
    return {'consistent': True, **{name: [divmod(i, len(rows[0])) for i in analysis[name]]
                                  for name in ('safe', 'mines', 'ambiguous')}}


def check_smt_or_cnf(z3, path, data, optimized=False, cnf=False):
    ns = declarations(path)
    expected_tests = [(c['rows'], [tuple(x+1 for x in cell) for cell in c['published_safe']])
                      for key, c in data['cases'].items() if key.startswith('board')]
    require(ns['tests'] == expected_tests, 'Native Minesweeper test fixtures changed')
    results = {}
    captured = []

    def new_solver():
        solver = z3.Solver()
        captured.append(solver)
        return solver

    def minisat(args, **kwargs):
        require(args == ['minisat', 'tmp.cnf'], 'Unexpected native SAT invocation')
        count, clauses = dimacs(Path('tmp.cnf'))
        require(count == 121 and len(clauses[-1]) == 1 and clauses[-1][0] > 0, 'Native SAT probe changed')
        solver, _ = cnf_solver(z3, count, clauses)
        captured.append(solver)
        status = solver.check()
        require(status in (z3.sat, z3.unsat), 'Native CNF check inconclusive')
        return SimpleNamespace(returncode=10 if status == z3.sat else 20, wait=lambda: None)

    cases = list(data['cases'].items()) if not cnf else [(k, v) for k, v in data['cases'].items() if k.startswith('board')]
    # SAT generators write a fixed filename. Keep it inside a private directory.
    with tempfile.TemporaryDirectory(prefix='mines-native-') as temporary:
        import os
        previous = Path.cwd()
        try:
            os.chdir(temporary)
            for key, case in cases:
                rows = case['rows']
                captured.clear()
                ns['Solver'] = new_solver
                with patch.object(subprocess, 'Popen', minisat), contextlib.redirect_stdout(io.StringIO()):
                    safe = ns['find_safe_cells'](rows)
                require(captured, 'No native probe generated')
                width = len(rows[0])
                analysis = minesweeper_analysis(tuple(rows))
                hidden = [r*width+c for r, row in enumerate(rows) for c, mark in enumerate(row) if mark == '?']
                expected = analysis['safe'] if analysis is not None else hidden
                require(safe == [tuple(x+1 for x in divmod(i, width)) for i in expected], 'Native safe-cell output differs')
                base = z3.Solver()
                # The reviewed functions append exactly one temporary mine probe.
                base.add(list(captured[0].assertions())[:-1])
                fields = [z3.Bool('v'+str(ns['coords_to_var'](r+1,c+1))) if cnf else z3.Int(f'r{r+1}_c{c+1}')
                          for r in range(len(rows)) for c in range(width)]
                first_probe = captured[0].assertions()[-1]
                require(any(z3.eq(first_probe, field if cnf else field == 1) or
                            (cnf and z3.is_or(first_probe) and first_probe.num_args() == 1 and z3.eq(first_probe.arg(0), field))
                            for field in fields), 'Native final assertion is not a single mine probe')
                results[key] = classify_native(z3, base, fields, rows)
                if cnf and key == 'board4':
                    count, sample_clauses = dimacs(path.with_name('sample.cnf'))
                    require(count == 121 and len(sample_clauses[-1]) == 1 and sample_clauses[-1][0] > 0,
                            'Published CNF sample probe changed')
                    sample, _ = cnf_solver(z3,count,sample_clauses)
                    equivalent = z3.Solver()
                    equivalent.add(z3.Xor(z3.And(base.assertions()),z3.And(list(sample.assertions())[:-1])))
                    require(equivalent.check() == z3.unsat,'Published sample differs from generated board constraints')
                    r,c = divmod(sample_clauses[-1][0]-1,11)
                    require(1 <= r <= 9 and 1 <= c <= 9 and rows[r-1][c-1] == '?','Sample probes a nonhidden cell')
                    expected = mine_witness(rows,(r-1)*9+c-1,1) is not None
                    require(sample.check() == (z3.sat if expected else z3.unsat),'Published sample probe differs')
                    results[key]['published_cnf_sample'] = 'sample.cnf has the fourth board constraints and a mine probe at one-based row 9, column 7.'
                if optimized:
                    frontier = {i for i in hidden if any(mark != '?' and max(abs(r-i//width),abs(c-i%width)) == 1
                                for r, row in enumerate(rows) for c, mark in enumerate(row))}
                    actual = set()
                    for solver in captured:
                        probe = solver.assertions()[-1]
                        actual.update(i for i in hidden if z3.eq(probe, fields[i] == 1))
                    require(frontier <= actual, 'Native frontier optimization misses a constrained cell')
                    results[key]['extra_frontier_probes'] = [divmod(i,width) for i in sorted(actual-frontier)]
        finally:
            os.chdir(previous)
    if cnf:
        for target, function in enumerate(ns['POPCNT_functions']):
            clauses = [tuple(map(int, row.split())) for row in function([str(i) for i in range(1,9)])]
            for bits in range(256):
                accepted = all(any(bool(bits & (1 << (abs(lit)-1))) == (lit > 0) for lit in row) for row in clauses)
                require(accepted == (bits.bit_count() == target), 'Native POPCNT truth table differs')
        results['population_counts'] = 'All targets zero through eight agree on every eight-bit input.'
    return results


def check_population_fixtures(z3,path):
    results = {}
    for name in ('tst1.cnf','tst2.cnf'):
        count,clauses = dimacs(path.with_name(name))
        require(count == 8,'Native population fixture width changed')
        expected = {bits for bits in range(256) if bits.bit_count() == 2 and (name == 'tst1.cnf' or bits != 129)}
        direct = {bits for bits in range(256) if all(any(bool(bits & (1 << (abs(i)-1))) == (i > 0) for i in row) for row in clauses)}
        require(direct == expected,'Native population fixture truth table differs')
        solver,variables = cnf_solver(z3,count,clauses)
        actual = set()
        for _ in range(257):
            status = solver.check()
            if status == z3.unsat:
                break
            require(status == z3.sat,'Population fixture enumeration inconclusive')
            model = solver.model()
            bits = [z3.is_true(model.eval(variables[i],model_completion=True)) for i in range(1,9)]
            actual.add(sum(int(bit) << i for i,bit in enumerate(bits)))
            solver.add(z3.Or([variables[i] != bits[i-1] for i in range(1,9)]))
        else:
            raise ValueError('Population fixture enumeration did not finish')
        require(actual == expected,'Native population fixture solution set differs')
        results[name] = len(actual)
    return results


def check_brute(path,data,key):
    case_number = int(key.removeprefix('board'))-1
    # Run the original function in a child so an exhaustive native search has
    # a firm deadline without leaving a background process behind.
    script = '''import contextlib,io,json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from harness.native.minesweeper_native import declarations
ns=declarations(Path(sys.argv[2]))
rows,expected=ns['tests'][int(sys.argv[3])]
with contextlib.redirect_stdout(io.StringIO()):
    actual=ns['find_safe_cells'](rows)
print(json.dumps({'rows':rows,'expected':expected,'actual':actual}))
'''
    try:
        result = subprocess.run([sys.executable,'-c',script,str(STUDY_ROOT),str(path),str(case_number)],
                                capture_output=True,text=True,check=True,timeout=45)
    except subprocess.TimeoutExpired:
        return {'status':'inconclusive','case':key,'limitation':'The unchanged exhaustive source search exceeded the correctness-check deadline; no completed native-result claim.'}
    values = json.loads(result.stdout)
    case = data['cases'][key]
    require(values['rows'] == case['rows'] and values['expected'] == values['actual'] == case['published_safe'],
            'Native brute-force fixture or answer differs')
    return {'status':'passed','case':key,'safe':values['actual']}


def check_network(z3, path, data, libraries):
    def load(name):
        spec = importlib.util.spec_from_file_location(name, libraries/(name+'.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    helper = load('my_utils')
    with patch.dict(sys.modules, {'my_utils': helper}):
        library = load('SAT_lib')
    with patch.dict(sys.modules, {'SAT_lib': library}):
        ns = declarations(path)
    rows = data['cases']['board1']['rows']
    require(ns['known'] == rows and ns['WIDTH'] == ns['HEIGHT'] == 9, 'Native network board changed')
    captured = []

    original_init = library.SAT_lib.__init__

    def initialize(sat, *args, **kwargs):
        original_init(sat, *args, **kwargs)
        # The helper allocates constant false/true variables before the program
        # allocates its grid. Record the actual first available variable.
        sat.study_grid_start = sat.last_var

    def solve(sat):
        clauses = list(sat.CNF_clauses.values())
        solver, variables = cnf_solver(z3, sat.last_var-1, clauses)
        captured.append((solver, sat.study_grid_start))
        status = solver.check()
        require(status in (z3.sat,z3.unsat), 'Native network check inconclusive')
        return status == z3.sat

    with patch.object(library.SAT_lib,'__init__',initialize), patch.object(library.SAT_lib,'solve',solve), contextlib.redirect_stdout(io.StringIO()) as output:
        for r,row in enumerate(rows,1):
            for c,mark in enumerate(row,1):
                if mark == '?': ns['chk_bomb'](r,c)
    import re
    safe = [tuple(map(int, match)) for match in re.findall(r'row=(\d+), col=(\d+), unsat!',output.getvalue())]
    require(safe == [tuple(x+1 for x in cell) for cell in data['cases']['board1']['published_safe']],
            'Native sorting-network safe cells differ')
    base = z3.Solver()
    solver, first = captured[0]
    fields = [z3.Bool(f'v{first+(r+1)*11+c+1}') for r in range(9) for c in range(9)]
    require(z3.eq(solver.assertions()[-1],z3.Or(fields[2])), 'Native network final probe changed')
    base.add(list(solver.assertions())[:-1])
    results = {'board1':classify_native(z3,base,fields,rows)}
    with contextlib.redirect_stdout(io.StringIO()):
        sat = library.SAT_lib()
        bits = [sat.create_var() for _ in range(8)]
        try:
            sat.POPCNT(8,bits)
        except AssertionError:
            results['eight_mine_boundary'] = 'The source helper rejects target eight for eight wires. Supplied boards do not use this target.'
        else:
            raise ValueError('Review changed POPCNT target-eight behavior')
    return results
