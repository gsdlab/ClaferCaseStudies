"""Check book instances with independent finite oracles and exact-real properties.

This is a correctness runner, not a benchmark. Native-source checks are optional
and explicit; normal checking requires only Python and the packaged Java CLI.
"""
import argparse
from fractions import Fraction
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from harness.common import STUDY_ROOT as ROOT, named, require
from harness.problems.coverage_data import COVERAGE_VARIANTS, coverage_candidates, coverage_clauses
from harness.problems.minesweeper_data import minesweeper_analysis, validate_mines, mine_witness, mine_layouts
from harness.problems.sorting_networks import project_sorting, sorting_expected, sorting_probes, integer_constant
from harness.problems.floor_ceiling import check_floor_case
from harness.problems.fixed_point import check_fixed_case
from harness.problems.xml_digits import check_xml_case
from harness.problems.xml_smt import check_smt_case
from harness.problems.de_bruijn import check_case as check_de_bruijn_case
from harness.problems.latin_squares import check_case as check_latin_case
from harness.problems.orthogonal_latin import check_case as check_mols_case
from harness.problems.knuth_mates import check_case as check_knuth_case
from harness.problems.transversal_mates import check_case as check_transversal_case
from harness.problems.latin_schedules import check_case as check_schedule_case
from harness.problems.html_color import check_case as check_color_case
from harness.problems.c_strcmp import check_case as check_strcmp_case
from harness.problems.base64_decoder import check_case as check_base64_case
from harness.problems.unix_time import check_case as check_time_case
from harness.problems.calculator import check_case as check_calculator_case
from harness.problems.lzss import check_case as check_lzss_case
from harness.problems.strtodx import check_case as check_strtodx_case
from harness.problems.cellular_automata import check_case as check_ca_case
from harness.problems.gray_code import check_case as check_gray_case
from harness.problems.synthesis import check_case as check_synthesis_case
from harness.problems.verification import check_case as check_verification_case
from harness.problems.crc import check_case as check_crc_case
from harness.problems.symbolic import check_case as check_symbolic_case
from harness.problems.toy_decompiler import check_case as check_toy_decompiler_case
from harness.problems.solvers import check_case as check_solvers_case
from harness.problems.proofs import check_case as check_proofs_case
from harness.problems.maxsat_extra import check_case as check_maxsat_extra_case
from harness.problems.equations_extra import check_case as check_equations_extra_case
from harness.problems.other_extra import check_case as check_other_extra_case
from harness.problems.puzzles_extra import check_case as check_puzzles_extra_case
from harness.problems.regex_extra import check_case as check_regex_extra_case
from harness.problems.wave5_extra import check_case as check_wave5_extra_case
from harness.problems.wave6_extra import check_case as check_wave6_extra_case
from harness.problems.golfer_table import check_case as check_golfer_table_case
from harness.problems.wave6c_extra import check_case as check_wave6c_extra_case
from harness.problems.wave7_extra import check_case as check_wave7_extra_case
from harness.problems.idiomatic_study import check_idiomatic_study_case
from concurrent.futures import ThreadPoolExecutor, as_completed

from harness.problems.reference_problems import (
    ASSIGNMENT_COSTS, COMMITTEES, MENU_PRICES, animal_weights, committee_schedules, menu_orders,
    nonattacking, queen_boards, workshop_plans, fred_verdicts, alphametic_solutions,
    assignment_solutions, assignment_cost, maximum_cliques, minimum_backup_selections,
    quantified_boolean, boolean_identity_values, winning_boolean_strategies, boolean_identity_counterexamples,
    POUR_CAPACITIES, POUR_START, POUR_GOAL, pour_successors, shortest_pour_paths,
    REGEX_PATTERNS, finite_regex_languages,
    fruit_assignments, nonogram_solutions, run_lengths,
    weighing_solutions, bachet_weight_sets, run_limited_words, recurrence_solutions, reversed_digit_numbers,
    feasible_vm_selections, pareto_vm_selections, vm_objectives, minimum_cover,
    NOTE_VALUES, REGISTER_NOTES, WALLET_NOTES, REGISTER_PENALTIES, polite_transactions, polite_penalty,
    dorm_score, optimal_dorm_partitions, vessel_dimensions, vessel_surface, multiple_choice_answers, keypad_rectangles,
    expression_counts, expression_solutions, expression_value, expression_leaves, expression_shapes, expression_shape, shape_leaves,
    JUMP_BODIES, JUMP_TARGETS, jump_layout, jump_solutions,
    validate_register_assignment, register_minimum,
    validate_balanced_groups,
    CIRCUIT_INPUTS, CIRCUIT_OUTPUTS, circuit_signals, circuit_coverage, minimum_circuit_suites,
    preference_ranks, validate_stable_matching, stable_matchings, topological_orders,
    validate_golf_schedule, small_golf_schedules,
    validate_menage_seating, menage_seatings,
    crossword_slots, validate_crossword,
    tomography_readings,
    COIN_VALUES, consecutive_sums, coin_sums,
    WORD_MODULUS, school_word_solutions, school_linear_solution,
    two_bit_additions,
)


ITEMS = dict(zip(
    ("negativeSeven", "negativeThree", "negativeTwo", "positiveFive", "positiveEight"),
    (-7, -3, -2, 5, 8)))


WORKLOAD_CHECKERS = {
    'floor-ceiling': check_floor_case,
    'fixed-point': check_fixed_case,
    'xml-c': check_xml_case,
    'xml-smt': check_smt_case,
    'de-bruijn': check_de_bruijn_case,
    'latin': check_latin_case,
    'mols': check_mols_case,
    'knuth-mates': check_knuth_case,
    'transversal-mates': check_transversal_case,
    'latin-schedules': check_schedule_case,
    'html-color': check_color_case,
    'c-strcmp': check_strcmp_case,
    'base64-decoder': check_base64_case,
    'unix-time': check_time_case,
    'calculator': check_calculator_case,
    'lzss': check_lzss_case,
    'strtodx': check_strtodx_case,
    'cellular-automata': check_ca_case,
    'gray-code': check_gray_case,
    'synthesis': check_synthesis_case,
    'verification': check_verification_case,
    'crc': check_crc_case,
    'symbolic': check_symbolic_case,
    'toy-decompiler': check_toy_decompiler_case,
    'solvers': check_solvers_case,
    'proofs': check_proofs_case,
    'maxsat_extra': check_maxsat_extra_case,
    'equations_extra': check_equations_extra_case,
    'other_extra': check_other_extra_case,
    'puzzles_extra': check_puzzles_extra_case,
    'regex_extra': check_regex_extra_case,
    'wave5_extra': check_wave5_extra_case,
    'wave6_extra': check_wave6_extra_case,
    'golfer_table': check_golfer_table_case,
    'wave6c_extra': check_wave6c_extra_case,
    'wave7_extra': check_wave7_extra_case,
    'idiomatic_study': check_idiomatic_study_case,
}


def subset_solutions():
    values = tuple(ITEMS.values())
    return {tuple(v for i, v in enumerate(values) if mask & (1 << i))
            for mask in range(1, 1 << len(values))
            if sum(v for i, v in enumerate(values) if mask & (1 << i)) == 0}


def purchases():
    # All nonnegative counts are covered: each box costs at least one dollar.
    return {(a, b, c) for a, b, c in itertools.product(range(9), repeat=3)
            if a + 2 * b + 3 * c == 8}


