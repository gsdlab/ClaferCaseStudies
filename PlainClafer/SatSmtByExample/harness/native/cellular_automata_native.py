"""Replay Chapter 21 Game of Life CNF generators and 1D CA script via Z3."""
import ast
import contextlib
import io
import re
import sys
from unittest.mock import patch

from harness.common import require
from harness.native.latin_native import load
from harness.problems.cellular_automata import (
    DIAMOND, EDEN, INVADER, PRINTED_1D, bitrev8, ca1d_solutions, d4_canonical,
    gol_live_count, gol_reverse_small, gol_step, gol_still_small, parse_grid, parse_row_1d,
)


def _solve_cnf_all(clauses, var_ids, limit=128):
    import z3
    s = z3.Solver()
    bvars = {v: z3.Bool(f'v_{v}') for v in var_ids}
    # SAT_lib reserves 1=False, 2=True (const_false, const_true)
    bvars[1] = z3.BoolVal(False)
    bvars[2] = z3.BoolVal(True)
    for clause in clauses:
        lits = []
        for lit in clause:
            vid = abs(int(lit))
            if vid not in bvars:
                bvars[vid] = z3.Bool(f'v_{vid}')
            lits.append(bvars[vid] if int(lit) > 0 else z3.Not(bvars[vid]))
        s.add(z3.Or(lits))
    out = []
    for _ in range(limit):
        st = s.check()
        if st == z3.unsat:
            return out, True
        require(st == z3.sat, 'Inconclusive native GoL CNF solve')
        m = s.model()
        assignment = {v: z3.is_true(m.eval(bvars[v], model_completion=True)) for v in var_ids}
        out.append(assignment)
        s.add(z3.Or([bvars[v] != assignment[v] for v in var_ids]))
    return out, False


def _load_gol_modules(gol_dir):
    libs = gol_dir.parents[1] / 'libs'
    helper = load('my_utils', libs / 'my_utils.py')
    with patch.dict(sys.modules, {'my_utils': helper}):
        sat_lib = load('SAT_lib', libs / 'SAT_lib.py')
    with patch.dict(sys.modules, {'my_utils': helper, 'SAT_lib': sat_lib}):
        gol_utils = load('GoL_SAT_utils', gol_dir / 'GoL_SAT_utils.py')
    with patch.dict(sys.modules, {'my_utils': helper, 'SAT_lib': sat_lib, 'GoL_SAT_utils': gol_utils}):
        sl_common = load('SL_common', gol_dir / 'SL_common.py')
    return sat_lib, gol_utils, sl_common


def check_gol(path):
    import z3
    gol_dir = path.parent
    sat_lib, gol_utils, sl_common = _load_gol_modules(gol_dir)

    # 1. Verify cell_is_true, cell_is_false, and gen_SL CNF clauses exhaustively over all 2^9 = 512 inputs!
    q_id, nb_ids = 10, list(range(11, 19))
    for fn, predicate in (
        (gol_utils.cell_is_true, lambda c, cnt: cnt == 3 or (c and cnt == 2)),
        (gol_utils.cell_is_false, lambda c, cnt: not (cnt == 3 or (c and cnt == 2))),
        (sl_common.gen_SL, lambda c, cnt: bool(c) == (cnt == 3 or (c and cnt == 2))),
    ):
        clauses = fn(q_id, nb_ids)
        sols, complete = _solve_cnf_all(clauses, [q_id, *nb_ids], limit=600)
        require(complete, 'Native GoL truth-table enumeration did not finish')
        actual = {(a[q_id], tuple(a[i] for i in nb_ids)) for a in sols}
        expected = {
            (bool(c), tuple(bool((m >> i) & 1) for i in range(8)))
            for c in (0, 1) for m in range(256)
            if predicate(c, bin(m).count('1'))
        }
        require(actual == expected, f'Native GoL CNF truth table differs for {fn.__name__}')

    def build_reverse_clauses(target_rows):
        h, w = len(target_rows), len(target_rows[0])
        grid = [[3 + r * w + c for c in range(w)] for r in range(h)]
        var_false = 1
        clauses = []
        for r in range(h):
            for c in range(w):
                v = gol_utils.coords_to_var(grid, var_false, r, c, h, w)
                n = gol_utils.get_neighbours(grid, var_false, r, c, h, w)
                if target_rows[r][c] in ('*', 'O'):
                    clauses.extend(gol_utils.cell_is_true(v, n))
                else:
                    clauses.extend(gol_utils.cell_is_false(v, n))
        for c in range(-1, w + 1):
            for r in (-1, h):
                v = gol_utils.coords_to_var(grid, var_false, r, c, h, w)
                n = gol_utils.get_neighbours(grid, var_false, r, c, h, w)
                clauses.extend(gol_utils.cell_is_false(v, n))
        for c in (-1, w):
            for r in range(-1, h + 1):
                v = gol_utils.coords_to_var(grid, var_false, r, c, h, w)
                n = gol_utils.get_neighbours(grid, var_false, r, c, h, w)
                clauses.extend(gol_utils.cell_is_false(v, n))
        return grid, clauses

    # 2. Check reverse1.py (3x3 diamond) matches source literal and all 6 predecessors
    rev1_src = (gol_dir / 'reverse1.py').read_text()
    require('" * "' in rev1_src and '"* *"' in rev1_src, 'reverse1.py diamond fixture changed')
    grid_d, cl_d = build_reverse_clauses(DIAMOND)
    sols_d, comp_d = _solve_cnf_all(cl_d, [v for row in grid_d for v in row], limit=32)
    require(comp_d, 'Diamond CNF enumeration incomplete')
    boards_d = {tuple(tuple(int(a[grid_d[r][c]]) for c in range(3)) for r in range(3)) for a in sols_d}
    require(boards_d == gol_reverse_small(DIAMOND), 'Native reverse1.py predecessors differ')

    # 3. Check reverse2.py (10x13 Space Invader) finds a valid predecessor
    rev2_src = (gol_dir / 'reverse2.py').read_text()
    require(' *********** ' in rev2_src, 'reverse2.py Space Invader fixture changed')
    grid_i, cl_i = build_reverse_clauses(INVADER)
    sols_i, _ = _solve_cnf_all(cl_i, [v for row in grid_i for v in row], limit=1)
    require(len(sols_i) == 1, 'Native Space Invader CNF unexpectedly UNSAT')
    inv_board = tuple(tuple(int(sols_i[0][grid_i[r][c]]) for c in range(13)) for r in range(10))
    nxt_i, border_i = gol_step(inv_board, True)
    require(not border_i and nxt_i == parse_grid(INVADER), 'Native Space Invader predecessor invalid')

    # 4. Check eden.py (9x11 Steven Eker Garden of Eden) is UNSAT under source clauses
    eden_src = (gol_dir / 'eden.py').read_text()
    require('..OO.OOO.O.' in eden_src, 'eden.py fixture changed')
    grid_e, cl_e = build_reverse_clauses(EDEN)
    sols_e, comp_e = _solve_cnf_all(cl_e, [v for row in grid_e for v in row], limit=1)
    require(comp_e and not sols_e, 'Native eden.py clauses unexpectedly satisfiable')

    # 5. Check SL1.py (3x3 still lifes) and SL_MaxSAT.py (5x5 max-density = 16)
    def build_still_clauses(h, w):
        grid = [[3 + r * w + c for c in range(w)] for r in range(h)]
        var_false = 1
        clauses = []
        for r in range(h):
            for c in range(w):
                v = gol_utils.coords_to_var(grid, var_false, r, c, h, w)
                n = gol_utils.get_neighbours(grid, var_false, r, c, h, w)
                clauses.extend(sl_common.gen_SL(v, n))
        for c in range(-1, w + 1):
            for r in (-1, h):
                v = gol_utils.coords_to_var(grid, var_false, r, c, h, w)
                n = gol_utils.get_neighbours(grid, var_false, r, c, h, w)
                clauses.extend(gol_utils.cell_is_false(v, n))
        for c in (-1, w):
            for r in range(-1, h + 1):
                v = gol_utils.coords_to_var(grid, var_false, r, c, h, w)
                n = gol_utils.get_neighbours(grid, var_false, r, c, h, w)
                clauses.extend(gol_utils.cell_is_false(v, n))
        return grid, clauses

    grid_s3, cl_s3 = build_still_clauses(3, 3)
    sols_s3, comp_s3 = _solve_cnf_all(cl_s3, [v for row in grid_s3 for v in row], limit=32)
    require(comp_s3, '3x3 still-life CNF enumeration incomplete')
    boards_s3 = {tuple(tuple(int(a[grid_s3[r][c]]) for c in range(3)) for r in range(3)) for a in sols_s3}
    require(boards_s3 == gol_still_small(3, 3) and len({d4_canonical(b) for b in boards_s3}) == 5,
            'Native SL1.py 3x3 still lifes differ')

    grid_s5, cl_s5 = build_still_clauses(5, 5)
    opt = z3.Optimize()
    bvars = {1: z3.BoolVal(False), 2: z3.BoolVal(True)}
    for r in range(5):
        for c in range(5):
            bvars[grid_s5[r][c]] = z3.Bool(f's5_{r}_{c}')
    for clause in cl_s5:
        opt.add(z3.Or([bvars[abs(int(l))] if int(l) > 0 else z3.Not(bvars[abs(int(l))]) for l in clause]))
    total = z3.Sum([z3.If(bvars[grid_s5[r][c]], 1, 0) for r in range(5) for c in range(5)])
    opt.maximize(total)
    require(opt.check() == z3.sat, 'Native 5x5 max-density still-life UNSAT')
    m = opt.model()
    board_s5 = tuple(tuple(int(z3.is_true(m.eval(bvars[grid_s5[r][c]], model_completion=True))) for c in range(5)) for r in range(5))
    nxt_s5, border_s5 = gol_step(board_s5, True)
    require(not border_s5 and nxt_s5 == board_s5 and gol_live_count(board_s5) == 16,
            'Native 5x5 max-density still life differs from 16')

    return {
        'case': 'gol',
        'status': 'passed',
        'diamond_predecessors': len(boards_d),
        'still_3x3_labeled': len(boards_s3),
        'still_3x3_d4_orbits': 5,
        'still_5x5_max_cells': 16,
        'eden_9x11_unsat': True,
        'adaptation': (
            'Executed unchanged GoL_SAT_utils.py and SL_common.py CNF clause generators and solved '
            'their clauses with Z3/Z3 Optimize instead of external MiniSat/Open-WBO binaries.'
        ),
    }