def sudoku_solutions(rows, limit=2):
    """Ordinary backtracking; no Clafer or SMT encoding is reused."""
    require(len(rows) == 9 and all(len(row) == 9 for row in rows), "Wrong grid size")
    board = [[0 if c == '.' else int(c) for c in row] for row in rows]
    require(all(0 <= n <= 9 for row in board for n in row), "Invalid clue")
    answers = []

    def choices(r, c):
        used = set(board[r]) | {board[i][c] for i in range(9)}
        used |= {board[i][j] for i in range(r // 3 * 3, r // 3 * 3 + 3)
                 for j in range(c // 3 * 3, c // 3 * 3 + 3)}
        return set(range(1, 10)) - used

    # Reject inconsistent givens before beginning the search.
    for r in range(9):
        for c in range(9):
            digit = board[r][c]
            if digit:
                board[r][c] = 0
                allowed = digit in choices(r, c)
                board[r][c] = digit
                if not allowed:
                    return []

    def search():
        if len(answers) >= limit:
            return
        empty = [(choices(r, c), r, c) for r in range(9) for c in range(9)
                 if board[r][c] == 0]
        if not empty:
            answers.append(tuple(n for row in board for n in row))
            return
        options, r, c = min(empty, key=lambda item: len(item[0]))
        for digit in sorted(options):
            board[r][c] = digit
            search()
            board[r][c] = 0
            if len(answers) >= limit:
                break

    search()
    return answers


def validate_sudoku(board, givens):
    require(len(board) == 81 and all(type(n) is int for n in board), "Invalid board")
    rows = [board[i:i + 9] for i in range(0, 81, 9)]
    digits = set(range(1, 10))
    require(all(set(row) == digits for row in rows), "Invalid Sudoku row")
    require(all({rows[r][c] for r in range(9)} == digits for c in range(9)),
            "Invalid Sudoku column")
    require(all({rows[r][c] for r in range(br, br + 3) for c in range(bc, bc + 3)}
                == digits for br in (0, 3, 6) for bc in (0, 3, 6)), "Invalid Sudoku box")
    require(all(g == '.' or board[r * 9 + c] == int(g)
                for r, row in enumerate(givens) for c, g in enumerate(row)),
            "A Sudoku given changed")


def project_school(kind, elements):
    values = named(elements)

    def integer(element):
        require(type(element.get('value')) is int and not element.get('elements'),
                'School equation field must be a single integer')
        return element['value']

    def plain(element):
        require('value' not in element and not element.get('elements'), 'Expected a plain optional bit')

    def word(element):
        require('value' not in element, 'Word must contain optional bits')
        bits = named(element.get('elements', []))
        require(set(bits) <= {f'b{k}' for k in range(32)}, 'Unknown word bit')
        for bit in bits.values():
            plain(bit)
        return sum(1 << k for k in range(32) if f'b{k}' in bits)

    def multiply(name, left, right):
        require('value' not in values[name], 'Product must contain columns and carries')
        attrs = named(values[name]['elements'])
        required = {'bits'} | {f'carry{k}' for k in range(33)}
        parts = {f'p{i}_{k-i}' for k in range(32) for i in range(k+1)}
        if kind.endswith('-columns'):
            require(set(attrs) == required | {f'column{k}' for k in range(32)}, 'Product columns changed')
        else:
            require(required <= set(attrs) <= required | parts, 'Product structure changed')
        output = word(attrs['bits'])
        carry = 0
        for k in range(33):
            require(integer(attrs[f'carry{k}']) == carry, 'Product carry is incorrect')
            if k == 32:
                break
            terms = named(attrs[f'column{k}'].get('elements', [])) if kind.endswith('-columns') else attrs
            if kind.endswith('-columns'):
                require('value' not in attrs[f'column{k}'], 'Partial-product column is not a reference')
                require(set(terms) <= {f'p{i}' for i in range(k+1)}, 'Partial-product column changed')
            total = carry
            for i in range(k+1):
                present = bool((left >> i) & (right >> (k-i)) & 1)
                part = f'p{i}' if kind.endswith('-columns') else f'p{i}_{k-i}'
                require((part in terms) == present, 'Partial product is incorrect')
                if part in terms:
                    plain(terms[part])
                total += present
            require(((output >> k) & 1) == total % 2, 'Product output bit is incorrect')
            carry = total // 2
        require(output == (left*right) % WORD_MODULUS, 'Product word is incorrect')
        return output

    def add(name, left, right, output):
        require('value' not in values[name], 'Adder must contain carries')
        attrs = named(values[name].get('elements', []))
        require(set(attrs) <= {f'carry{k}' for k in range(33)}, 'Adder structure changed')
        for bit in attrs.values():
            plain(bit)
        carry = 0
        for k in range(33):
            require((f'carry{k}' in attrs) == bool(carry), 'Adder carry is incorrect')
            if k == 32:
                break
            total = ((left >> k) & 1) + ((right >> k) & 1) + carry
            require(((output >> k) & 1) == total % 2, 'Adder output bit is incorrect')
            carry = total // 2
        require(output == (left+right) % WORD_MODULUS, 'Adder word is incorrect')

    if kind.startswith('school-linear-'):
        require(set(values) == set('xyz'), 'Linear equation fields changed')
        if kind.endswith('-real'):
            require(all(isinstance(v.get('value'), dict) and isinstance(v['value'].get('exact'), str)
                        and not v.get('elements') for v in values.values()), 'Expected exact real values')
            x, y, z = (Fraction(values[n]['value']['exact']) for n in 'xyz')
        else:
            x, y, z = (Fraction(integer(values[n])) for n in 'xyz')
            require(all(-4 <= n <= 4 for n in (x, y, z)), 'Scaled integer bounds changed')
        require(3*x+2*y-z == 1 and 2*x-2*y+4*z == -2 and -x+y/2-z == 0,
                'Linear equations do not hold exactly')
        return x, y, z

    query = int(kind.split('-')[2][1:]) if kind.startswith('school-klee-') else None
    if kind.endswith(('-bits', '-columns')):
        names = {'circle'}
        if query != 0:
            names |= {'square', 'cs', 'doubleCircle', 'addSquare'}
        if query not in (0, 1):
            names |= {'triangle', 'ct', 'addCircle'}
        require(set(values) == names, 'Word equation fields changed')
        c = word(values['circle'])
        if query != 0:
            s = word(values['square'])
            cs = multiply('cs', c, s)
            add('doubleCircle', c, c, 10)
            add('addSquare', cs, s, 12)
        if query not in (0, 1):
            t = word(values['triangle'])
            ct = multiply('ct', c, t)
            add('addCircle', ct, c, cs)
        if '-signed-' in kind:
            c, s, t = (n if n < WORD_MODULUS//2 else n-WORD_MODULUS for n in (c, s, t))
    else:
        names = {'circle'} if query == 0 else {'square'} if query == 1 else {'circle', 'square', 'triangle'}
        require(set(values) == names, 'Integer equation fields changed')
        numbers = {name: integer(value) for name, value in values.items()}
        c, s, t = (numbers.get(name) for name in ('circle', 'square', 'triangle'))
        if query == 1:
            c = 5
        if '-ordinary-' not in kind:
            lo, hi = ((-WORD_MODULUS//2, WORD_MODULUS//2-1) if '-signed-' in kind or '-nonnegative-' in kind
                      else (0, WORD_MODULUS-1))
            require(all(lo <= n <= hi for n in numbers.values()), 'Word integer is outside its domain')
    if query is not None:
        require(c == 5, 'KLEE export fixes circle to five')
        if query == 0:
            return (c,)
        if query == 1:
            require((6*s-12) % WORD_MODULUS == 0, 'KLEE square equation fails')
            return (s,)
    if '-ordinary-' in kind:
        require(2*c == 10 and c*s+s == 12 and c*s-t*c == c, 'Ordinary integer equations fail')
        if kind.endswith('-bounded'):
            require(all(-5 <= n <= 5 for n in (c, s, t)), 'Ordinary integer bounds changed')
    else:
        require((2*c-10) % WORD_MODULUS == (c*s+s-12) % WORD_MODULUS
                == (c*s-t*c-c) % WORD_MODULUS == 0, 'Wrapping word equations fail')
        if '-nonnegative-' in kind:
            require(all(0 <= n < WORD_MODULUS//2 for n in (c, s, t)), 'Signed nonnegative word has its high bit set')
    return (s, t) if query == 2 else (c, s, t)


def school_expected(kind):
    if kind.startswith('school-linear-'):
        return {school_linear_solution()}
    if kind.startswith('school-ordinary-'):
        # 2c=10 fixes c=5, then 6s=12 fixes s=2 and 5(2-t)=5 fixes t=1.
        return {(5, 2, 1)}
    answers = school_word_solutions()
    if '-signed-' in kind:
        return {tuple(n if n < WORD_MODULUS//2 else n-WORD_MODULUS for n in row) for row in answers}
    if '-nonnegative-' in kind:
        return {row for row in answers if all(n < WORD_MODULUS//2 for n in row)}
    if kind.startswith('school-klee-'):
        query = int(kind.split('-')[2][1:])
        return ({(5,)} if query == 0 else {(s,) for c, s, t in answers if c == 5} if query == 1
                else {(s, t) for c, s, t in answers if c == 5})
    return answers


def project_expression(instance, shape, target):
    values = named(instance['elements'])
    leaves = shape_leaves(shape)
    require(set(values) == {f'gap{i}' for i in range(1, len(leaves))}, 'Expression operator declarations changed')
    operators = {}
    for i in range(1, len(leaves)):
        choices = named(values[f'gap{i}']['elements'])
        require(len(choices) == 1 and set(choices) <= {'plus', 'minus', 'times'}
                and not next(iter(choices.values())).get('elements'), 'Invalid operator choice')
        operators[i] = {'plus': '+', 'minus': '-', 'times': '*'}[next(iter(choices))]

    def tree(node):
        if type(node) is int:
            return node
        return (operators[max(shape_leaves(node[0]))], tree(node[0]), tree(node[1]))

    result = tree(shape)
    require(expression_value(result) == target, 'Expression misses its target')
    return result



def project(kind, instance, givens):
    if kind.startswith('sorting-'):
        return project_sorting(kind, instance)
    if kind == 'pour-temporal':
        require(set(instance) == {'states', 'loop'}, 'Invalid trace representation')
        states = instance['states']
        require(states and type(instance['loop']) is int and 0 <= instance['loop'] < len(states),
                'Invalid trace loop')
        path = []
        identities = None
        for state in states:
            elements = named(state['elements'])
            require(set(elements) == {'problem'}, 'Pouring problem changed')
            problem = elements['problem']
            values = named(problem['elements'])
            require(set(values) == set('abc'), 'Jug state changed')
            current_ids = (problem['uid'], *(values[name]['uid'] for name in 'abc'))
            if identities is None:
                identities = current_ids
            require(current_ids == identities, 'Temporal object identities changed')
            path.append(tuple(values[name]['value'] for name in 'abc'))
        validate_pour_path(path)
        require(path[-1] == path[instance['loop']] == POUR_GOAL, 'Goal does not form the terminal loop')
        return tuple(path)
    elements = instance['elements']
    if kind.startswith('popcount-'):
        values = named(elements)
        require(set(values) <= {f'b{i}' for i in range(1,9)} and len(values) == 2
                and all('value' not in bit and not bit.get('elements') for bit in values.values()),
                'Population-count input must have exactly two plain bits')
        selected = tuple(sorted(int(name[1:]) for name in values))
        require(not kind.endswith('-blocked') or selected != (1,8), 'Blocked input reappeared')
        return selected
    if kind.startswith('mines-'):
        _, encoding, key = kind.split('-', 2)
        rows = json.loads((ROOT/'minesweeper/instances.json').read_text())['cases'][key]['rows']
        height, width = len(rows), len(rows[0])
        values = named(elements)
        roots = {f'r{r}' for r in range(height)}
        if encoding == 'network':
            roots |= {f'n{r}_{c}' for r, row in enumerate(rows) for c, mark in enumerate(row) if mark != '?'}
        require(set(values) == roots, 'Minesweeper root declarations changed')
        mask = 0
        for r in range(height):
            obj = values[f'r{r}']
            require('value' not in obj, 'Minesweeper row cannot be a reference')
            cells = named(obj.get('elements', []))
            names = {f'c{c}' for c in range(width)}
            require(set(cells) == names if encoding == 'integers' else set(cells) <= names,
                    'Minesweeper columns changed')
            for name, cell in cells.items():
                require(not cell.get('elements'), 'Unexpected Minesweeper cell contents')
                if encoding == 'integers':
                    require(type(cell.get('value')) is int and cell['value'] in (0, 1), 'Mine indicator is not Boolean')
                    present = cell['value']
                else:
                    require('value' not in cell, 'Mine presence must be a plain feature')
                    present = 1
                mask |= present << (r*width+int(name[1:]))
        validate_mines(rows, mask)
        if encoding == 'network':
            for r, row in enumerate(rows):
                for c, mark in enumerate(row):
                    if mark == '?':
                        continue
                    obj = values[f'n{r}_{c}']
                    require('value' not in obj, 'Comparator network cannot be a reference')
                    comparators = named(obj.get('elements', []))
                    require(set(comparators) == {f'q{i}' for i in range(28)}, 'Comparator network changed')
                    wires = [bool(mask & (1 << (a*width+b))) if 0 <= a < height and 0 <= b < width else False
                             for a, b in ((r-1,c-1),(r-1,c),(r-1,c+1),(r,c-1),(r,c+1),(r+1,c-1),(r+1,c),(r+1,c+1))]
                    original = list(wires)
                    number = 0
                    for length in range(7, 0, -1):
                        for j in range(length):
                            comparator = comparators[f'q{number}']
                            attrs = named(comparator.get('elements', []))
                            require('value' not in comparator and set(attrs) <= {'high', 'low'}
                                    and all('value' not in bit and not bit.get('elements') for bit in attrs.values()),
                                    'Comparator output must be a plain optional feature')
                            high, low = max(wires[j:j+2]), min(wires[j:j+2])
                            require(('high' in attrs, 'low' in attrs) == (high, low), 'Comparator output is incorrect')
                            wires[j:j+2] = [high, low]
                            number += 1
                    require(wires == sorted(original, reverse=True) and sum(wires) == int(mark),
                            'Thermometer count is incorrect')
        return (mask,)
    if kind.startswith('adder-'):
        values = named(elements)
        if '-gates' in kind:
            require({'left', 'right', 'result'} <= set(values) <= {'left', 'right', 'result', 'carry', 'highXor'},
                    'Adder gate structure changed')
            words = []
            for name in ('left', 'right', 'result'):
                bits = named(values[name].get('elements', []))
                require('value' not in values[name] and set(bits) <= {'low', 'high'}
                        and all('value' not in bit and not bit.get('elements') for bit in bits.values()),
                        'Adder word must contain optional bits')
                words.append(int('low' in bits) + 2*int('high' in bits))
            a, b, result = words
            require(('carry' in values) == bool(a & b & 1), 'Low-bit carry is incorrect')
            require(('highXor' in values) == bool((a ^ b) & 2), 'High-bit XOR is incorrect')
            require(all('value' not in values[n] and not values[n].get('elements')
                        for n in ('carry', 'highXor') if n in values), 'Adder gate is not a plain optional feature')
        else:
            require(set(values) == {'left', 'right', 'result'}, 'Adder integer structure changed')
            a, b, result = (values[name]['value'] for name in ('left', 'right', 'result'))
            require(all(type(n) is int and 0 <= n <= 3 for n in (a, b, result)), 'Invalid two-bit integer')
        require(result == (a+b) % 4, 'Two-bit addition is incorrect')
        if kind.endswith('-three'):
            require(result == 3, 'Both output bits must be true')
        return a, b, result
    if kind.startswith('school-'):
        return project_school(kind, elements)
    if kind.startswith('consecutive-'):
        _, encoding, target_text = kind.split('-')
        target = int(target_text)
        if encoding == 'set':
            require(elements and all(e['ident'] == 'terms' and not e.get('elements') for e in elements),
                    'Unexpected consecutive-sum terms')
            terms = [e['value'] for e in elements]
            require(all(type(n) is int for n in terms) and len(set(terms)) == len(terms),
                    'Consecutive terms must be distinct integers')
            first, length = min(terms), len(terms)
            require(set(terms) == set(range(first, first+length)), 'Consecutive sequence has gaps')
        else:
            values = named(elements)
            require(set(values) == {'first', 'terms'}, 'Consecutive-sum fields changed')
            first, length = (values[name]['value'] for name in ('first', 'terms'))
            require(type(first) is int and type(length) is int, 'Noninteger consecutive parameters')
        require(first >= 1 and length >= 1 and sum(range(first, first+length)) == target,
                'Consecutive sequence has the wrong sum or nonpositive terms')
        if encoding == 'source':
            require(length >= 2, 'Source driver excludes one-term sums')
        return first, length
    if kind.startswith('coin-sums-'):
        names = {f'p{n}' for n in COIN_VALUES}
        require(all(e['ident'] in names and not e.get('elements') for e in elements),
                'Coin declaration or contents changed')
        if kind.endswith('-counts'):
            values = named(elements)
            require(set(values) == names, 'Coin count fields changed')
            counts = tuple(values[f'p{value}']['value'] for value in COIN_VALUES)
        else:
            require(all('value' not in e for e in elements), 'Coins should be plain instances')
            counts = tuple(sum(e['ident'] == f'p{value}' for e in elements) for value in COIN_VALUES)
        require(all(type(n) is int and n >= 0 for n in counts)
                and sum(n*v for n, v in zip(counts, COIN_VALUES)) == 200, 'Coin counts do not total 200 pence')
        return counts
    if kind.startswith('tomography-'):
        data = json.loads((ROOT/'tomography/instance.json').read_text())
        angles = int(kind.split('-')[1])
        values = named(elements)
        require(set(values) == {f'r{r}' for r in range(11)}, 'Tomography rows changed')
        rows = []
        for r in range(11):
            pixels = named(values[f'r{r}'].get('elements', []))
            require(set(pixels) <= {f'c{c}' for c in range(11)}, 'Unknown tomography pixel')
            require(all(not cell.get('elements') and 'value' not in cell for cell in pixels.values()),
                    'Unexpected tomography pixel contents')
            rows.append(''.join('*' if f'c{c}' in pixels else ' ' for c in range(11)))
        require(tomography_readings(rows, angles) == data['cases'][str(angles)]['vectors'],
                'Tomography detector readings differ')
        if kind.endswith('-witness'):
            require(rows == data['witness'], 'Supplied tomography image changed')
        if kind.endswith('-alternative'):
            require(any(rows[r][:10] != data['witness'][r][:10] for r in range(10)),
                    'Tomography alternative changes only ignored pixels')
        if kind.endswith('-border'):
            expected_rows = list(data['witness'])
            expected_rows[-1] = expected_rows[-1][:-1]+'*'
            require(rows == expected_rows, 'Tomography ignored-border probe changed')
        return ()
    if kind.startswith('crossword-'):
        key = kind.removeprefix('crossword-')
        fixed = key.endswith('-witness')
        if fixed:
            key = key.removesuffix('-witness')
        ascii_codes = key.endswith('-ascii')
        if ascii_codes:
            key = key.removesuffix('-ascii')
        data = json.loads((ROOT/'crossword/instance.json').read_text())
        case = data['cases'][key]
        pattern, values = case['pattern'], named(elements)
        cells = {(r, c) for r, row in enumerate(pattern) for c, mark in enumerate(row) if mark == '*'}
        slots = crossword_slots(pattern)
        require(set(values) == {f'c{r}_{c}' for r, c in cells} | {name for name, _ in slots},
                'Crossword cells or entries changed')
        rows = [list(' '*len(row)) for row in pattern]
        for r, c in cells:
            letter = values[f'c{r}_{c}']['value']
            if ascii_codes:
                require(type(letter) is int and 0 <= letter <= 127, 'Crossword cell is not an ASCII code')
                letter = chr(letter)
            require(isinstance(letter, str) and len(letter) == 1, 'Crossword cell is not one character')
            require(not values[f'c{r}_{c}'].get('elements'), 'Unexpected crossword cell contents')
            rows[r][c] = letter
        rows = tuple(''.join(row) for row in rows)
        texts = validate_crossword(rows, pattern, set(data['words']))
        for (name, positions), word in zip(slots, texts):
            attrs = named(values[name]['elements'])
            if ascii_codes:
                require(set(attrs) == {'index'} | {f'l{i}' for i in range(len(positions))},
                        'Crossword integer entry fields changed')
                choices = [text for text in data['words'] if len(text) == len(positions)]
                index = attrs['index']['value']
                require(type(index) is int and 0 <= index < len(choices) and choices[index] == word,
                        'Crossword dictionary index differs from the shared cells')
                require(all(attrs[f'l{i}']['value'] == ord(letter) for i, letter in enumerate(word)),
                        'Crossword character field differs from the shared cell')
            else:
                require(set(attrs) == {'text'} and attrs['text']['value'] == word,
                        'Crossword entry does not match its shared cells')
        if fixed:
            require(rows == tuple(case['witness']), 'Published crossword fill changed')
        return ()
    if kind.startswith('menage-'):
        couples = int(kind.split('-')[1])
        both = kind.endswith('-both')
        values = named(elements)
        swap = 'womanFirst' in values
        require(not swap or both, 'Unexpected ménage sex swap')
        require(set(values) == {f'c{i}' for i in range(couples)} | {f'p{i}' for i in range(couples)}
                | ({'womanFirst'} if swap else set()), 'Ménage declarations changed')
        if swap:
            require(not values['womanFirst'].get('elements'), 'Unexpected swap feature contents')
        pairs = {values[f'c{i}']['uid']: i for i in range(couples)}
        require(len(pairs) == couples and all(not values[f'c{i}'].get('elements') for i in range(couples)),
                'Ménage couples changed')
        require(len({values[f'p{i}']['uid'] for i in range(couples)}) == couples, 'Ménage place identities repeat')
        seating = []
        for i in range(couples):
            attrs = named(values[f'p{i}']['elements'])
            require(set(attrs) == {'man', 'woman', 'following'}
                    and attrs['following']['value'] == values[f'p{(i+1) % couples}']['uid'], 'Ménage ring changed')
            seating.extend((sex ^ int(swap), pairs[attrs[name]['value']])
                           for sex, name in enumerate(('man', 'woman')))
        seating = tuple(seating)
        validate_menage_seating(seating, couples, both)
        return seating
    if kind.startswith('golf-'):
        key = kind.removeprefix('golf-')
        fixed = key.endswith('-witness')
        if fixed:
            key = key.removesuffix('-witness')
        case = json.loads((ROOT/'social-golfer/instances.json').read_text())['cases'][key]
        groups, players, weeks = (case[k] for k in ('groups', 'players_per_group', 'weeks'))
        size, values = groups*players, named(elements)
        require(set(values) == {f'p_{i}' for i in range(size)} | {f'w_{i}' for i in range(weeks)},
                'Golf population or week declarations changed')
        golfers = {}
        for i in range(size):
            golfer = values[f'p_{i}']
            attrs = named(golfer['elements'])
            require(set(attrs) == {'rank'} and attrs['rank']['value'] == i + 1, 'Golfer rank changed')
            golfers[golfer['uid']] = i + 1
        require(len(golfers) == size, 'Golfer identities repeated')
        require(len({values[f'w_{i}']['uid'] for i in range(weeks)}) == weeks, 'Week identities repeated')
        schedule, group_ids = [], set()
        for week in range(weeks):
            attrs = named(values[f'w_{week}']['elements'])
            require(set(attrs) == {'index'} | {f'g_{i}' for i in range(groups)}
                    and attrs['index']['value'] == week, 'Week structure or index changed')
            row = []
            for group in range(groups):
                node = attrs[f'g_{group}']
                require(node['uid'] not in group_ids, 'Golf group identity is reused')
                group_ids.add(node['uid'])
                seats = named([e for e in node['elements'] if e['ident'] != 'members'])
                members = [golfers[e['value']] for e in node['elements'] if e['ident'] == 'members']
                require(set(seats) == {f's_{i}' for i in range(players)}, 'Golf seat declarations changed')
                occupants = tuple(golfers[seats[f's_{i}']['value']] for i in range(players))
                require(len(members) == len(set(members)) == players and sorted(members) == sorted(occupants),
                        'Golf membership does not match the seats')
                row.append(occupants)
            schedule.append(tuple(row))
        schedule = tuple(schedule)
        canonical = validate_golf_schedule(schedule, groups, players, weeks, case['symmetry'])
        if fixed:
            require(schedule == tuple(tuple(tuple(g) for g in week) for week in case['witness']),
                    'Supplied golf schedule changed')
        return canonical if size <= 8 else ()
    if kind == 'dependency-order':
        data = json.loads((ROOT / 'dependency-order/instance.json').read_text())
        values = named(elements)
        size = data['vertices']
        require(set(values) == {f't{i}' for i in range(size)}, 'Dependency graph vertices changed')
        by_id = {values[f't{i}']['uid']: i for i in range(size)}
        require(len(by_id) == size, 'Task identities repeated')
        positions = []
        for i in range(size):
            attrs = values[f't{i}']['elements']
            ranks = [e['value'] for e in attrs if e['ident'] == 'position']
            refs = [e for e in attrs if e['ident'] != 'position']
            require(len(ranks) == 1 and type(ranks[0]) is int and 0 <= ranks[0] < size,
                    'Invalid task position')
            require(all(e['ident'] in ('needs', f't{i}__needs') for e in refs), 'Task prerequisite fields changed')
            actual = [by_id[e['value']] for e in refs]
            require(sorted(actual) == sorted(a for a, b in data['before'] if b == i), 'Task prerequisites changed')
            positions.append(ranks[0])
        require(len(set(positions)) == size, 'Tasks share a position')
        require(all(positions[a] < positions[b] for a, b in data['before']), 'A prerequisite follows its dependent')
        return tuple(sorted(range(size), key=positions.__getitem__))
    if kind.startswith('marriage-'):
        data = json.loads((ROOT / 'stable-marriage/instance.json').read_text())
        men, women = data['men'], data['women']
        mp, wp = data['men_preferences'], data['women_preferences']
        values = named(elements)
        matching = []
        if kind == 'marriage-presence':
            require(set(values) == set(men), 'Matching choice owners changed')
            for man in men:
                choices = values[man]['elements']
                require(len(choices) == 1 and not choices[0].get('elements'), 'Man must choose exactly one pair feature')
                ident = choices[0]['ident']
                woman = ident.removeprefix(man+'__')
                require(woman in women, 'Unknown matching pair feature')
                matching.append(women.index(woman))
        else:
            require(set(values) == set(men+women), 'Matching population changed')
            men_by_id = {values[name]['uid']: i for i, name in enumerate(men)}
            women_by_id = {values[name]['uid']: i for i, name in enumerate(women)}
            require(len(men_by_id) == len(men) and len(women_by_id) == len(women)
                    and not men_by_id.keys() & women_by_id.keys(), 'Participant identities repeated')
            for i, man in enumerate(men):
                attrs = named(values[man]['elements'])
                require(set(attrs) == {'wife', 'rank'} and attrs['wife']['value'] in women_by_id,
                        'Invalid wife reference')
                wife = women_by_id[attrs['wife']['value']]
                require(attrs['rank']['value'] == mp[i].index(wife), 'Man partner rank changed')
                matching.append(wife)
            for i, woman in enumerate(women):
                attrs = named(values[woman]['elements'])
                require(set(attrs) == {'husband', 'rank'} and attrs['husband']['value'] in men_by_id,
                        'Invalid husband reference')
                husband = men_by_id[attrs['husband']['value']]
                require(matching[husband] == i, 'Spouse references are not reciprocal')
                require(attrs['rank']['value'] == wp[i].index(husband), 'Woman partner rank changed')
        result = tuple(matching)
        validate_stable_matching(result, mp, wp)
        return result
    if kind.startswith('circuit-'):
        observable = kind == 'circuit-observable'
        if kind == 'circuit-symbolic':
            require(all(e['ident'] == 'trials' for e in elements), 'Symbolic trial declarations changed')
            require(len({e['uid'] for e in elements}) == len(elements), 'Trial identities repeated')
            trials = [(sum(1 << bit for bit, name in enumerate(CIRCUIT_INPUTS)
                           if name in named(e['elements'])), e) for e in elements]
        else:
            values = named(elements)
            require(all(re.fullmatch(r't(?:[0-9]|[12][0-9]|3[01])', name) for name in values),
                    'Circuit candidate names changed')
            trials = [(int(name[1:]), e) for name, e in values.items()]
        chosen = tuple(sorted(i for i, _ in trials))
        require(len(chosen) == len(set(chosen)), 'Circuit suite repeats an input')
        masks, covered = circuit_coverage(observable), 0
        for i, trial in trials:
            signals = named(trial['elements'])
            require(set(signals) <= set(CIRCUIT_INPUTS + CIRCUIT_OUTPUTS), 'Circuit signals changed')
            require(set(signals) == {name for name, value in circuit_signals(i).items() if value},
                    'Circuit input or gate value is wrong')
            require(all(not s.get('elements') for s in signals.values()), 'Unexpected signal children')
            covered |= masks[i]
        require(covered == (1 << (2*len(CIRCUIT_OUTPUTS))) - 1, 'Circuit suite misses a coverage obligation')
        return chosen
    if kind == 'balanced-groups':
        data = json.loads((ROOT / 'balanced-groups/instance.json').read_text())
        groups = [e for e in elements if e['ident'] == 'groups']
        people = named([e for e in elements if e['ident'] != 'groups'])
        require(set(people) == {f'p{i}' for i in range(16)}, 'Grouping population changed')
        by_id = {people[f'p{i}']['uid']: i for i in range(16)}
        require(len(by_id) == 16 and len(groups) == 4 and len({g['uid'] for g in groups}) == 4,
                'Grouping identities changed')
        for i in range(16):
            refs = people[f'p{i}'].get('elements', [])
            require(all(e['ident'] in ('avoids', f'p{i}__avoids') for e in refs), 'Person fields changed')
            targets = [by_id[e['value']] for e in refs]
            require(sorted(targets) == sorted(b for a, b in data['conflicts'] if a == i),
                    'Incompatible-person references changed')
        partitions = []
        for group in groups:
            require(all(e['ident'] == 'members' for e in group['elements']), 'Group fields changed')
            partitions.append([by_id[e['value']] for e in group['elements']])
        validate_balanced_groups(partitions, data['conflicts'])
        return ()
    if kind == 'registers':
        data = json.loads((ROOT / 'register-allocation/instance.json').read_text())
        values = named(elements)
        names, live_sets = data['registers'], data['live_sets']
        available = [name for name in names if name in values]
        require(4 <= len(available) <= 12 and available == names[:len(available)],
                'Register palette is not the native prefix')
        require(set(values) == set(available) | {f'v{i}' for i in range(1, 17)}
                | {f'p{i}' for i in range(len(live_sets))} | {'registerCount'}, 'Allocation objects changed')
        registers = {values[name]['uid']: i for i, name in enumerate(available)}
        variables = {values[f'v{i}']['uid']: i for i in range(1, 17)}
        require(len(registers) == len(available) and len(variables) == 16, 'Allocation identities repeated')
        assignment = []
        for i in range(1, 17):
            attrs = named(values[f'v{i}']['elements'])
            require(set(attrs) == {'reg'}, 'Variable fields changed')
            require(attrs['reg']['value'] in registers, 'Variable references an unavailable register')
            assignment.append(registers[attrs['reg']['value']])
        for i, live in enumerate(live_sets):
            refs = values[f'p{i}']['elements']
            require(all(e['ident'] in ('vars', f'p{i}__vars') for e in refs), 'Live-set fields changed')
            actual = [variables[e['value']] for e in refs]
            require(len(actual) == len(set(actual)) and set(actual) == set(live), 'Live set changed')
        validate_register_assignment(assignment, len(available), live_sets)
        require(values['registerCount']['value'] == len(available), 'Register count changed')
        return len(available)
    if kind.startswith('jumps-'):
        values = named(elements)

        def relative_jump(node):
            attrs = named(node['elements'])
            require(set(attrs) == {'size', 'start', 'destination', 'offset'} | ({'short'} if 'short' in attrs else set()),
                    'Jump fields changed')
            size, start, destination, offset = (attrs[k]['value'] for k in ('size', 'start', 'destination', 'offset'))
            require(all(type(v) is int for v in (size, start, destination, offset))
                    and size == (2 if 'short' in attrs else 5), 'Invalid jump form or size')
            require(offset == destination-start-size, 'Displacement is not relative to the next instruction')
            require(size == 5 or -128 <= offset <= 127, 'Short jump is out of range')
            return size, start, destination, offset

        if kind == 'jumps-boundary':
            require(set(values) == {'probe'}, 'Jump boundary probe changed')
            size, start, destination, offset = relative_jump(values['probe'])
            require(size == 2 and start == 200 and offset in (-129, -128, 127, 128), 'Jump boundary scenario changed')
            return offset
        if kind == 'jumps-source':
            require(set(values) == {f'j{i}' for i in range(1, 6)} | {'totalSize'}, 'Source jumps changed')
            attributes = [named(values[f'j{i}']['elements']) for i in range(1, 6)]
            sizes = tuple(a['size']['value'] for a in attributes)
            for attrs, size in zip(attributes, sizes):
                require(set(attrs) == {'size', 'distance'} | ({'short'} if 'short' in attrs else set())
                        and size == (2 if 'short' in attrs else 5), 'Source jump form changed')
            starts, offsets = jump_layout(sizes)
            distances = [o if JUMP_TARGETS[i] > i else -o-sizes[i] for i, o in enumerate(offsets)]
            require(all(a['distance']['value'] == d and (s == 2) == (d <= 128)
                        for a, d, s in zip(attributes, distances, sizes)), 'Source distance or threshold changed')
        else:
            require(set(values) == {f'b{i}' for i in range(1, 6)} | {'totalSize'}, 'Code blocks changed')
            blocks = [values[f'b{i}'] for i in range(1, 6)]
            attrs = [named(b['elements']) for b in blocks]
            require(all(set(a) == {'body', 'start', 'target', 'jump'} for a in attrs), 'Block fields changed')
            jumps = [relative_jump(a['jump']) for a in attrs]
            sizes = tuple(j[0] for j in jumps)
            starts, offsets = jump_layout(sizes)
            require(len({b['uid'] for b in blocks}) == 5, 'Block identities repeated')
            for i, (a, jump) in enumerate(zip(attrs, jumps)):
                require(a['body']['value'] == JUMP_BODIES[i] and a['start']['value'] == starts[i]
                        and a['target']['value'] == blocks[JUMP_TARGETS[i]]['uid'], 'Block layout or destination changed')
                require(jump[1:] == (starts[i]+JUMP_BODIES[i], starts[JUMP_TARGETS[i]], offsets[i]), 'Relative jump addresses changed')
        require(values['totalSize']['value'] == sum(sizes), 'Total jump size changed')
        return sizes
    if kind.startswith('missing-fixed-'):
        target = int(kind.rsplit('-', 1)[1])
        representatives = json.loads((ROOT / 'missing-operators/representatives.json').read_text())
        shape = expression_shapes()[representatives[str(target)]]
        return project_expression(instance, shape, target)
    if kind.startswith('missing-operators-'):
        target = int(kind.rsplit('-', 1)[1])
        nodes = named(elements)
        expected = {f'l{i}' for i in range(1, 10)} | {f'b{i}' for i in range(1, 9)} | {'expression'}
        require(set(nodes) == expected, 'Expression nodes changed')
        root = nodes.pop('expression')['value']
        by_id = {node['uid']: (name, named(node['elements'])) for name, node in nodes.items()}
        require(len(by_id) == 17 and root in by_id, 'Expression identities changed')
        seen = set()

        def visit(ident):
            require(ident not in seen, 'Expression is cyclic or shares a subtree')
            seen.add(ident)
            name, attrs = by_id[ident]
            expected_attrs = {'first', 'last', 'value'}
            if name.startswith('b'):
                expected_attrs |= {'split', 'left', 'right', 'operation'}
            require(set(attrs) == expected_attrs, 'Expression node attributes changed')
            first, last, value = (attrs[k]['value'] for k in ('first', 'last', 'value'))
            require(all(type(v) is int for v in (first, last, value)) and 1 <= first <= last <= 9,
                    'Invalid expression interval or value')
            if name.startswith('l'):
                require(first == last == value == int(name[1:]), 'Expression leaf changed')
                return value
            split = attrs['split']['value']
            require(split == int(name[1:]) and first <= split < last, 'Invalid branch split')
            operation = named(attrs['operation']['elements'])
            require(len(operation) == 1 and set(operation) <= {'plus', 'minus', 'times'}
                    and not next(iter(operation.values())).get('elements'), 'Invalid expression operation')
            left, right = (visit(attrs[side]['value']) for side in ('left', 'right'))
            require(expression_leaves(left) == tuple(range(first, split+1))
                    and expression_leaves(right) == tuple(range(split+1, last+1)), 'Expression leaf order changed')
            tree = ({'plus': '+', 'minus': '-', 'times': '*'}[next(iter(operation))], left, right)
            require(expression_value(tree) == value, 'Expression arithmetic changed or overflowed')
            return tree

        tree = visit(root)
        require(len(seen) == 17 and expression_leaves(tree) == tuple(range(1, 10)), 'Expression omits nodes or leaves')
        require(expression_value(tree) == target, 'Expression misses its target')
        return tree
    if kind.startswith('keypad-'):
        values = named(elements)
        compact = kind == 'keypad-compact'
        require(set(values) == ({'lt', 'rt', 'br', 'bl'} if compact else
                                {'lt', 'rt', 'br', 'bl', 'n1', 'n2', 'n3', 'n4'}), 'Keypad structure changed')
        corners = {name: named(values[name]['elements']) for name in ('lt', 'rt', 'br', 'bl')}
        for corner in corners.values():
            require(set(corner) == {'row', 'col', 'digit'}, 'Keypad corner changed')
            r, c, digit = (corner[n]['value'] for n in ('row', 'col', 'digit'))
            require(type(r) is int and type(c) is int and 0 <= r <= 2 and 0 <= c <= 2
                    and digit == int(('789', '456', '123')[r][c]), 'Invalid keypad coordinate or digit')
        coords = tuple(corners[n][a]['value'] for n, a in (('lt', 'row'), ('lt', 'col'), ('br', 'row'), ('br', 'col')))
        top, left, bottom, right = coords
        require(corners['rt']['row']['value'] == top and corners['rt']['col']['value'] == right
                and corners['bl']['row']['value'] == bottom and corners['bl']['col']['value'] == left,
                'Corners do not form a rectangle')
        digits = [corners[n]['digit']['value'] for n in ('lt', 'rt', 'br', 'bl')]
        rotations = [sum(d * w for d, w in zip(digits[i:] + digits[:i], (1000, 100, 10, 1))) for i in range(4)]
        result = (*coords, *(rotations if compact else [values['n'+str(i)]['value'] for i in range(1, 5)]))
        require(result in keypad_rectangles(kind == 'keypad-strict'), 'Invalid keypad rectangle or rotation')
        return result
    if kind == 'multiple-choice':
        values = named(elements)
        require(set(values) == {'answers'}, 'Multiple-choice container changed')
        answers = named(values['answers']['elements'])
        require(set(answers) <= set('abcdef') and all(not a.get('elements') for a in answers.values()),
                'Multiple-choice features changed')
        result = tuple(name in answers for name in 'abcdef')
        require(result in multiple_choice_answers(), 'Answer truth values contradict the sentences')
        return result
    if kind.startswith('dorm-'):
        data = json.loads((ROOT / 'dorm/instance.json').read_text())
        interests = data['interests']
        source_population = kind != 'dorm-prose'
        if kind == 'dorm-source':
            interests = [interests[int(f'{i:04b}'[::-1], 2)] for i in range(16)]
        values = named(elements)
        expected_students = range(16 if source_population else 15)
        expected_names = {f's{i}' for i in expected_students} | {f'r{i}' for i in range(5)} | {f'i{i}' for i in range(8)} | {'totalScore'}
        require(set(values) == expected_names, 'Dorm population changed')
        hobby_ids = {values[f'i{i}']['uid']: i for i in range(8)}
        student_ids = {values[f's{i}']['uid']: i for i in expected_students}
        require(len(hobby_ids) == 8 and len(student_ids) == len(expected_students), 'Dorm identities repeated')
        for i in expected_students:
            attributes = values[f's{i}']['elements']
            ranks = [e['value'] for e in attributes if e['ident'] == 'rank']
            likes = [hobby_ids[e['value']] for e in attributes if e['ident'] == 'likes']
            require(ranks == [i] and len(likes) == len(set(likes))
                    and sum(1 << h for h in likes) == interests[i], 'Student preferences changed')
        rooms = []
        for i in range(5):
            attrs = named(values[f'r{i}']['elements'])
            room = tuple(student_ids[attrs[seat]['value']] for seat in ('first', 'second', 'third'))
            require(room[0] < room[1] < room[2], 'Room ordering changed')
            require(attrs['score']['value'] == dorm_score(interests, (room,)), 'Room score changed')
            rooms.append(room)
        require(rooms == sorted(rooms) and len({s for room in rooms for s in room}) == 15,
                'Student assigned twice or rooms unordered')
        if not source_population:
            require({s for room in rooms for s in room} == set(range(15)), 'A real student was omitted')
        require(values['totalScore']['value'] == dorm_score(interests, rooms), 'Dorm objective changed')
        return tuple(rooms)
    if kind.startswith('test-suite-'):
        filename, entries = COVERAGE_VARIANTS[kind.removeprefix('test-suite-')]
        data = json.loads((ROOT / 'test-suite' / filename).read_text())
        candidates = coverage_candidates(data, entries)
        values = named(elements)
        declared_count = values.pop('selectedCount', None)
        require(all(re.fullmatch(r'c\d+', name) and not node.get('elements') for name, node in values.items()),
                'Invalid selected coverage profile')
        selected = {int(name[1:]) for name in values}
        require(declared_count is None or declared_count['value'] == len(selected), 'Coverage profile count changed')
        require(all(0 <= i < len(candidates) for i in selected), 'Unknown coverage profile')
        covered = set().union(*(candidates[i][1] for i in selected))
        require(covered == set(coverage_clauses(candidates)), 'Selected tests omit a coverage requirement')
        # Every profile has original test IDs with exactly this coverage. Choosing
        # any one representative per profile preserves the checked witness.
        require(len({candidates[i][0][0] for i in selected}) == len(selected), 'Repeated original test')
        return (len(selected),)
    if kind in ('weighing-synthesis', 'weighing-signed-sums'):
        weights = named([e for e in elements if e['ident'] in {'w0', 'w1', 'w2', 'w3'}])
        require(set(weights) == {'w0', 'w1', 'w2', 'w3'}, 'Synthesized weight set changed')
        masses = tuple(named(weights[f'w{i}']['elements'])['mass']['value'] for i in range(4))
        require(all(type(w) is int and 1 <= w <= 40 for w in masses)
                and all(a < b for a, b in zip(masses, masses[1:])) and sum(masses) == 40,
                'Invalid synthesized weights')
        targets = {weights[f'w{i}']['uid']: mass for i, mass in enumerate(masses)}
        require(len(targets) == 4, 'Synthesized weights share an identity')
        if kind == 'weighing-signed-sums':
            require(len(elements) == 4 and {s[-1] for s in weighing_solutions(masses)} == set(range(1, 41)),
                    'Signed sums do not cover every required mass')
            return masses
        covered = []
        trials = [e for e in elements if e['ident'] not in weights]
        require(len(trials) == 40 and len({t['uid'] for t in trials}) == 40
                and all(re.fullmatch(r'trial\d*', t['ident']) for t in trials), 'Coverage trials changed')
        for trial in trials:
            attributes = trial['elements']
            objects = [e['value'] for e in attributes if e['ident'] == 'objectMass']
            require(len(objects) == 1 and type(objects[0]) is int, 'Invalid coverage target')
            covered.extend(objects)
            pans = [[targets[e['value']] for e in attributes if e['ident'] == side] for side in ('left', 'right')]
            require(all(len(p) == len(set(p)) for p in pans) and not set(pans[0]) & set(pans[1]),
                    'Repeated coverage weight')
            require(sum(pans[1]) == sum(pans[0]) + objects[0], 'Coverage trial is unbalanced')
        require(sorted(covered) == list(range(1, 41)), 'Coverage omits a required mass')
        return masses
    if kind.startswith('weighing-'):
        weights = (1, 3, 9) if kind == 'weighing-3' else (1, 3, 9, 27)
        values = named([e for e in elements if e['ident'] not in ('left', 'right')])
        targets = {values[f'w{w}']['uid']: w for w in weights}
        require(len(targets) == len(weights), 'Weight identities changed')
        for w in weights:
            require(named(values[f'w{w}']['elements'])['mass']['value'] == w, 'Weight mass changed')
        pans = []
        for name in ('left', 'right'):
            contents = [targets[e['value']] for e in elements if e['ident'] == name]
            require(len(contents) == len(set(contents)), 'Weight repeated on a pan')
            pans.append(set(contents))
        require(not pans[0] & pans[1], 'Weight on both pans')
        mass = values['objectMass']['value']
        require(type(mass) is int and mass > 0, 'Invalid object mass')
        side = 1 if 'objectOnLeft' in values else 2
        totals = [sum(pan) + (mass if side == i+1 else 0) for i, pan in enumerate(pans)]
        require(totals[0] == totals[1] > 0 and values['leftTotal']['value'] == totals[0]
                and values['rightTotal']['value'] == totals[1], 'Scale is not balanced')
        return (*(1 if w in pans[0] else 2 if w in pans[1] else 0 for w in weights), side, mass)
    if kind.startswith('quantifier-tree-'):
        prefix = kind.removeprefix('quantifier-tree-')
        leaves = []

        def walk(branches, depth, ancestors):
            variable = 'xyz'[depth]
            require(len(branches) == (2 if prefix[depth] == 'A' else 1), 'Incorrect quantifier branching')
            choices = []
            for branch in branches:
                require(branch['ident'] == variable + 'Choice', 'Incorrect choice level')
                children = branch['elements']
                flags = [e for e in children if e['ident'] == variable]
                require(len(flags) <= 1 and all(not e.get('elements') for e in flags), 'Invalid Boolean feature')
                value = bool(flags)
                choices.append(value)
                remaining = [e for e in children if e['ident'] != variable]
                if depth == 2:
                    require(not remaining, 'Unexpected leaf children')
                    x, y, z = (*ancestors, value)
                    require((x or y) and (not x or z) and (y or not z), 'Strategy has a losing leaf')
                    leaves.append((x, y, z))
                else:
                    walk(remaining, depth + 1, (*ancestors, value))
            if prefix[depth] == 'A':
                require(set(choices) == {False, True}, 'Universal choice omits a Boolean value')

        walk(elements, 0, ())
        return tuple(sorted(leaves))
    if kind.startswith('boolean-counterexamples-'):
        case = kind[-1]
        variables = 'wxyz' if case == 'b' else 'xyz'
        values = named(elements)
        require(set(values) <= set(variables) and all(not e.get('elements') for e in elements),
                'Invalid Boolean assignment')
        result = tuple(v in values for v in variables)
        require(result in boolean_identity_counterexamples(case), 'Assignment does not falsify the identity')
        return result
    if kind == 'subset-selection':
        targets = {e['uid']: e for e in elements if e['ident'] in ITEMS}
        require(len(targets) == 5, "Missing input items")
        for e in targets.values():
            require(named(e['elements'])['value']['value'] == ITEMS[e['ident']],
                    "Changed input weight")
        chosen = [e['value'] for e in elements if e['ident'] == 'selected']
        require(len(chosen) == len(set(chosen)), "Repeated selected item")
        result = tuple(sorted(ITEMS[targets[uid]['ident']] for uid in chosen))
        require(result and sum(result) == 0, "Not a nonempty zero-sum subset")
        return result
    if kind in ('clique', 'clique-presence'):
        data = json.loads((ROOT / 'clique/instance.json').read_text())
        vertices = {e['uid']: int(e['ident'][1:]) for e in elements if e['ident'].startswith('v')}
        require(set(vertices.values()) == set(range(1, data['vertices'] + 1)), 'Vertex set changed')
        if kind == 'clique':
            chosen = [vertices[e['value']] for e in elements if e['ident'] == 'chosen']
        else:
            chosen = [vertices[e['uid']] for e in elements
                      if any(child['ident'] == 'chosen' for child in e['elements'])]
        require(len(chosen) == len(set(chosen)), 'Repeated chosen vertex')
        edges = {tuple(sorted(edge)) for edge in data['edges']}
        result = tuple(sorted(chosen))
        require(all(pair in edges for pair in itertools.combinations(result, 2)), 'Chosen vertices are not a clique')
        return result
    values = named(elements)
    if kind == 'run-limited':
        require(set(values) == {f'p{i}' for i in range(10)}, 'Position set changed')
        require(len({e['uid'] for e in elements}) == 10, 'Sequence positions share an identity')
        bits = []
        for i in range(10):
            attributes = named(values[f'p{i}']['elements'])
            require(set(attributes) <= {'a', 'successor'}, 'Unexpected position attributes')
            if i < 9:
                require(attributes['successor']['value'] == values[f'p{i+1}']['uid'], 'Sequence successor changed')
            else:
                require('successor' not in attributes, 'Sequence has a trailing successor')
            bits.append('a' in attributes)
        require(tuple(bits) in run_limited_words(), 'Sequence has a run longer than three')
        return tuple(bits)
    if kind == 'recurrence':
        result = tuple(values[f'x{i}']['value'] for i in range(1, 8))
        require(all(type(v) is int and v >= 0 for v in result) and result[5] == 144,
                'Invalid recurrence terms')
        require(all(result[i+3] == result[i+2] * (result[i+1] + result[i]) for i in range(4)),
                'Recurrence equation violated')
        return result
    if kind.startswith('reverse-digits-'):
        result = tuple(values[v]['value'] for v in 'abc')
        require(all(type(v) is int for v in result)
                and result in reversed_digit_numbers(kind.endswith('source-smt')), 'Invalid reversed-digit assignment')
        return result
    if kind.startswith('kids-'):
        variant = kind.removeprefix('kids-')
        fruits = {values[name]['uid']: i for i, name in enumerate(('apple', 'banana', 'cherry', 'date'))}
        require(len(fruits) == 4, 'Fruit identities changed')
        preferences = ((2, 3), (0, 2), (1, 2), (0, 1, 3) if variant == 'prose' else (0, 2, 3))
        assignment = []
        for child, allowed in zip(('erica', 'frank', 'greg', 'hank'), preferences):
            attributes = values[child]['elements']
            likes = [fruits[e['value']] for e in attributes if e['ident'] == 'likes']
            require(len(likes) == len(set(likes)) and set(likes) == set(allowed), 'Fruit preferences changed')
            food = [fruits[e['value']] for e in attributes if e['ident'] == 'food']
            require(len(food) == 1, 'Each child must receive one fruit')
            assignment.extend(food)
        result = tuple(assignment)
        require(result in fruit_assignments(variant), 'Invalid fruit assignment')
        return result
    if kind == 'nonogram-runs':
        data = json.loads((ROOT / 'nonogram/instance.json').read_text())
        rows, cols = data['rows'], data['cols']
        require(set(values) == {f'row{i}' for i in range(len(rows))} | {f'col{i}' for i in range(len(cols))},
                'Nonogram line set changed')
        images = []
        for axis, clues, width in (('row', rows, len(cols)), ('col', cols, len(rows))):
            masks = []
            for i, clue in enumerate(clues):
                runs = named(values[f'{axis}{i}']['elements'])
                require(set(runs) == {f'r{j}' for j in range(len(clue))}, 'Nonogram run set changed')
                mask, previous_end = 0, -1
                for j, length in enumerate(clue):
                    attrs = named(runs[f'r{j}']['elements'])
                    start = attrs['start']['value']
                    require(attrs['length']['value'] == length and type(start) is int
                            and start > previous_end and 0 <= start <= width - length,
                            'Invalid nonogram interval')
                    mask |= ((1 << length) - 1) << start
                    previous_end = start + length
                masks.append(mask)
            images.append(masks)
        board = tuple(images[0])
        require(images[1] == [sum(((row >> c) & 1) << r for r, row in enumerate(board))
                               for c in range(len(cols))], 'Row and column images disagree')
        validate_nonogram(board, rows, cols)
        return board
    if kind.startswith('regex-'):
        case = kind.removeprefix('regex-')
        word = values['word']['value']
        require(type(word) is str and re.fullmatch(REGEX_PATTERNS[case], word), 'Invalid regex word')

        def choice(name, options, optional=False):
            children = named(values[name]['elements'])
            require(set(children) <= set(options) and len(children) in ((0, 1) if optional else (1,)),
                    'Invalid structural string choice')
            return next(iter(children), '')

        if case == 'color':
            reconstructed = 'colour' if 'british' in values else 'color'
        elif case == 'bsd':
            reconstructed = {'net': 'Net', 'open': 'Open', 'free': 'Free'}[
                choice('flavour', ('net', 'open', 'free'))] + 'BSD'
        elif case == 'steven':
            reconstructed = ('S' if 'capital' in values else 's') + 't' + choice(
                'ending', ('even', 'ephen', 'eve', 'evie'))
        else:
            reconstructed = (choice('shade', ('dark', 'light'), optional=True)
                             + choice('base', ('red', 'green', 'blue')) + ('ish' if 'ish' in values else ''))
        require(word == reconstructed, 'String does not match its feature choices')
        return word
    if kind == 'pour-static':
        require(set(values) == {f'state{i}' for i in range(len(values))}, 'Invalid state sequence')
        path = []
        for i in range(len(values)):
            state = values[f'state{i}']
            attributes = named(state['elements'])
            path.append(tuple(attributes[name]['value'] for name in 'abc'))
            if i + 1 < len(values):
                require(attributes['successor']['value'] == values[f'state{i+1}']['uid'], 'State successor changed')
            else:
                require('successor' not in attributes, 'Final state has a successor')
        validate_pour_path(path)
        return tuple(path)
    if kind == 'truth-domain':
        require(set(values) == {'truthFalse', 'truthTrue'}, 'Boolean domain changed')
        require(values['truthFalse']['uid'] != values['truthTrue']['uid'], 'Boolean values are not distinct')
        return ()
    if kind == 'fred':
        result = []
        for name in ('ed', 'fred', 'ted'):
            verdict = named(values[name]['elements'])['verdict']
            choices = named(verdict['elements'])
            require(set(choices) in ({'guilty'}, {'innocent'}), 'Invalid verdict')
            result.append('guilty' in choices)
        require(tuple(result) in fred_verdicts(), 'Verdicts contradict the statements')
        return tuple(result)
    if kind == 'alphametics':
        result = tuple(values[name]['value'] for name in 'demnorsy')
        require(all(type(n) is int and 0 <= n <= 9 for n in result), 'Invalid digit')
        require(len(set(result)) == 8, 'Repeated alphametic digit')
        d, e, m, n, o, r, s, y = result
        require(1000*s + 100*e + 10*n + d + 1000*m + 100*o + 10*r + e
                == 10000*m + 1000*o + 100*n + 10*e + y, 'Invalid alphametic sum')
        if 'c1' in values:
            carries = tuple(values[f'c{i}']['value'] for i in range(1, 4))
            require(carries == ((d+e)//10, (n+r+(d+e)//10)//10,
                                (e+o+(n+r+(d+e)//10)//10)//10), 'Invalid carries')
        return result
    if kind == 'assignment':
        tasks = {values[f'task{i}']['uid']: i for i in range(3)}
        result = []
        for i in range(3):
            attributes = named(values[f'worker{i}']['elements'])
            choice = tasks[attributes['task']['value']]
            require(attributes['cost']['value'] == ASSIGNMENT_COSTS[i][choice], 'Incorrect worker cost')
            result.append(choice)
        require(len(set(result)) == 3, 'Task assigned twice')
        require(values['total']['value'] == assignment_cost(result), 'Incorrect total assignment cost')
        return tuple(result)
    if kind == 'backup':
        data = json.loads((ROOT / 'backup/instance.json').read_text())
        disks = {e['uid']: int(name[4:]) for name, e in values.items() if name.startswith('disk')}
        selected = tuple(sorted(disks.values()))
        require(data['required_storage'] in selected, 'Required storage missing')
        occupied = {i: 0 for i in selected}
        for i, size in enumerate(data['files']):
            attributes = named(values[f'file{i}']['elements'])
            require(attributes['size']['value'] == size, 'File size changed')
            occupied[disks[attributes['location']['value']]] += size
        for i in selected:
            attributes = named(values[f'disk{i}']['elements'])
            require(attributes['capacity']['value'] == data['storages'][i], 'Storage capacity changed')
            require(attributes['used']['value'] == occupied[i] <= data['storages'][i], 'Invalid storage load')
        return selected
    if kind == 'vm-packing':
        data = json.loads((ROOT / 'vm-packing/instance.json').read_text())
        server_nodes = {name: e for name, e in values.items() if name.startswith('srv')}
        servers = {e['uid']: int(name[3:]) for name, e in server_nodes.items()}
        require(len(servers) == len(server_nodes) and all(0 <= i < len(data['servers']) for i in servers.values()),
                'Invalid server identities')
        selected = tuple(sorted(servers.values()))
        require(set(values) == set(server_nodes) | {f'vm{i}' for i in range(len(data['vms']))}
                | {'totalRam', 'totalStorage'}, 'VM population changed')
        loads = {i: [0, 0] for i in selected}
        for i, demand in enumerate(data['vms']):
            attrs = named(values[f'vm{i}']['elements'])
            require([attrs[n]['value'] for n in ('ram', 'storage')] == demand, 'VM demand changed')
            require(attrs['host']['value'] in servers, 'VM uses an unselected server')
            host = servers[attrs['host']['value']]
            for d in range(2):
                loads[host][d] += demand[d]
        for i in selected:
            attrs = named(values[f'srv{i}']['elements'])
            require([attrs[n]['value'] for n in ('ram', 'storage')] == data['servers'][i],
                    'Server capacity changed')
            require([attrs[n]['value'] for n in ('usedRam', 'usedStorage')] == loads[i]
                    and all(a <= b for a, b in zip(loads[i], data['servers'][i])), 'Server overloaded')
        score = vm_objectives(data['servers'], selected)
        require((values['totalRam']['value'], values['totalStorage']['value']) == score[1:],
                'Server resource totals changed')
        return selected
    if kind == 'polite-customer':
        require(set(values) == {f'n{n}' for n in NOTE_VALUES}
                | {'change', 'payment', 'cashierPenalty', 'banknoteCount'}, 'Transaction structure changed')
        change, payment = [], []
        for value, cash, wallet, penalty in zip(NOTE_VALUES, REGISTER_NOTES, WALLET_NOTES, REGISTER_PENALTIES):
            attrs = named(values[f'n{value}']['elements'])
            require(tuple(attrs[n]['value'] for n in ('denomination', 'cashAvailable', 'walletAvailable', 'penalty'))
                    == (value, cash, wallet, penalty), 'Banknote inventory changed')
            c, w = (attrs[n]['value'] for n in ('cashCount', 'walletCount'))
            require(type(c) is int and type(w) is int and 0 <= c <= cash and 0 <= w <= wallet,
                    'Unavailable banknotes exchanged')
            require(tuple(attrs[n]['value'] for n in ('cashValue', 'walletValue', 'cashPenalty', 'count'))
                    == (value*c, value*w, penalty*c, c+w), 'Banknote contributions changed')
            change.append(c)
            payment.append(w)
        result = (*change, *payment)
        change_total = sum(n*v for n, v in zip(change, NOTE_VALUES))
        payment_total = sum(n*v for n, v in zip(payment, NOTE_VALUES))
        require(payment_total - change_total == 2135, 'Incorrect net payment')
        require(tuple(values[n]['value'] for n in ('change', 'payment', 'cashierPenalty', 'banknoteCount'))
                == (change_total, payment_total, polite_penalty(result), sum(result)), 'Transaction totals changed')
        return result
    if kind.startswith('vessel-'):
        bases = 2 if kind == 'vessel-can' else 1
        require(set(values) == {'radius', 'height', 'radiusSquared', 'baseArea', 'circumference',
                                'volume', 'wallArea', 'surface'}, 'Vessel structure changed')
        radius, height = (values[name]['value'] for name in ('radius', 'height'))
        require(type(radius) is int and type(height) is int and radius > 0 and height > 0,
                'Invalid vessel dimensions')
        expected = (radius*radius, 3*radius*radius, 6*radius, 3*radius*radius*height,
                    6*radius*height, vessel_surface((radius, height), bases))
        require(tuple(values[name]['value'] for name in ('radiusSquared', 'baseArea', 'circumference',
                                                        'volume', 'wallArea', 'surface')) == expected,
                'Vessel arithmetic changed or overflowed')
        require(10000 <= expected[3] <= 10500 and all(0 <= n < 65536 for n in expected),
                'Vessel volume or unsigned range invalid')
        return radius, height
    if kind == 'calculator':
        result = tuple(values[name]['value'] for name in ('x', 'y', 'z'))
        require(result == (2, 3, 5), 'Incorrect calculator result')
        return result
    if kind == 'reciprocals':
        result = tuple(Fraction(values[name]['value']['exact']) for name in ('x', 'y'))
        x, y = result
        require(x > 0 and y > 0 and x + y == 4 * x * y, 'Invalid exact-real witness')
        require(1 / x + 1 / y == 4, 'Incorrect reciprocal sum')
        return result
    if kind == 'menu':
        result = tuple(values[name]['value'] for name in 'abcdef')
        require(all(type(n) is int and n >= 0 for n in result), 'Invalid order quantity')
        require(sum(q * p for q, p in zip(result, MENU_PRICES)) == 1505, 'Incorrect order price')
        return result
    if kind == 'workshop':
        result = tuple(values[name]['value'] for name in ('cutA', 'cutB', 'cutC', 'cutD'))
        require(all(type(n) is int and n >= 0 for n in result), 'Invalid cut count')
        a, b, c, d = result
        require(3 * a + 2 * b + c == values['outputA']['value'] == 800, 'Incorrect A production')
        require(a + 6 * b + 9 * c + 13 * d == values['outputB']['value'] == 400, 'Incorrect B production')
        require(sum(result) == values['pieces']['value'], 'Incorrect workpiece count')
        return result
    if kind == 'animals':
        result = tuple(values[name]['value'] for name in ('dog', 'cat', 'rabbit'))
        require(all(type(n) is int and 0 <= n < 65536 for n in result), 'Invalid unsigned weight')
        dog, cat, rabbit = result
        require((rabbit + cat) % 65536 == 10 and (dog + rabbit) % 65536 == 20
                and (dog + cat) % 65536 == 24, 'Incorrect modular sums')
        return result
    if kind == 'queens':
        require(set(values) == {f'q_{r}' for r in range(8)}, 'Incorrect queens')
        result = []
        for r in range(8):
            attributes = named(values[f'q_{r}']['elements'])
            require(attributes['row']['value'] == r, 'Queen changed row')
            result.append(attributes['column']['value'])
        require(nonattacking(result), 'Attacking queens')
        return tuple(result)
    if kind == 'committees':
        people = {values[f'p{i}']['uid']: i for i in range(1, 8)}
        result = []
        for i, members in enumerate(COMMITTEES, 1):
            children = values[f's{i}']['elements']
            chosen = [people[e['value']] for e in children if e['ident'] == 'members']
            require(len(chosen) == 3 and set(chosen) == set(members), 'Committee membership changed')
            hours = [e['value'] for e in children if e['ident'] == 'hour']
            require(len(hours) == 1 and hours[0] in range(3), 'Invalid meeting hour')
            result.append(hours[0])
        require(tuple(result) in committee_schedules(), 'Conflicting meetings')
        return tuple(result)
    if kind == 'subset-indicators':
        require(set(values) == set(ITEMS), "Unexpected indicator declarations")
        require(all(values[name]['value'] in (0, 1) for name in ITEMS), "Nonbinary indicator")
        result = tuple(weight for name, weight in ITEMS.items() if values[name]['value'])
        require(result and sum(result) == 0, "Not a nonempty zero-sum subset")
        return result
    if kind == 'popsicles':
        result = tuple(values[name]['value'] for name in ('singles', 'triples', 'quintuples'))
        require(all(type(n) is int and n >= 0 for n in result), "Invalid purchase count")
        a, b, c = result
        require(a + 2 * b + 3 * c == values['cost']['value'] == 8, "Incorrect spending")
        require(a + 3 * b + 5 * c == values['total']['value'], "Incorrect popsicle total")
        return result
    if kind == 'sudoku-named':
        require(set(values) == {f'r_{r}' for r in range(9)}, "Unexpected rows")
        board = []
        for r in range(9):
            cells = named(values[f'r_{r}']['elements'])
            require(set(cells) == {f'c_{c}' for c in range(9)}, "Unexpected columns")
            board.extend(cells[f'c_{c}']['value'] for c in range(9))
        validate_sudoku(board, givens)
        return tuple(board)
    raise ValueError(f'Unknown projection: {kind}')


def validate_pour_path(path):
    require(path and path[0] == POUR_START and path[-1] == POUR_GOAL, 'Incorrect plan endpoints')
    require(len(set(path)) == len(path), 'Plan repeats a state')
    for state in path:
        require(len(state) == 3 and all(type(v) is int and 0 <= v <= c
                                      for v, c in zip(state, POUR_CAPACITIES)), 'Invalid jug contents')
        require(sum(state) == sum(POUR_START), 'Water was lost or created')
    require(all(following in set(pour_successors(current)) for current, following in zip(path, path[1:])),
            'Not a maximal physical pour')


JVM_HEAP = '4g'
JVM_STACK = '16m'
Z3_MAX_SLOTS = None


def run_cli(jar, backend, model, timeout, log, options):
    opts = list(options)
    if backend == 'z3':
        target_ms = max(1000, int(timeout * 1000))
        replaced = False
        for i, opt in enumerate(opts):
            if opt == '--timeout' and i + 1 < len(opts):
                try:
                    opts[i + 1] = str(max(int(opts[i + 1]), target_ms))
                except ValueError:
                    opts[i + 1] = str(target_ms)
                replaced = True
                break
            if opt.startswith('--timeout='):
                try:
                    opts[i] = f"--timeout={max(int(opt.split('=', 1)[1]), target_ms)}"
                except ValueError:
                    opts[i] = f"--timeout={target_ms}"
                replaced = True
                break
        if not replaced:
            opts.extend(['--timeout', str(target_ms)])
        if Z3_MAX_SLOTS is not None and '--z3-max-slots' not in opts:
            opts.extend(['--z3-max-slots', str(Z3_MAX_SLOTS)])
    jvm_args = [f'-Xmx{JVM_HEAP}']
    if JVM_STACK:
        jvm_args.append(f'-Xss{JVM_STACK}')
    command = ['java', *jvm_args, '-jar', str(jar), '--backend', backend,
               '--file', str(model), *opts]
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        process = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        output = exc.stdout or b''
        errors = exc.stderr or b''
        if isinstance(output, bytes):
            output = output.decode('utf-8', errors='replace')
        if isinstance(errors, bytes):
            errors = errors.decode('utf-8', errors='replace')
        log.write_text(output + '\nSTDERR\n' + errors + '\nPROCESS TIMEOUT\n')
        raise
    log.write_text(process.stdout + '\nSTDERR\n' + process.stderr)
    require(process.returncode == 0, process.stderr or process.stdout)
    non_banner = '\n'.join(
        line for line in (process.stdout + '\n' + process.stderr).splitlines()
        if not line.startswith('Optimizing with Z3 (')
    )
    require(not re.search(r'\b(unknown|inconclusive|timed out|timeout)\b',
                          non_banner, re.I), "Inconclusive solver result")
    return process.stdout


def invoke(jar, backend, model, timeout, cap, log, extra_options=(), complete=True):
    output = run_cli(jar, backend, model, timeout, log,
                     [*extra_options, '--json', '-n', str(cap)])
    instances = [json.loads(line) for line in output.splitlines()
                 if line.startswith('{')]
    # The CLI may stop at -n. Only a conclusive return below the cap is exhaustive.
    require(not complete or len(instances) < cap, "Enumeration cap reached; completeness unestablished")
    require(re.search(r'Generated \d+ (?:(?:Pareto-)?optimal )?(?:instance|trace)\(s\)', output)
            or 'No instances found' in output
            or 'No traces found' in output
            or 'No more instances' in output, "Missing conclusive CLI summary")
    return instances


def check_sorting_consistency(jar, backend, encoding, timeout, log_root):
    instances = invoke(jar,backend,ROOT/encoding['consistency_model'],timeout,1,
                       log_root/f"{encoding['id']}-{backend}-base.log",complete=False)
    require(len(instances) == 1, 'Sorting proof has an inconsistent base model')
    project_sorting(encoding['projection'],instances[0])


def check_sorting_probes(jar, backend, encoding, timeout, temporary, log_root):
    _, kind, size = encoding['projection'].split('-')
    probes = sorting_probes(int(size), kind == 'presence', encoding.get('probe_domain') == 'bounded')
    source = (ROOT/encoding['model']).as_posix()
    def check(index, inputs):
        terms = [('' if value else 'no ')+f'inputs.x{i}' if kind == 'presence' else f'inputs.x{i} = {integer_constant(value)}'
                 for i, value in enumerate(inputs)]
        name = f"{encoding['id']}-{backend}-{index}"
        path = Path(temporary)/(name+'.cfr')
        path.write_text(f'//# OPTIONS --import="{source}"\n[ '+ ' && '.join(terms)+' ]\n')
        instances = invoke(jar,backend,path,timeout,2,log_root/(name+'.log'))
        require(len(instances) == 1 and project_sorting(encoding['projection'],instances[0]) == inputs,
                'Fixed sorting input lacks its unique valid execution')
    pool = ThreadPoolExecutor(max_workers=4)
    try:
        futures = [pool.submit(check,index,inputs) for index,inputs in enumerate(probes)]
        for future in as_completed(futures):
            future.result()
    finally:
        pool.shutdown(wait=True,cancel_futures=True)


def golf_schedule_constraint(schedule):
    """Match weekly partitions while ignoring group and seat labels."""
    terms = []
    for week, groups in enumerate(schedule):
        for group in groups:
            members = '(' + ' ++ '.join(f'p[{player - 1}]' for player in group) + ')'
            terms.append('(' + ' || '.join(
                f'w[{week}].g[{i}].members.dref = {members}'
                for i in range(len(groups))) + ')')
    return '(' + ' && '.join(terms) + ')'


def check_golf_cover(jar, backend, encoding, expected, timeout, temporary, log_root):
    """Witness every expected partition and rule out every other partition.

    The original model partitions a fixed population each week. Equality of
    group member sets therefore identifies exactly the decoder's projection;
    group labels, seat order and reference identities may still vary freely.
    """
    require(expected and all(expected), 'Golf coverage needs nonempty schedules')
    ident = encoding['id']
    options = encoding.get('backend_options', {}).get(backend, [])
    source = (ROOT / encoding['model']).as_posix()
    formulas = []
    for index, schedule in enumerate(sorted(expected)):
        formula = golf_schedule_constraint(schedule)
        formulas.append(formula)
        path = Path(temporary) / f'{ident}-partition-{index}.cfr'
        path.write_text(f'//# OPTIONS --import="{source}"\n[ {formula} ]\n')
        instances = invoke(jar, backend, path, timeout, 1,
                           log_root / f'{ident}-{backend}-partition-{index}.log', options, complete=False)
        require(len(instances) == 1 and project(encoding['projection'], instances[0], []) == schedule,
                'Expected golf partition lacks a valid witness')
    path = Path(temporary) / f'{ident}-outside.cfr'
    path.write_text(f'//# OPTIONS --import="{source}"\n'
                    + ''.join(f'[ !{formula} ]\n' for formula in formulas))
    require(not invoke(jar, backend, path, timeout, 2,
                       log_root / f'{ident}-{backend}-outside.log', options),
            'Golf model admits a partition outside the complete reference set')


def validate_nonogram(board, rows, cols):
    require(len(board) == len(rows) and all(type(row) is int and 0 <= row < 1 << len(cols) for row in board),
            'Invalid nonogram bitmap')
    require([run_lengths((row >> c) & 1 for c in range(len(cols))) for row in board] == list(map(tuple, rows)),
            'Nonogram row clues differ')
    require([run_lengths((row >> c) & 1 for row in board) for c in range(len(cols))] == list(map(tuple, cols)),
            'Nonogram column clues differ')


def check_real_assertion(jar, model, timeout, log, holds):
    output = run_cli(jar, 'z3', model, timeout, log, ['--json', '-v'])
    require(output.count('Assertion holds within the scopes.') == int(holds)
            and output.count('Assertion has a counterexample.') == int(not holds)
            and 'Assertion is undefined' not in output, 'Unexpected assertion result')
    if not holds:
        witnesses = [json.loads(line) for line in output.splitlines() if line.startswith('{')]
        require(len(witnesses) == 1, 'Missing assertion counterexample')
        project('reciprocals', witnesses[0], [])


def check_mine_classification(jar, backend, encoding, timeout, temporary, log_root):
    _, representation, key = encoding['projection'].split('-', 2)
    rows = json.loads((ROOT/'minesweeper/instances.json').read_text())['cases'][key]['rows']
    analysis = minesweeper_analysis(tuple(rows))
    model = ROOT/encoding['model']
    ident = encoding['id']
    base = invoke(jar, backend, model, timeout, 1, log_root/f'{ident}-{backend}-base.log', complete=False)
    require(bool(base) == (analysis is not None), 'Minesweeper base consistency differs')
    if analysis is None:
        return
    require(len(base) == 1, 'Missing Minesweeper base witness')
    project(encoding['projection'], base[0], [])

    def probe(task):
        index, value = task
        r, c = divmod(index, len(rows[0]))
        expression = (f'r{r}.c{c} = {value}' if representation == 'integers'
                      else ('' if value else 'no ')+f'r{r}.c{c}')
        path = Path(temporary)/f'{ident}-{backend}-{r}-{c}-{value}.cfr'
        path.write_text(f'//# OPTIONS --import="{model}"\n[ {expression} ]\n')
        instances = invoke(jar, backend, path, timeout, 1,
                           log_root/f'{ident}-{backend}-{r}-{c}-{value}.log', complete=False)
        expected_sat = mine_witness(rows, index, value) is not None
        require(bool(instances) == expected_sat, f'Mine probe differs at ({r},{c}) = {value}')
        if instances:
            require(len(instances) == 1, 'Unexpected mine probe witness count')
            mask, = project(encoding['projection'], instances[0], [])
            require(bool(mask & (1 << index)) == bool(value), 'Mine witness violates its probe')

    # Independent invocations use separate wrapper and log files. This runner
    # checks correctness and makes no timing comparison between encodings.
    pool = ThreadPoolExecutor(max_workers=4)
    try:
        futures = [pool.submit(probe,(index,value)) for index in analysis['hidden'] for value in (0,1)]
        for future in as_completed(futures):
            future.result()
    finally:
        # A single inconclusive probe already prevents a complete classification.
        # Finish active checks but do not launch the remaining queued processes.
        pool.shutdown(wait=True,cancel_futures=True)
    (log_root/f'{ident}-{backend}-classification.json').write_text(json.dumps({
        name: [divmod(i, len(rows[0])) for i in analysis[name]] for name in ('safe', 'mines', 'ambiguous')}, indent=2)+'\n')


VALID_ENCODING_STATUSES = frozenset({
    'checked', 'checked-on-patch', 'in-progress', 'inconclusive', 'blocked-implementation',
})
VALID_BACKENDS = frozenset({'choco', 'z3', 'alloy'})


def check_catalog():
    catalog = json.loads((ROOT / 'traceability.json').read_text())
    manifest = json.loads((ROOT / 'encodings.json').read_text())
    sections = {row['id']: row for row in catalog['entries']}
    require(len(sections) == len(catalog['entries']), "Duplicate section IDs")
    encodings = {row['id']: row for row in manifest['encodings']}
    require(len(encodings) == len(manifest['encodings']), "Duplicate encoding IDs")
    for section in sections.values():
        require(section['status'] in catalog['statuses'], "Unknown section status")
        require('kind' not in section and section.get('entry_kind') in
                (None, 'embedded-problem', 'parameter-instance', 'external-reference'),
                "Use entry_kind consistently for added inventory entries")
        require(section['parent'] is None or section['parent'] in sections, "Missing parent")
        if section['status'] == 'excluded-assistant':
            require(bool(section.get('reason')), "Excluded section needs a reason")
        for draft in section.get('draft_files', []):
            require((ROOT / draft).is_file(), f"Missing draft file: {draft}")
        for ident in section['encodings']:
            require(ident in encodings and encodings[ident]['section'] == section['id'],
                    "Broken section-to-encoding link")
        require(all(ident in encodings for ident in section.get('related_encodings', [])),
                'Broken link to an encoding shared by another source section')
    for encoding in encodings.values():
        require(encoding['status'] in VALID_ENCODING_STATUSES,
                f"Unknown encoding status: {encoding.get('status')}")
        if encoding['status'] == 'checked':
            require(isinstance(encoding.get('checked_baseline'), str) and bool(encoding['checked_baseline'].strip()),
                    f"Checked encoding missing checked_baseline: {encoding['id']}")
        if 'checks' in encoding:
            require(isinstance(encoding['checks'], dict)
                    and set(encoding['checks']) <= VALID_BACKENDS
                    and all(isinstance(v, str) and bool(v.strip()) for v in encoding['checks'].values()),
                    f"Invalid checks map on {encoding['id']}")
        if 'patched_checks' in encoding:
            require(isinstance(encoding['patched_checks'], dict) and bool(encoding['patched_checks']),
                    f"patched_checks must be a non-empty object on {encoding['id']}")
        require(encoding['section'] in sections, "Unknown source section")
        require(encoding['id'] in sections[encoding['section']]['encodings'], "Missing reverse link")
        require((ROOT / encoding['model']).is_file(), "Missing model")
        require('scenario_model' not in encoding or (ROOT / encoding['scenario_model']).is_file(),
                'Missing scenario base model')
        require('consistency_model' not in encoding or (ROOT / encoding['consistency_model']).is_file(),
                'Missing proof consistency model')
        require(bool(encoding['sources']), "Missing source attribution")
        require(type(encoding.get('enumeration_cap', 128)) is int and encoding.get('enumeration_cap', 128) >= 2,
                'Invalid enumeration cap')
        require(all(backend in encoding['backends'] and workload == 'golf-partition-cover'
                    and encoding['projection'].startswith('golf-')
                    and encoding.get('workload') == 'complete-enumeration'
                    for backend, workload in encoding.get('backend_workloads', {}).items()),
                'Invalid backend verification workload')
        scenarios = encoding.get('scenarios', {})
        require(all(set(scenario) <= {'backend_options', 'blocked', 'resource_limited'}
                    for scenario in scenarios.values()), 'Invalid scenario override')
        for configuration in (encoding, *scenarios.values()):
            for field in ('blocked', 'resource_limited'):
                require(all(backend in encoding['backends'] and bool(reason)
                            for backend, reason in configuration.get(field, {}).items()), 'Invalid backend limitation record')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jar', type=Path,
                        default=Path(os.environ['CLAFERSG_JAR']) if os.environ.get('CLAFERSG_JAR') else None,
                        help='Path to clafersg JAR (or set CLAFERSG_JAR)')
    parser.add_argument('--backends', default='choco,z3')
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--heap', default='4g', help='JVM max heap size passed to -Xmx (default: 4g)')
    parser.add_argument('--stack', default='16m', help='JVM thread stack size passed to -Xss (default: 16m)')
    parser.add_argument('--z3-max-slots', type=int, default=None,
                        help='Optional --z3-max-slots limit forwarded to clafersg for Z3 runs')
    parser.add_argument('--filter', default='.*', help='Regular expression matching check IDs')
    parser.add_argument('--retry-blocked', action='store_true',
                        help='Retry known implementation blockers, for example with a patched --jar')
    parser.add_argument('--retry-resource-limits', action='store_true',
                        help='Retry recorded per-backend resource limits')
    parser.add_argument('--report', type=Path,
                        default=Path(tempfile.gettempdir()) / 'clafer-sat-smt-checks.json')
    args = parser.parse_args()
    require(args.jar is not None and args.jar.is_file(),
            "Specify --jar /path/to/clafersg.jar or set CLAFERSG_JAR")
    require(args.timeout > 0, "Timeout must be positive")
    global JVM_HEAP, JVM_STACK, Z3_MAX_SLOTS
    JVM_HEAP = args.heap
    JVM_STACK = args.stack or None
    Z3_MAX_SLOTS = args.z3_max_slots
    backends = args.backends.split(',')
    require(all(b in ('choco', 'z3', 'alloy') for b in backends), "Unknown backend")
    manifest = check_catalog()
    selected = re.compile(args.filter)
    givens = json.loads((ROOT / 'sudoku/instance.json').read_text())['rows']
    boards = sudoku_solutions(givens)
    require(len(boards) == 1, "The book Sudoku was not independently proved unique")
    feasible = purchases()
    optimum = max(a + 3 * b + 5 * c for a, b, c in feasible)
    plans = workshop_plans()
    minimum_pieces = min(map(sum, plans))
    weights = animal_weights()
    assignments = assignment_solutions()
    min_cost = min(map(assignment_cost, assignments))
    graph = json.loads((ROOT / 'clique/instance.json').read_text())
    cliques = maximum_cliques(graph['vertices'], graph['edges'])
    backup = json.loads((ROOT / 'backup/instance.json').read_text())
    backups = minimum_backup_selections(backup['storages'], backup['files'], backup['required_storage'])
    nonogram = json.loads((ROOT / 'nonogram/instance.json').read_text())
    vm_data = json.loads((ROOT / 'vm-packing/instance.json').read_text())
    vm_servers, vm_demands = (tuple(map(tuple, vm_data[key])) for key in ('servers', 'vms'))
    vm_feasible = feasible_vm_selections(vm_servers, vm_demands)
    vm_minimum = min(map(len, vm_feasible))
    vm_front = pareto_vm_selections(vm_servers, vm_feasible)
    coverage_minima = {}
    for name, (filename, entries) in COVERAGE_VARIANTS.items():
        data = json.loads((ROOT / 'test-suite' / filename).read_text())
        candidates = coverage_candidates(data, entries)
        coverage_minima[name] = len(minimum_cover(coverage_clauses(candidates).values()))
    transactions = polite_transactions()
    polite_min_penalty = min(map(polite_penalty, transactions))
    polite_min_notes = min(map(sum, transactions))
    dorm = json.loads((ROOT / 'dorm/instance.json').read_text())
    dorm_prose_score, dorm_prose = optimal_dorm_partitions(tuple(dorm['interests'][:-1]))
    dorm_dummy_score, dorm_dummy = optimal_dorm_partitions(tuple(dorm['interests']), 1)
    source_interests = tuple(dorm['interests'][int(f'{i:04b}'[::-1], 2)] for i in range(16))
    dorm_source_score, dorm_source = optimal_dorm_partitions(source_interests, 1)
    vessels = vessel_dimensions()
    vessel_minima = {bases: min(vessel_surface(dims, bases) for dims in vessels) for bases in (1, 2)}
    registers = json.loads((ROOT / 'register-allocation/instance.json').read_text())
    register_lower_bound = register_minimum(registers['live_sets'])
    grouping = json.loads((ROOT / 'balanced-groups/instance.json').read_text())
    validate_balanced_groups(grouping['book_witness'], grouping['conflicts'])
    marriage = json.loads((ROOT / 'stable-marriage/instance.json').read_text())
    marriages = stable_matchings(marriage['men_preferences'], marriage['women_preferences'])
    dependency = json.loads((ROOT / 'dependency-order/instance.json').read_text())
    crossword_words = json.loads((ROOT/'crossword/instance.json').read_text())['words']
    crossword_indices = {word: [w for w in crossword_words if len(w) == len(word)].index(word)
                         for word in ('spur', 'teacher')}
    golf_cases = json.loads((ROOT/'social-golfer/instances.json').read_text())['cases']
    golf_expected = {}
    for key, case in golf_cases.items():
        groups, players, weeks = (case[k] for k in ('groups', 'players_per_group', 'weeks'))
        if groups*players <= 8:
            golf_expected['golf-'+key] = small_golf_schedules(groups, players, weeks, case['symmetry'])
        else:
            validate_golf_schedule(case['witness'], groups, players, weeks, case['symmetry'])
            golf_expected['golf-'+key] = {()}
            golf_expected['golf-'+key+'-witness'] = {()}
    expected = {
        **{f'crossword-{key}': {()} for key in ('khachbar-1', 'khachbar-4', 'british', 'british-witness',
                                             'khachbar-1-ascii', 'khachbar-4-ascii', 'british-ascii', 'british-ascii-witness')},
        **{f'menage-{n}': menage_seatings(n) for n in (2, 3, 4, 5)},
        'menage-3-both': menage_seatings(3, True),
        'subset-selection': subset_solutions(), 'subset-indicators': subset_solutions(),
        'popsicles-counts': feasible,
        'popsicles-optimize': {p for p in feasible if p[0] + 3 * p[1] + 5 * p[2] == optimum},
        'sudoku-named': set(boards),
        'calculator-integers': {(2, 3, 5)},
        'menu-cents': menu_orders(),
        'workshop-exact': plans,
        'workshop-optimize': {p for p in plans if sum(p) == minimum_pieces},
        'animals-modular': weights,
        'animals-small': {w for w in weights if max(w) <= 30},
        'queens-rows': queen_boards(),
        'committees-membership': committee_schedules(),
        'reciprocals-witness': {(Fraction(1), Fraction(1, 3))},
        'fred-verdicts': fred_verdicts(),
        'alphametics-positional': alphametic_solutions(),
        'alphametics-carries': alphametic_solutions(),
        'alphametics-nonzero': {a for a in alphametic_solutions() if a[2] != 0 and a[6] != 0},
        'assignment-feasible': assignments,
        'assignment-optimize': {a for a in assignments if assignment_cost(a) == min_cost},
        'clique-optimize': cliques,
        'clique-neighborhood': cliques,
        'backup-optimize': backups,
        'pour-seven-pours': shortest_pour_paths(),
        'pour-six-pours': set(),
        'pour-temporal': shortest_pour_paths(),
        'kids-prose': fruit_assignments('prose'),
        'kids-smt': fruit_assignments('smt'),
        'nonogram-runs': nonogram_solutions(nonogram['rows'], nonogram['cols']),
        'nonogram-quantified-runs': nonogram_solutions(nonogram['rows'], nonogram['cols']),
        'weighing-three': weighing_solutions(),
        'weighing-object-left': {w for w in weighing_solutions() if w[-2] == 1},
        'weighing-four': weighing_solutions((1, 3, 9, 27)),
        'weighing-synthesis': bachet_weight_sets(),
        'weighing-synthesis-fixed': bachet_weight_sets(),
        'weighing-signed-sums': bachet_weight_sets(),
        'run-limited-presence': run_limited_words(),
        'recurrence-nonnegative': recurrence_solutions(),
        'recurrence-positive': {x for x in recurrence_solutions() if min(x) > 0},
        'reverse-digits-full': reversed_digit_numbers(),
        'reverse-digits-last-two': reversed_digit_numbers(),
        'reverse-digits-source-smt': reversed_digit_numbers(True),
        'vm-minimum-servers': {picked for picked in vm_feasible if len(picked) == vm_minimum},
        'vm-pareto': vm_front,
        'polite-small-notes': {t for t in transactions if polite_penalty(t) == polite_min_penalty},
        'polite-fewest-notes': {t for t in transactions if sum(t) == polite_min_notes},
        'multiple-choice': multiple_choice_answers(),
        'keypad-source': keypad_rectangles(),
        'keypad-compact': keypad_rectangles(),
        'keypad-strict': keypad_rectangles(True),
        'jumps-source': jump_solutions(True),
        'jumps-source-optimize': {s for s in jump_solutions(True) if sum(s) == min(map(sum, jump_solutions(True)))},
        'jumps-relative': jump_solutions(),
        'jumps-relative-optimize': {s for s in jump_solutions() if sum(s) == min(map(sum, jump_solutions()))},
        'jumps-boundary': {-128, 127},
        **{f'registers-{n}': {n} if n >= register_lower_bound else set() for n in (9, 10, 11, 12)},
        'registers-optimize': {register_lower_bound},
        'balanced-groups': {()},
        **{f'circuit-{kind}-{mode}': minimum_circuit_suites(kind == 'observable')
           for kind in ('activation', 'observable') for mode in ('three', 'optimize')},
        'circuit-symbolic-2': set(),
        'circuit-symbolic-3': minimum_circuit_suites(),
        'marriage-references': marriages,
        'marriage-presence': marriages,
        'dependency-order': topological_orders(dependency['vertices'], dependency['before']),
        **golf_expected,
        **{f'missing-operators-{t}': expression_solutions(t) for t in (0, 1234, 5430, 5432)},
        **{f'missing-fixed-{t}': {tree for tree in expression_solutions(t) if expression_shape(tree) ==
              expression_shapes()[json.loads((ROOT / 'missing-operators/representatives.json').read_text())[str(t)]]}
           for t in (0, 1234, 5430, 5432)},
        'dorm-prose': dorm_prose,
        'dorm-dummy': dorm_dummy,
        'dorm-source': dorm_source,
        'vessel-can-feasible': vessels,
        'vessel-jar-feasible': vessels,
        'vessel-can-optimize': {d for d in vessels if vessel_surface(d, 2) == vessel_minima[2]},
        'vessel-jar-optimize': {d for d in vessels if vessel_surface(d, 1) == vessel_minima[1]},
    }
    for encoding in manifest['encodings']:
        if (encoding.get('projection') or '').startswith('quantifier-tree-'):
            expected[encoding['id']] = winning_boolean_strategies(encoding['quantifier_prefix'])
        elif 'identity_counterexamples' in encoding:
            expected[encoding['id']] = boolean_identity_counterexamples(encoding['identity_counterexamples'])
        elif 'quantifier_prefix' in encoding:
            expected[encoding['id']] = {()} if quantified_boolean(encoding['quantifier_prefix']) else set()
        elif 'identity' in encoding:
            expected[encoding['id']] = {()} if boolean_identity_values()[encoding['identity']] else set()
    expected.update({'regex-' + case: words for case, words in finite_regex_languages().items()})
    expected.update({e['id']: {(coverage_minima[e['projection'].removeprefix('test-suite-')],)}
                     for e in manifest['encodings'] if (e.get('projection') or '').startswith('test-suite-')})
    expected.update({e['id']: {()} for e in manifest['encodings'] if e['id'].startswith('tomography-')})
    expected.update({e['id']: {(first, length) for first, length in consecutive_sums(int(e['id'].split('-')[-1]))
                              if '-source-' not in e['id'] or length > 1}
                     for e in manifest['encodings'] if e['id'].startswith('consecutive-')})
    expected.update({e['id']: coin_sums() for e in manifest['encodings'] if e['id'].startswith('coin-sums-')})
    expected.update({e['id']: school_expected(e['projection']) for e in manifest['encodings'] if e['id'].startswith('school-')})
    expected.update({e['id']: two_bit_additions(3 if e['id'].endswith('-three') else None)
                     for e in manifest['encodings'] if e['id'].startswith('adder-')})
    expected.update({e['id']: {bits for bits in itertools.combinations(range(1,9),2)
                               if not e['id'].endswith('-blocked') or bits != (1,8)}
                     for e in manifest['encodings'] if e['id'].startswith('popcount-')})
    mine_cases = json.loads((ROOT/'minesweeper/instances.json').read_text())['cases']
    expected.update({e['id']: mine_layouts(mine_cases[e['projection'].split('-',2)[2]]['rows'])
                     for e in manifest['encodings'] if e['id'].startswith('mines-') and e.get('workload') == 'complete-enumeration'})
    expected.update({e['id']: sorting_expected(e) for e in manifest['encodings']
                     if e['id'].startswith('sorting-') and e.get('workload') != 'sorting-probes'})
    version = subprocess.run(['java', '-jar', str(args.jar), '--version'],
                             capture_output=True, text=True, check=True, timeout=15).stdout.strip()
    jar_sha256 = hashlib.sha256(args.jar.read_bytes()).hexdigest()[:16]
    report = {'tool': version, 'jar': str(args.jar), 'jar_sha256': jar_sha256,
              'timeout_seconds': args.timeout, 'jvm_heap': JVM_HEAP, 'jvm_stack': JVM_STACK,
              'filter': args.filter,
              'timing_note': 'Diagnostic wall-clock durations for bottleneck triage, not controlled benchmarks.',
              'run_complete': False, 'checks': []}
    log_root = args.report.parent / (args.report.stem + '-logs')
    failures = []

    def save_report():
        args.report.parent.mkdir(parents=True, exist_ok=True)
        pending = args.report.with_suffix(args.report.suffix + '.partial')
        pending.write_text(json.dumps(report, indent=2) + '\n')
        pending.replace(args.report)

    save_report()

    def skip_backend(ident, encoding, backend):
        blocked = encoding.get('blocked', {}).get(backend)
        if blocked and not args.retry_blocked:
            report['checks'].append({'case': ident, 'backend': backend,
                                     'status': 'blocked-implementation', 'detail': blocked})
            return True
        limited = encoding.get('resource_limited', {}).get(backend)
        if limited and not args.retry_resource_limits:
            report['checks'].append({'case': ident, 'backend': backend,
                                     'status': 'inconclusive', 'detail': limited})
            return True
        if backend not in encoding.get('backends', backends):
            report['checks'].append({'case': ident, 'backend': backend,
                                     'status': 'unsupported',
                                     'detail': encoding.get('unsupported', {}).get(
                                         backend, 'Backend not supported for this encoding')})
            return True
        return False

    def record(ident, backend, operation):
        row = {'case': ident, 'backend': backend}
        started = time.monotonic()
        try:
            operation()
            row['status'] = 'passed'
        except subprocess.TimeoutExpired:
            row.update(status='timeout', detail='No semantic conclusion')
            failures.append(row)
        except (ValueError, KeyError, TypeError, OSError) as exc:
            row.update(status='failed', detail=str(exc))
            failures.append(row)
        row['elapsed_seconds'] = round(time.monotonic() - started, 3)
        report['checks'].append(row)
        save_report()
        print(f"{ident} / {backend}: {row['status']} ({row['elapsed_seconds']:.2f}s)", flush=True)

    with tempfile.TemporaryDirectory(prefix='clafer-book-check-') as temporary:
        for encoding in manifest['encodings']:
            ident = encoding['id']
            if not selected.search(ident):
                continue
            workload = encoding.get('workload')
            if workload in WORKLOAD_CHECKERS:
                checker = WORKLOAD_CHECKERS[workload]
                for backend in backends:
                    if skip_backend(ident, encoding, backend):
                        continue
                    def check_workload(encoding=encoding, ident=ident, backend=backend, checker=checker):
                        options = encoding.get('backend_options', {}).get(backend, [])
                        def run(path, label, cap, complete):
                            return invoke(args.jar, backend, path, args.timeout, cap,
                                          log_root/f'{ident}-{backend}-{label}.log',
                                          extra_options=options, complete=complete)
                        run.backend = backend
                        checker(encoding, ROOT, temporary, run)
                    record(ident, backend, check_workload)
                    report['checks'][-1]['workload'] = workload
                continue
            if encoding.get('workload') == 'sorting-probes':
                for backend in backends:
                    if skip_backend(ident, encoding, backend):
                        continue
                    record(ident,backend,lambda encoding=encoding,backend=backend:
                           check_sorting_probes(args.jar,backend,encoding,args.timeout,temporary,log_root))
                    report['checks'][-1]['workload'] = 'sorting-probes'
                continue
            if encoding.get('workload') == 'mine-classification':
                for backend in backends:
                    if skip_backend(ident, encoding, backend):
                        continue
                    record(ident, backend, lambda encoding=encoding, ident=ident, backend=backend:
                           check_mine_classification(args.jar, backend, encoding, args.timeout, temporary, log_root))
                    report['checks'][-1]['workload'] = 'mine-classification'
                continue
            if encoding.get('workload') == 'assertion':
                for backend in backends:
                    if skip_backend(ident, encoding, backend):
                        continue
                    record(ident, backend, lambda encoding=encoding, ident=ident:
                           check_real_assertion(args.jar, ROOT / encoding['model'], args.timeout,
                                                log_root / f'{ident}-z3.log', True))
                continue
            if ident not in expected:
                require(encoding['status'] != 'checked', 'A checked encoding has no verifier: ' + ident)
                report['checks'].append({'case': ident, 'status': 'deferred',
                                         'detail': encoding['status']})
                continue
            for backend in backends:
                if skip_backend(ident, encoding, backend):
                    continue

                def check(encoding=encoding, ident=ident, backend=backend):
                    if ident.startswith('sorting-') and 'consistency_model' in encoding:
                        check_sorting_consistency(args.jar,backend,encoding,args.timeout,log_root)
                    if encoding.get('backend_workloads', {}).get(backend) == 'golf-partition-cover':
                        check_golf_cover(args.jar, backend, encoding, expected[ident], args.timeout,
                                         temporary, log_root)
                        return
                    complete = encoding.get('workload') not in ('optimal-witness', 'witness')
                    instances = invoke(args.jar, backend, ROOT / encoding['model'], args.timeout,
                                       encoding.get('enumeration_cap', 128) if complete else 1,
                                       log_root / f'{ident}-{backend}.log',
                                       encoding.get('backend_options', {}).get(backend, []), complete=complete)
                    actual = {project(encoding['projection'], x, givens) for x in instances}
                    if complete:
                        require(actual == expected[ident], f'Solution-set mismatch for {ident}')
                    else:
                        require(len(instances) == 1 and actual <= expected[ident], f'Invalid optimal witness for {ident}')

                record(ident, backend, check)
                report['checks'][-1]['workload'] = encoding.get('backend_workloads', {}).get(
                    backend, encoding.get('workload', 'complete-enumeration'))

        # These import the actual models. An empty result must be conclusive.
        negative = {
            'sorting-presence-wrong-min': ('sorting-networks/presence-4.cfr', '[ inputs.x0 && inputs.x2 && no gate0.low ]'),
            'sorting-presence-wrong-max': ('sorting-networks/presence-4.cfr', '[ no inputs.x0 && no inputs.x2 && gate0.high ]'),
            'sorting-integers-wrong-min': ('sorting-networks/bounded-4.cfr', '[ inputs.x0 = 2 && inputs.x2 = -2 && gate0.low = 2 ]'),
            'sorting-integers-lost-duplicate': ('sorting-networks/bounded-4.cfr', '[ inputs.x0 = 1 && inputs.x1 = 1 && inputs.x2 = 1 && inputs.x3 = 1 && outputs.x3 != 1 ]'),
            'popcount-three-inputs': ('minesweeper/two-of-eight.cfr', '[ b1 && b2 && b3 ]'),
            'popcount-blocked-input': ('minesweeper/two-of-eight-blocked.cfr', '[ b1 && b8 ]'),
            'adder-wrong-carry': ('two-bit-adder/gates.cfr', '[ left.low && right.low && no carry ]'),
            'adder-wrong-overflow': ('two-bit-adder/gates.cfr', '[ left.low && left.high && right.low && right.high && result.low ]'),
            'adder-wrong-integer-overflow': ('two-bit-adder/integers.cfr', '[ left = 3 && right = 3 && result != 2 ]'),
            'school-ordinary-wrong-answer': ('school-equations/ordinary-bounded.cfr', '[ triangle = 2 ]'),
            'school-linear-wrong-answer': ('school-equations/linear-real.cfr', '[ x != 1 ]'),
            'school-linear-scaled-wrong-answer': ('school-equations/linear-scaled.cfr', '[ z != -2 ]'),
            'school-nonnegative-high-bit': ('school-equations/nonnegative-bits.cfr', '[ circle.b31 ]'),
            'school-wrapping-mismatched-high-bits': ('school-equations/unsigned-bits.cfr', '[ square.b31 && no triangle.b31 ]'),
            'school-klee-wrong-circle': ('school-equations/klee-q0-bits.cfr', '[ circle.b31 ]'),
            'school-columns-nonnegative-high-bit': ('school-equations/nonnegative-columns.cfr', '[ circle.b31 ]'),
            'school-columns-mismatched-high-bits': ('school-equations/unsigned-columns.cfr', '[ square.b31 && no triangle.b31 ]'),
            'consecutive-nonpositive': ('consecutive-sums/arithmetic-1050.cfr', '[ first = 0 ]'),
            'consecutive-source-trivial': ('consecutive-sums/source-1050.cfr', '[ terms = 1 ]'),
            'consecutive-set-gap': ('consecutive-sums/set-15.cfr',
                '[ #terms = 3 && (some t : terms | t.dref = 3) && (some t : terms | t.dref = 5) && (some t : terms | t.dref = 7) ]'),
            'coin-sums-negative-count': ('coin-sums/counts.cfr', '[ p1 < 0 ]'),
            'coin-sums-too-many-pounds': ('coin-sums/counts.cfr', '[ p100 > 2 ]'),
            'coin-sums-too-many-pound-coins': ('coin-sums/multiplicity.cfr', '[ #p100 > 2 ]'),
            'tomography-four-different-interior': ('tomography/angles-4.cfr',
                '[ '+' || '.join(('no ' if mark == '*' else '')+f'r{r}.c{c}'
                    for r, row in enumerate(json.loads((ROOT/'tomography/instance.json').read_text())['witness'][:10])
                    for c, mark in enumerate(row[:10]))+' ]'),
            'tomography-four-empty-first-row': ('tomography/angles-4.cfr',
                '[ no ('+' ++ '.join(f'r0.c{c}' for c in range(10))+') ]'),
            'tomography-three-empty-first-row': ('tomography/angles-3.cfr',
                '[ no ('+' ++ '.join(f'r0.c{c}' for c in range(10))+') ]'),
            'subset-empty': ('subset-sum/selection.cfr', '[ no selected ]'),
            'indicators-empty': ('subset-sum/indicators.cfr',
                                 '[ negativeSeven + negativeThree + negativeTwo + positiveFive + positiveEight = 0 ]'),
            'popsicles-better-than-optimum': ('popsicles/purchase.cfr', f'[ total > {optimum} ]'),
            'sudoku-duplicate': ('sudoku/book.cfr', '[ r[0].c[0] = 5 ]'),
            'calculator-wrong-sum': ('calculator/book.cfr', '[ z != 5 ]'),
            'menu-empty-order': ('menu/book.cfr', '[ a + b + c + d + e + f = 0 ]'),
            'workshop-better-than-optimum': ('workshop/production.cfr', f'[ pieces < {minimum_pieces} ]'),
            'animals-impossible-weight': ('animals/modular.cfr', '[ rabbit = 4 ]'),
            'queens-same-column': ('queens/book.cfr', '[ q[0].column = q[1].column ]'),
            'queens-same-diagonal': ('queens/book.cfr', '[ q[0].column = 0 && q[1].column = 1 ]'),
            'committees-two-hours': ('committees/book.cfr', '[ all c : Committee | c.hour <= 1 ]'),
            'reciprocals-counterexample': ('reciprocals/property.cfr', '[ (1 / x) + (1 / y) != 4 ]'),
            'fred-guilty': ('fred/book.cfr', '[ fred.verdict.guilty ]'),
            'alphametics-repeated-digit': ('alphametics/carries.cfr', '[ d = e ]'),
            'alphametics-leading-zero-refinement': ('alphametics/nonzero-leading.cfr', '[ m = 0 ]'),
            'assignment-duplicate-task': ('assignment/feasible.cfr', '[ worker0.task = worker1.task ]'),
            'assignment-better-than-optimum': ('assignment/feasible.cfr', f'[ total < {min_cost} ]'),
            'clique-better-than-optimum': ('clique/feasible.cfr', f'[ #Vertex.chosen > {len(next(iter(cliques)))} ]'),
            'backup-fewer-storages': ('backup/feasible.cfr', f'[ #Storage < {len(next(iter(backups)))} ]'),
            'regex-color-double-u': ('regular-expressions/color.cfr', '[ word = "colouur" ]'),
            'regex-bsd-wrong-case': ('regular-expressions/bsd.cfr', '[ word = "netBSD" ]'),
            'regex-steven-trailing': ('regular-expressions/steven.cfr', '[ word = "Stevenx" ]'),
            'regex-colors-two-shades': ('regular-expressions/colors.cfr', '[ shade.dark && shade.light ]'),
            'kids-unliked-fruit': ('feed-the-kids/prose.cfr', '[ erica.food = apple ]'),
            'kids-shared-fruit': ('feed-the-kids/prose.cfr', '[ erica.food = hank.food ]'),
            'nonogram-shifted-full-row': ('nonogram/book.cfr', '[ row0.r0.start = 1 ]'),
            'weighing-heavy-object': ('weighing/three.cfr', '[ objectMass = 14 ]'),
            'weighing-reused-weight': ('weighing/three.cfr', '[ w1 in left.dref && w1 in right.dref ]'),
            'weighing-gapped-design': ('weighing/signed-sums.cfr', '[ w1.mass = 2 ]'),
            'run-limited-four-a': ('run-limited/book.cfr', '[ p0.a && p1.a && p2.a && p3.a ]'),
            'run-limited-four-b': ('run-limited/book.cfr', '[ no p6.a && no p7.a && no p8.a && no p9.a ]'),
            'recurrence-wrong-suffix': ('recurrence/nonnegative.cfr', '[ x7 % 1000 != 456 ]'),
            'recurrence-zero-term': ('recurrence/nonnegative.cfr', '[ x1 = 0 || x2 = 0 ]'),
            'reverse-digits-zero-ending': ('reverse-digits/full.cfr', '[ c = 0 ]'),
            'reverse-digits-nonmultiple': ('reverse-digits/last-two.cfr', '[ a = 1 && b = 1 && c = 1 ]'),
            'vm-fewer-servers': ('vm-packing/feasible.cfr', f'[ #Server < {vm_minimum} ]'),
            'vm-storage-overload': ('vm-packing/feasible.cfr', '[ vm4.host = srv6 ]'),
            'vm-ram-overload': ('vm-packing/feasible.cfr', '[ vm1.host = srv4 ]'),
            'polite-better-penalty': ('polite-customer/transaction.cfr', f'[ cashierPenalty < {polite_min_penalty} ]'),
            'polite-fewer-notes': ('polite-customer/transaction.cfr', f'[ banknoteCount < {polite_min_notes} ]'),
            'polite-unavailable-change': ('polite-customer/transaction.cfr', '[ n3.cashCount > 0 ]'),
            'multiple-choice-no-e': ('multiple-choice/presence.cfr', '[ no answers.e ]'),
            'missing-operators-cycle': ('missing-operators/tree.cfr', '[ b1.left = b1 ]'),
            'missing-operators-wrong-leaf': ('missing-operators/tree.cfr', '[ l9.value = 8 ]'),
            'jumps-source-smaller': ('jumps/source.cfr', '[ totalSize < 16 ]'),
            'jumps-relative-smaller': ('jumps/relative.cfr', '[ totalSize < 16 ]'),
            'jumps-boundary-too-low': ('jumps/boundary.cfr', '[ probe.offset = -129 ]'),
            'jumps-boundary-too-high': ('jumps/boundary.cfr', '[ probe.offset = 128 ]'),
            'registers-conflict': ('register-allocation/allocation.cfr', '[ v5.reg = v7.reg ]'),
            'registers-wrong-argument': ('register-allocation/allocation.cfr', '[ v1.reg = r8 ]'),
            'balanced-groups-conflict': ('balanced-groups/membership.cfr',
                                       '[ some g : groups | p0 in g.members.dref && p7 in g.members.dref ]'),
            'balanced-groups-duplicate': ('balanced-groups/membership.cfr',
                                        '[ some disj g; h : groups | some (g.members.dref ** h.members.dref) ]'),
            'circuit-activation-smaller': ('circuit-tests/activation.cfr', '[ #Trial < 3 ]'),
            'circuit-observable-smaller': ('circuit-tests/observable.cfr', '[ #Trial < 3 ]'),
            'circuit-activation-missing-q': ('circuit-tests/activation.cfr', '[ no t15 ]'),
            'circuit-observable-missing-q': ('circuit-tests/observable.cfr', '[ no t15 ]'),
            'marriage-references-shared-spouse': ('stable-marriage/references.cfr', '[ abe.wife = bob.wife ]'),
            'marriage-references-alternative': ('stable-marriage/references.cfr', '[ abe.wife != ivy ]'),
            'marriage-presence-shared-spouse': ('stable-marriage/presence.cfr', '[ abe.abi && bob.abi ]'),
            'marriage-presence-alternative': ('stable-marriage/presence.cfr', '[ no abe.ivy ]'),
            'dependency-order-cycle': ('dependency-order/order.cfr', '[ t1.position < t7.position ]'),
            'dependency-order-collision': ('dependency-order/order.cfr', '[ t0.position = t1.position ]'),
            'golf-repeated-pair': ('social-golfer/2-2-3-free.cfr',
                                  '[ w[0].g[0].s[0] = w[1].g[0].s[0] && w[0].g[0].s[1] = w[1].g[0].s[1] ]'),
            'golf-repeated-player': ('social-golfer/2-2-3-free.cfr', '[ w[0].g[0].s[0] = w[0].g[1].s[0] ]'),
            'menage-adjacent-spouses': ('menage/3.cfr', '[ p0.woman = p0.man ]'),
            'menage-wrapping-spouses': ('menage/3.cfr', '[ p2.woman = p0.man ]'),
            'menage-repeated-person': ('menage/3.cfr', '[ p0.man = p1.man ]'),
            'crossword-duplicate-word': ('crossword/british.cfr', '[ h0.text = h13.text ]'),
            'crossword-outside-dictionary': ('crossword/british.cfr', '[ h0.text = "zzzz" ]'),
            'crossword-crossing-mismatch': ('crossword/british.cfr', '[ h0.text = "spur" && v1.text = "teacher" ]'),
            'crossword-ascii-duplicate-word': ('crossword/british-ascii.cfr', '[ h0.index = h13.index ]'),
            'crossword-ascii-outside-dictionary': ('crossword/british-ascii.cfr',
                                                  '[ c0_0 = 122 && c0_1 = 122 && c0_2 = 122 && c0_3 = 122 ]'),
            'crossword-ascii-crossing-mismatch': ('crossword/british-ascii.cfr',
                f'[ h0.index = {crossword_indices["spur"]} && v1.index = {crossword_indices["teacher"]} ]'),
            'keypad-compact-not-divisible-by-eleven': ('keypad/compact.cfr',
                '[ ' + ' || '.join('(' + ' + '.join(str(w) + ' * ' + corner + '.digit'
                    for w, corner in zip((1000, 100, 10, 1), order)) + ') % 11 != 0'
                    for order in (('lt', 'rt', 'br', 'bl'), ('rt', 'br', 'bl', 'lt'),
                                  ('br', 'bl', 'lt', 'rt'), ('bl', 'lt', 'rt', 'br'))) + ' ]'),
            'keypad-not-divisible-by-eleven': ('keypad/source.cfr', '[ n1 % 11 != 0 || n2 % 11 != 0 || n3 % 11 != 0 || n4 % 11 != 0 ]'),
            'dorm-prose-better-score': ('dorm/prose.cfr', f'[ totalScore > {dorm_prose_score} ]'),
            'dorm-dummy-better-score': ('dorm/dummy.cfr', f'[ totalScore > {dorm_dummy_score} ]'),
            'dorm-source-better-score': ('dorm/source.cfr', f'[ totalScore > {dorm_source_score} ]'),
            'dorm-repeated-student': ('dorm/prose.cfr', '[ r0.first = r1.first ]'),
            'vessel-can-better-surface': ('vessels/can.cfr', f'[ surface < {vessel_minima[2]} ]'),
            'vessel-jar-better-surface': ('vessels/jar.cfr', f'[ surface < {vessel_minima[1]} ]'),
            'vessel-zero-radius': ('vessels/can.cfr', '[ radius = 0 ]'),
        }
        for i, picked in enumerate(sorted(vm_front)):
            count, ram, disk = vm_objectives(vm_servers, picked)
            negative[f'vm-dominates-front-{i}'] = (
                'vm-packing/feasible.cfr',
                f'[ #Server <= {count} && totalRam <= {ram} && totalStorage <= {disk}'
                f' && (#Server < {count} || totalRam < {ram} || totalStorage < {disk}) ]')
        for name, size in coverage_minima.items():
            negative['test-suite-' + name + '-smaller'] = (
                f'test-suite/{name}.cfr', f'[ selectedCount < {size} ]')
            negative['test-suite-' + name + '-hierarchy-smaller'] = (
                f'test-suite/{name}-hierarchy.cfr', f'[ #Candidate < {size} ]')
        # Establish a witness for each minimum selection and every independently
        # computed Pareto selection, without enumerating symmetric placements.
        for picked in sorted({p for p in vm_feasible if len(p) == vm_minimum} | vm_front):
            ident = 'vm-selection-' + '-'.join(map(str, picked))
            if not selected.search(ident):
                continue
            path = Path(temporary) / (ident + '.cfr')
            flags = ' && '.join(('some ' if i in picked else 'no ') + f'srv{i}' for i in range(len(vm_servers)))
            path.write_text(f'//# OPTIONS --import="{(ROOT / "vm-packing/feasible.cfr").as_posix()}"\n[ {flags} ]\n')
            for backend in backends:
                def check(backend=backend, path=path, ident=ident, picked=picked):
                    instances = invoke(args.jar, backend, path, args.timeout, 1,
                                       log_root / f'{ident}-{backend}.log', complete=False)
                    require(len(instances) == 1 and project('vm-packing', instances[0], givens) == picked,
                            'Expected server selection lacks a valid placement')
                record(ident, backend, check)
        for ident, (source, constraint) in negative.items():
            if not selected.search(ident):
                continue
            path = Path(temporary) / (ident + '.cfr')
            # Quotes preserve source paths containing spaces.
            path.write_text(f'//# OPTIONS --import="{(ROOT / source).as_posix()}"\n{constraint}\n')
            source_encoding = next((e for e in manifest['encodings']
                                    if e['model'] == source or e.get('scenario_model') == source), {})
            source_encoding = {**source_encoding, **source_encoding.get('scenarios', {}).get(ident, {})}
            options = source_encoding.get('backend_options', {})
            for backend in backends:
                if skip_backend(ident, source_encoding, backend):
                    continue
                def check(backend=backend, path=path, ident=ident, options=options):
                    require(not invoke(args.jar, backend, path, args.timeout, 2,
                                       log_root / f'{ident}-{backend}.log', options.get(backend, [])),
                            'An impossible scenario has an instance')
                record(ident, backend, check)
        if selected.search('reciprocals-false-property') and 'z3' in backends:
            path = Path(temporary) / 'reciprocals-false-property.cfr'
            path.write_text(f'//# OPTIONS --import="{(ROOT / "reciprocals/positive.cfr").as_posix()}"\n'
                            'assert [ (1 / x) + (1 / y) = 5 ]\n')
            record('reciprocals-false-property', 'z3', lambda:
                   check_real_assertion(args.jar, path, args.timeout,
                                        log_root / 'reciprocals-false-property-z3.log', False))
        if selected.search('pour-temporal-short'):
            for backend in backends:
                if backend not in ('z3', 'alloy'):
                    report['checks'].append({'case': 'pour-temporal-short', 'backend': backend,
                                             'status': 'unsupported', 'detail': 'No temporal Choco backend'})
                    continue
                record('pour-temporal-short', backend, lambda backend=backend:
                       require(not invoke(args.jar, backend, ROOT / 'water-pouring/temporal.cfr', args.timeout, 2,
                                          log_root / f'pour-temporal-short-{backend}.log', ['--tl', '7']),
                               'A too-short trace reaches the goal'))
    require(bool(report['checks']), 'Filter selected no checks')
    report['run_complete'] = True
    save_report()
    if failures:
        raise SystemExit('Correctness checks did not all complete successfully; inspect the report.')
    print('Completed supported checks; inspect the report for blocked, inconclusive, deferred and unsupported cases.')


if __name__ == '__main__':
    main()