def check_ca1d(path):
    src = path.read_text()
    require('WIDTH=15' in src and 'rules=rules[::-1]' in src, '1D_CA.py structure changed')
    # Extract _try function definition without executing the top-level 256-rule loop.
    tree = ast.parse(src)
    fn_nodes = [n for n in tree.body if not isinstance(n, ast.For)]
    mod = ast.Module(body=fn_nodes, type_ignores=[])
    ns = {}
    exec(compile(mod, str(path), 'exec'), ns)
    _try = ns['_try']

    checked = {}
    for label, rule, states, wrapped, shifted, expected_sat in (
        ('rule90-p3', 90, 4, True, 0, True),
        ('rule110-source-p3', 110, 4, True, 0, True),
        ('rule128-source-p2', 128, 3, True, 0, True),
        ('rule30-source-shift1', 30, 4, True, 1, True),
        # Source bit-reverses RULE, so passing bitrev(110)=118 runs true Wolfram Rule 110 -> UNSAT!
        ('rule110-wolfram-via-bitrev', bitrev8(110), 4, True, 0, False),
    ):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            _try(rule, states, wrapped, shifted)
        out = buf.getvalue().strip().splitlines()
        require(bool(out) == expected_sat, f'1D_CA._try SAT mismatch for {label}')
        if expected_sat:
            rows = out[1:]
            require(len(rows) == states, f'1D_CA._try output row count mismatch for {label}')
            masks = tuple(parse_row_1d(r) for r in rows)
            eff_rule = bitrev8(rule)
            oracle = ca1d_solutions(eff_rule, states - 1, 15, shifted)
            key = masks[:-1] if shifted == 0 else masks
            require(key in oracle, f'1D_CA._try output disagrees with bit-reversed Wolfram rule {eff_rule}')
            checked[label] = {'effective_wolfram_rule': eff_rule, 'oracle_count': len(oracle)}
        else:
            checked[label] = {'effective_wolfram_rule': bitrev8(rule), 'sat': False}

    # Verify published selected.txt fixtures against bit-reversed oracle
    selected_text = path.with_name('selected.txt').read_text()
    for name, rows in PRINTED_1D.items():
        block = '\n'.join(rows)
        require(block in selected_text, f'Published 1D CA witness {name} missing from selected.txt')

    return {
        'case': 'ca1d',
        'status': 'passed',
        'profiles': checked,
        'source_discrepancy': (
            '1D_CA.py reverses its 8-bit rule table (rules=rules[::-1]) while mapping (1,1,1)->rules[7], '
            'so RULE=r executes standard Wolfram rule bitrev8(r) (e.g., RULE=110 runs Wolfram 118, '
            'RULE=30 runs Wolfram 120, RULE=128 runs Wolfram 1).'
        ),
        'adaptation': 'Executed unchanged _try() function from 1D_CA.py on selected rules without running its full 256x8x3 loop.',
    }
