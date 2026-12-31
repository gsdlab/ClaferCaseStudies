"""Check reviewed book sources from a local source tree, with Z3Py.

No source is downloaded or modified. Embedded Python 2 listings are extracted
and their print statements are adapted in memory for Python 3.
"""
import argparse
import contextlib
import ctypes
import hashlib
import io
import json
from pathlib import Path
from fractions import Fraction
import runpy
import re
import subprocess
import sys
import tempfile
import tarfile
import time
import importlib.util
import ast
from unittest.mock import patch
from harness.problems.coverage_data import coverage_candidates, coverage_clauses
from harness.native.minesweeper_native import check_smt_or_cnf, check_network, check_population_fixtures, check_brute
from harness.problems.sorting_networks import evaluate_network, sorting_probes
from harness.native.floor_ceiling_native import check_floor_native
from harness.problems.fixed_point import add_accepts, equation_accepts, classifier as fixed_classifier, probes as fixed_probes
from harness.problems.xml_digits import ranges as xml_ranges, original_result as xml_original, accepted_inputs as xml_inputs
from harness.problems.xml_smt import symbolic_flags as xml_symbolic_flags, literal_flags as xml_literal_flags
from harness.problems.de_bruijn import MAGIC as DE_BRUIJN_MAGIC, windows as de_bruijn_windows, validate_word as validate_de_bruijn
from harness.native.latin_native import check as check_latin_native
from harness.native.mols_native import check as check_mols_native
from harness.native.knuth_native import check as check_knuth_native
from harness.native.transversal_native import check as check_transversal_native
from harness.native.latin_schedule_source import check as check_schedule_source
from harness.native.c_unit_native import check as check_c_unit_native
from harness.native.base64_native import check as check_base64_native
from harness.native.unix_time_native import check as check_time_native
from harness.native.calculator_native import check as check_calculator_native
from harness.native.lzss_native import check as check_lzss_native
from harness.native.strtodx_native import check as check_strtodx_native
from harness.native.cellular_automata_native import check_gol as check_gol_native, check_ca1d as check_ca1d_native
from harness.native.gray_code_native import check as check_gray_native
from harness.native.synthesis_native import (
    check_degree_seq as check_synth_degree_native,
    check_dfa as check_synth_dfa_native,
    check_logic as check_synth_logic_native,
    check_program as check_synth_program_native,
)
from harness.native.verification_native import (
    check_boyer_moore as check_verif_bm_native,
    check_int_over as check_verif_int_over_native,
    check_kmp as check_verif_kmp_native,
    check_popcount as check_verif_popcount_native,
)
from harness.native.crc_native import (
    check_crc64_c as check_crc64_c_native,
    check_crc_cracker as check_crc_cracker_native,
)
from harness.native.symbolic_native import check_symbolic_exec as check_symbolic_exec_native
from harness.native.toy_decompiler_native import check_toy_decompiler as check_toy_decompiler_native
from harness.native.solvers_native import check_solvers_native as check_solvers_native
from harness.native.proofs_native import check_proofs_native as check_proofs_native
from harness.native.maxsat_extra_native import check_maxsat_extra_native as check_maxsat_extra_native
from harness.native.equations_extra_native import check_equations_extra_native as check_equations_extra_native
from harness.native.other_extra_native import check_other_extra_native as check_other_extra_native
import itertools

from verify import ROOT, purchases, require, subset_solutions, sudoku_solutions, validate_sudoku, validate_pour_path, validate_nonogram
from harness.problems.reference_problems import (
    COMMITTEES, animal_weights, committee_schedules, menu_orders,
    queen_boards, workshop_plans, fred_verdicts, alphametic_solutions,
    assignment_solutions, assignment_cost, minimum_backup_selections,
    quantified_boolean, boolean_identity_values, shortest_pour_paths,
    finite_regex_languages, REGEX_PATTERNS,
    fruit_assignments, nonogram_solutions,
    weighing_solutions, run_limited_words, recurrence_solutions, reversed_digit_numbers,
    feasible_vm_selections, minimum_cover,
    NOTE_VALUES, REGISTER_NOTES, WALLET_NOTES, REGISTER_PENALTIES, polite_transactions, polite_penalty,
    dorm_score, optimal_dorm_partitions, vessel_dimensions, vessel_surface, multiple_choice_answers, keypad_rectangles,
    expression_shapes, expression_shape, expression_solutions, expression_value, expression_leaves,
    JUMP_BODIES, JUMP_TARGETS, jump_layout, jump_solutions,
    validate_register_assignment, register_minimum,
    validate_balanced_groups,
    CIRCUIT_OUTPUTS, circuit_signals, minimum_circuit_suites,
    stable_matchings, topological_orders,
    validate_golf_schedule, small_golf_schedules,
    validate_menage_seating, menage_seatings,
    crossword_slots, validate_crossword,
    tomography_readings,
    COIN_VALUES, consecutive_sums, coin_sums, coin_sum_count,
    WORD_MODULUS, school_word_solutions, school_linear_solution,
    two_bit_additions,
)


SOURCES = {
    'toy-solvers': 'solvers/backtrack/SAT_backtrack.py',
    'proofs': 'proofs/XOR_swap.smt',
    'maxsat-extra': 'MaxSxT/GCD_LCM/GCD_EN.tex',
    'equations-extra': 'equations/modinv/modinv.smt',
    'other-extra': 'other/dep/dependency.py',
    'toy-decompiler': 'toy_decompiler/files/td.py',
    'symbolic-exec': 'symbolic/exec/5_LCG/Z3_solve.py',
    'crc64-c': 'CRC/KLEE/klee_CRC64.c',
    'crc-cracker': 'CRC/cracker/CRC_cracker.py',
    'verif-int-over': 'verif/int_over/1.py',
    'verif-popcount': 'verif/popcount/files/1.c',
    'verif-kmp': 'verif/KMP/files_1/kmp_cocos.c',
    'verif-boyer-moore': 'verif/boyer_moore/files/BM_cat_v1.c',
    'synth-logic': 'synth/logic/simple_and_Apollo/logic.py',
    'synth-program': 'synth/pgm/mult/mult.py',
    'synth-dfa': 'synth/DFA/1.py',
    'synth-degree-seq': 'synth/other/degree_seq/seq.py',
    'gray-code': 'gray_code/SMT/gray.py',
    'gol': 'CA/GoL/reverse1.py',
    'ca1d': 'CA/1D/1D_CA.py',
    'strtodx': 'KLEE/strtodx.c',
    'lzss': 'KLEE/klee_lzss1.c',
    'source-calculator': 'KLEE/calc.c',
    'unix-time': 'KLEE/klee_time1_fixed.c',
    'base64-decoder': 'KLEE/klee_base64.c',
    'html-color': 'KLEE/color.c',
    'c-strcmp': 'KLEE/strcmp.c',
    'latin-schedules': 'latin/practice.tex',
    **{f'transversal-mates-{case}': 'latin/MOLS_transv/MOLS.py' for case in 'abcde'},
    **{name: 'latin/MOLS_naive/MOLS2_par.py' for name in (
        *[f'knuth-mates-{case}-normalized' for case in 'abcde'],
        'knuth-mates-e-normalized-witness',
        *[f'knuth-mates-{case}-original-witness' for case in 'ace'])},
    **{name: 'latin/MOLS_naive/MOLS2_par.py' for name in (
        'mols-3', 'mols-3-normalized', 'mols-8',
        *[f'mols-{n}-{profile}' for n in (7, 8, 9, 10) for profile in ('normalized', 'witness')])},
    'latin-simple': 'latin/latin_utils.py',
    'de-bruijn': 'equations/de_bruijn_SMT/64.py',
    'xml-c': 'proofs/isXML/files/isXMLdigit.c',
    'xml-smt': 'proofs/isXML/files/1.smt',
    'xml-smt-mutation': 'proofs/isXML/files/1_bug.smt',
    'fixed-add': 'proofs/floor_ceiling_1.py',
    'fixed-equation-2': 'proofs/floor_ceiling_2.py',
    'fixed-equation-3': 'proofs/floor_ceiling_2.py',
    **{f'floor-{i}': f'proofs/floor_ceiling_{i}.py' for i in range(1, 5)},
    'sorting-4': 'proofs/sorting_network/4.py',
    'sorting-32': 'proofs/sorting_network/32.py',
    'sorting-binary-32': 'proofs/sorting_network/32.py',
    'mines-smt': 'equations/minesweeper/1_SMT/with_tests.py',
    'mines-optimized': 'equations/minesweeper/3_SMT_opt/minesweeper_Z3_with_tests.py',
    'mines-cnf': 'equations/minesweeper/2_SAT/with_tests.py',
    'mines-network': 'equations/minesweeper/5_SAT_SN/minesweeper_SAT_lib_SN.py',
    'mines-popcount': 'equations/minesweeper/2_SAT/tst1.cnf',
    **{f'mines-brute-board{i}':'equations/minesweeper/6_brute/MS.py' for i in range(1,5)},
    'adder': 'basics/SAT/adder.cnf',
    'school-linear-python': 'basics/SMT/eq1.tex',
    'school-linear-smt': 'basics/SMT/eq1.tex',
    'school-ordinary': 'basics/SMT/eq2.tex',
    'school-cbmc': 'equations/CBMC_eq/1.smt',
    'school-klee': 'equations/KLEE_eq/eq2_solver-queries.smt2',
    'subset': 'equations/subset/main_EN.tex',
    'popsicles': 'knapsack/1/popsicles.py',
    'sudoku': 'puzzles/sudoku/1/sudoku2_Z3.py',
    'calculator': 'equations/calc/1.py',
    'menu': 'equations/xkcd287/xkcd287_Z3.py',
    'workshop': 'equations/kantorovich/1.py',
    'animals': 'equations/animals/animals.smt',
    'queens': 'puzzles/8queens/8queens.cnf',
    'committees': 'color/sched1.py',
    'reciprocals': 'equations/2017_AMC_12A_Problem_2_EN.tex',
    'fred': 'puzzles/fred/fred.py',
    'multiple-choice-python': 'puzzles/MC/mc.py',
    'multiple-choice-smt': 'puzzles/MC/mc.smt2',
    'keypad': 'puzzles/keypad_EN.tex',
    'missing-operators': 'puzzles/missing_op/missing_Z3.py',
    'jumps': 'MaxSxT/assembler/main.tex',
    'registers': 'color/reg_alloc/solver.py',
    'balanced-groups': 'color/sched2.py',
    'circuit': 'MaxSxT/fault_check/1.py',
    'marriage-original': 'other/stable_marriage/stable.py',
    'marriage-enumerate': 'other/stable_marriage/stable2.py',
    'marriage-recursive': 'other/stable_marriage/stable_fixed.py',
    'dependency-order': 'other/tsort/tsort_Z3.py',
    **{f'menage-{n}': 'other/menage/menage.py' for n in (2, 3, 4, 5)},
    **{'golf-'+case: 'SGP/gen.py' for case in ('2-2-3', '2-2-3-free', '2-2-4', '5-4-5', '7-3-9')},
    **{'crossword-'+case: 'puzzles/cross/cross_Z3.py' for case in ('british', 'khachbar-1', 'khachbar-4')},
    **{f'tomography-{angles}': 'equations/tomo/solve.py' for angles in (3, 4)},
    **{f'consecutive-{target}': 'equations/cribbage/cribbage.py' for target in (15, 1050)},
    'coin-sums': 'equations/pe31/pe31.py',
    'alphametics': 'puzzles/alphametics/alpha.py',
    'assignment': 'MaxSxT/assign_problem/1.py',
    'backup': 'knapsack/backup/backup.py',
    'vm-packing': 'knapsack/VM_packing/VM_pack.py',
    'test-suite-lines': 'MaxSxT/min_test_OpenWBO/minimize_tests1.py',
    'test-suite-lines-and-entries': 'MaxSxT/min_test_OpenWBO/minimize_tests2.py',
    'polite-small-notes': 'MaxSxT/polite/polite.py',
    'polite-fewest-notes': 'MaxSxT/polite/polite2.py',
    'dorm': 'MaxSxT/pack_students/1.py',
    'vessel-can': 'MaxSxT/beer_can_optimal_size.tex',
    'vessel-jar': 'MaxSxT/beer_can_optimal_size.tex',
    'clique': 'MaxSxT/clique_openwbo/edges.txt',
    'pour': 'puzzles/pour.py',
    'kids-prose': 'puzzles/feed_the_kids/kids_Z3.py',
    'kids-smt': 'puzzles/feed_the_kids/kids_MK85.smt',
    'nonogram': 'puzzles/nonogram/nonogram_solver.py',
    'weighing': 'puzzles/1959_AHSME_Problems_19_EN.tex',
    'run-limited': 'puzzles/2015_AIME_II_Problems_12_EN.tex',
    'recurrence': 'puzzles/Mock_AIME_2_2006-2007_Problem_8_EN.tex',
    'reverse-digits-python': 'puzzles/2012_AIME_I_Problems_1_EN.tex',
    'reverse-digits-smt': 'puzzles/2012_AIME_I_Problems_1_EN.tex',
    **{'regex-' + key: 'regexp/fun/files/libfsm/' + name + '.c'
       for key, name in (('color', 'color'), ('bsd', 'BSD'), ('steven', 'steven'), ('colors', 'color2'))},
    **{'fol-' + q.lower(): 'FOL/TAOCP_7_1_1_exercise_56/Knuth' + q + '.smt'
       for q in ('AAA', 'AAE', 'AEA', 'AEE', 'EAA', 'EAE', 'EEA', 'EEE')},
    **{'fol-identity-' + case: 'FOL/TAOCP_7_1_1_exercise_9/Knuth_' + case + '.smt'
       for case in 'abc'},
}


def finite_dfa_language(data):
    """Enumerate a finite character DFA; refuse cycles or a changed edge schema."""
    states = set(range(data['statecount']))
    require(data['start'] in states and set(data['end']) <= states, 'Invalid DFA state')
    edges = {state: {} for state in states}
    for edge in data['edges']:
        src, dst, symbol = edge['src'], edge['dst'], edge['symbol']
        require(src in states and dst in states and isinstance(symbol, str)
                and len(symbol) == 1 and 0 < ord(symbol) < 128, 'Expected a literal ASCII DFA edge')
        require(symbol not in edges[src], 'Nondeterministic DFA edge')
        edges[src][symbol] = dst
    memo = {}

    def suffixes(state, visiting):
        require(state not in visiting, 'Cyclic DFA needs a different completeness argument')
        if state not in memo:
            words = {''} if state in data['end'] else set()
            for symbol, target in edges[state].items():
                words.update(symbol + tail for tail in suffixes(target, visiting | {state}))
            memo[state] = words
        return memo[state]

    return suffixes(data['start'], set())


def check_regex_native(kind, path):
    key = kind.removeprefix('regex-')
    expected = finite_regex_languages()[key]
    graph = path.with_suffix('.json')
    require(finite_dfa_language(json.loads(graph.read_text())) == expected,
            'Native DFA complete language differs')
    # The DFA supplies the complete language check. These C matcher probes also
    # cover every accepted word, truncations, insertions and character mutations.
    candidates = {'', 'x', 'darklightred', 'colouur', 'netBSD'} | expected
    for word in expected:
        candidates.update(word[:i] for i in range(len(word)))
        candidates.update(word[:i] + 'x' + word[i:] for i in range(len(word) + 1))
        candidates.update(word[:i] + char + word[i+1:] for i in range(len(word))
                          for char in ('X', '0', ' ', '\n'))
    with tempfile.TemporaryDirectory(prefix='clafer-regex-') as temporary:
        library = Path(temporary) / 'matcher.so'
        subprocess.run(['cc', '-std=c99', '-shared', '-fPIC', str(path), '-o', str(library)],
                       check=True, capture_output=True, text=True, timeout=20)
        matcher = ctypes.CDLL(str(library)).fsm_main
        matcher.argtypes = [ctypes.c_char_p]
        matcher.restype = ctypes.c_int
        for candidate in candidates:
            matches = re.fullmatch(REGEX_PATTERNS[key], candidate) is not None
            require(matches == (candidate in expected), 'Regex oracle differs')
            result = matcher(candidate.encode('ascii'))
            require(result in (-1, 1) and (result == 1) == matches, 'Native C matcher differs')
    return {'source': SOURCES[kind], 'status': 'passed',
            'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'dfa_sha256': hashlib.sha256(graph.read_bytes()).hexdigest(),
            'complete_language': sorted(expected),
            'c_matcher_probes': len(candidates),
            'adaptation': 'Unmodified C matcher compiled as a shared library; complete DFA enumeration'}


def source_result(kind, path, version, adaptation=None):
    return {'source': SOURCES[kind], 'status': 'passed', 'z3': version,
            'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'adaptation': adaptation}


def python_listing(path):
    listings = re.findall(r'\\begin\{lstlisting\}(?:\[[^\]]*\])?\s*\n(.*?)\\end\{lstlisting\}',
                          path.read_text(), re.S)
    require(listings and 'from z3 import *' in listings[0], 'Expected the first Python source listing')
    # Only the reviewed Python 2 print syntax changes; constraints and blocking stay intact.
    lines = []
    for line in listings[0].splitlines():
        match = re.fullmatch(r'(\s*)print (.*)', line)
        if match:
            indentation, expression = match.groups()
            expression = expression.rstrip()
            trailing = expression.endswith(',')
            if trailing:
                expression = expression[:-1]
            line = indentation + 'print(' + expression + (', end=" "' if trailing else '') + ')'
        lines.append(line)
    return '\n'.join(lines) + '\n'


def check_backup_output(output, storages, sizes, required):
    """Validate the original program's printed placements, including each file."""
    selections = set()
    groups = re.split(r'\* solution \(\d+ storages\):\n', output)[1:]
    for group in groups:
        picked, placements, occupied = set(), {}, {}
        disk = None
        for line in group.splitlines():
            if match := re.fullmatch(r'storage(\d+) \(total=(\d+)\):', line):
                disk, capacity = map(int, match.groups())
                require(disk not in picked and capacity == storages[disk], 'Invalid native storage')
                picked.add(disk)
                occupied[disk] = 0
            elif match := re.fullmatch(r'\s+file(\d+) \((\d+)\)', line):
                index, size = map(int, match.groups())
                require(disk is not None and index not in placements and size == sizes[index], 'Invalid native file')
                placements[index] = disk
                occupied[disk] += size
        require(set(placements) == set(range(len(sizes))), 'Native backup lost or duplicated a file')
        require(required in picked and all(occupied[i] <= storages[i] for i in picked), 'Invalid native placement')
        selections.add(tuple(sorted(picked)))
    require(selections == minimum_backup_selections(storages, sizes, required),
            'Native minimum storage selections differ')


def enumerate_native(z3, solver, variables, cap=128):
    answers = set()
    for _ in range(cap):
        status = solver.check()
        if status == z3.unsat:
            return answers
        require(status == z3.sat, 'Native enumeration is inconclusive')
        model = solver.model()
        values = [model.eval(v, model_completion=True) for v in variables]
        answers.add(tuple(z3.is_true(v) if z3.is_bool(v) else v.as_long() for v in values))
        solver.add(z3.Or([v != value for v, value in zip(variables, values)]))
    raise ValueError('Native enumeration cap reached')


def check_vm_output(output, servers, vms):
    selections = set()
    for group in re.split(r'\* solution \(\d+ servers\):\n', output)[1:]:
        picked, placed = set(), {}
        for line in group.splitlines():
            match = re.fullmatch(r'srv(\d+) \(total=(\d+)/(\d+)\): (.*?)allocated on srv=(\d+)/(\d+) free on srv=(\d+)/(\d+)\s*', line)
            if not match:
                continue
            i = int(match[1])
            require(i not in picked and 0 <= i < len(servers), 'Invalid native server')
            require(tuple(map(int, match.group(2, 3))) == servers[i], 'Native server capacity changed')
            picked.add(i)
            load = [0, 0]
            for vm in re.finditer(r'VM(\d+) \((\d+)/(\d+)\)', match[4]):
                j = int(vm[1])
                require(j not in placed and 0 <= j < len(vms), 'Invalid native VM')
                require(tuple(map(int, vm.group(2, 3))) == vms[j], 'Native VM demand changed')
                placed[j] = i
                for d in range(2):
                    load[d] += vms[j][d]
            require(tuple(load) == tuple(map(int, match.group(5, 6)))
                    and all(a <= b for a, b in zip(load, servers[i])), 'Native server overloaded')
            require(tuple(b-a for a, b in zip(load, servers[i])) == tuple(map(int, match.group(7, 8))),
                    'Native unused resources changed')
        require(set(placed) == set(range(len(vms))), 'Native packing lost or duplicated a VM')
        selections.add(tuple(sorted(picked)))
    feasible = feasible_vm_selections(servers, vms)
    minimum = min(map(len, feasible))
    require(selections == {p for p in feasible if len(p) == minimum}, 'Native minimum server selections differ')


def check_coverage_generator(kind, path):
    source = json.loads((ROOT / 'test-suite/source-instance.json').read_text())
    full = json.loads((ROOT / 'test-suite/instance.json').read_text())
    originals = {test: (group['entry'], set(full['profiles'][group['profile']]))
                 for group in full['groups'] for test in group['tests']}
    seen = set()
    active = {}

    def archive_walk(directory):
        require(directory == 'gcovs', 'Native input directory changed')
        with tarfile.open(path.parent / 'gcovs.tar.xz', mode='r|xz') as archive:
            for member in archive:
                if not member.isfile():
                    continue
                require(re.fullmatch(r'gcovs/\d+\.\d+', member.name), 'Unexpected archive member')
                name = member.name.split('/')[1]
                test, entry = map(int, name.split('.'))
                text = archive.extractfile(member).read().decode()
                all_lines = set()
                for row in text.splitlines():
                    if not row.rstrip():
                        break
                    fields = row.split(':', 2)
                    if len(fields) == 3 and fields[0].strip().isdigit():
                        require(int(fields[0]) > 0, 'Review zero-count native coverage')
                        all_lines.add(int(fields[1]))
                require(test not in seen and originals[test] == (entry, all_lines),
                        'Recorded full coverage differs from archive')
                seen.add(test)
                active.update(name=member.name, text=text)
                yield directory, [], [name]

    def archive_open(name, mode):
        require(name == active['name'] and mode == 'r', 'Unexpected native file access')
        return io.StringIO(active['text'])

    # Execute the complete original generator. Only its filesystem interface is
    # redirected to unchanged archive members, avoiding a 1.6 GB extraction.
    code = compile(path.read_text(), str(path), 'exec')
    captured = io.StringIO()
    namespace = {'__name__': '__main__'}
    with patch('os.walk', archive_walk), patch('builtins.open', archive_open), contextlib.redirect_stdout(captured):
        exec(code, namespace)
    require(seen == set(originals), 'Archive lost recorded tests')
    include_entries = kind.endswith('and-entries')
    candidates = coverage_candidates(source, include_entries)
    clauses = coverage_clauses(candidates)
    expected = {key: {test for i in indices for test in candidates[i][0]}
                for key, indices in clauses.items()}
    actual = {('line', key): set(tests) for key, tests in namespace['lines'].items()}
    if include_entries:
        actual.update({('entry', key): set(tests) for key, tests in namespace['tbl_entries'].items()})
    require(actual == expected, 'Native coverage clauses differ')
    output = captured.getvalue().splitlines()
    header = output[0].split()
    require(header[:2] == ['p', 'wcnf'] and int(header[2]) == max(originals), 'Native WCNF header changed')
    hard, soft = [], []
    for row in output[1:]:
        if row.startswith('c'):
            continue
        weight, *literals = map(int, row.split())
        require(literals.pop() == 0, 'Invalid native clause terminator')
        (hard if weight == int(header[4]) else soft).append((weight, tuple(literals)))
    require({frozenset(clause) for _, clause in hard} == {frozenset(c) for c in expected.values()},
            'Generated hard clauses differ')
    require(soft == [(1, (-test,)) for test in range(1, max(originals)+1)], 'Generated test costs differ')
    require(int(header[3]) == len(hard) + len(soft) - 1, 'Review source WCNF clause-count discrepancy')
    picked = minimum_cover(clauses.values())
    chosen_tests = {candidates[i][0][0] for i in picked}
    require(all(chosen_tests & set(clause) for _, clause in hard), 'Native clauses reject optimal witness')
    return {'source': SOURCES[kind], 'status': 'passed',
            'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'archive_sha256': hashlib.sha256((path.parent / 'gcovs.tar.xz').read_bytes()).hexdigest(),
            'minimum_tests': len(picked),
            'adaptation': 'Original generator executed with filesystem reads redirected to unchanged archive members',
            'limitation': 'Open-WBO executable not run; hard clauses and unit costs checked against independent exact covering search',
            'source_discrepancies': ['Parser omits line numbers not preceded by exactly two spaces',
                                     'WCNF header declares one fewer clause than emitted']}


def read_dimacs(z3, path):
    header = None
    literals = []
    for line in path.read_text().splitlines():
        if not line or line.startswith('c'):
            continue
        if line.startswith('p '):
            parts = line.split()
            require(parts[:2] == ['p', 'cnf'] and header is None, 'Invalid DIMACS header')
            header = tuple(map(int, parts[2:]))
        else:
            literals.extend(map(int, line.split()))
    require(header is not None and len(header) == 2 and header[0] == 64,
            'Expected the book\'s 64 board variables')
    variables = [z3.Bool(f'cell_{i}') for i in range(1, 65)]
    clauses, current = [], []
    for literal in literals:
        if literal == 0:
            clauses.append(z3.Or(current))
            current = []
        else:
            require(1 <= abs(literal) <= 64, 'Unexpected DIMACS variable')
            variable = variables[abs(literal) - 1]
            current.append(variable if literal > 0 else z3.Not(variable))
    require(not current and len(clauses) == header[1], 'Truncated DIMACS input')
    solver = z3.Solver()
    solver.add(clauses)
    return solver, variables


def check_dorm_native(z3, path):
    data = json.loads((ROOT / 'dorm/instance.json').read_text())
    libraries = path.parents[2] / 'libs'

    def load_module(name):
        spec = importlib.util.spec_from_file_location(name, libraries / (name + '.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    helper = load_module('my_utils')
    namespace = {'__name__': '__main__'}
    with patch.dict(sys.modules, {'my_utils': helper}):
        library = load_module('SAT_lib')
    library.USE_IPAMIR = False

    def solve(sat):
        variables = {i: z3.Bool(f'native_{i}') for i in range(1, sat.last_var + 1)}

        def literal(i):
            return variables[i] if i > 0 else z3.Not(variables[-i])

        hard, rewards = [], []
        for row in sat.CNF_clauses.values():
            weight, *clause = row
            if clause and clause[-1] == 0:
                clause.pop()
            expression = z3.Or([literal(i) for i in clause])
            if weight == sat.HARD_CLAUSE:
                hard.append(expression)
            else:
                require(weight == 1, 'Native dorm weights changed')
                rewards.append(z3.If(expression, weight, 0))
        require(len(rewards) == 120, 'Native dorm objective changed')
        numbers = [z3.Sum([z3.If(variables[bit], 1 << (len(bits)-i-1), 0)
                           for i, bit in enumerate(bits)]) for bits in namespace['students_positions']]
        # Seat and room permutations preserve the objective and all assignments.
        # Choose the same canonical representatives as the Clafer models.
        symmetry = [comparison for i in range(0, 15, 3)
                    for comparison in (numbers[i] < numbers[i+1], numbers[i+1] < numbers[i+2])]
        symmetry += [numbers[i] < numbers[i+3] for i in range(0, 12, 3)]
        objective = z3.Sum(rewards)
        optimizer = z3.Optimize()
        optimizer.set(timeout=45000)
        optimizer.add(*hard, *symmetry)
        optimizer.maximize(objective)
        require(optimizer.check() == z3.sat, 'Native CNF optimization is inconclusive')
        model = optimizer.model()
        sat.solution = {i: z3.is_true(model.eval(v, model_completion=True)) for i, v in variables.items()}
        sat.study_hard, sat.study_symmetry = hard, symmetry
        sat.study_numbers, sat.study_objective = numbers, objective
        sat.study_score = model.eval(objective).as_long()
        return True

    captured = io.StringIO()
    with patch.dict(sys.modules, {'SAT_lib': library}), patch.object(library.SAT_lib, 'solve', solve), contextlib.redirect_stdout(captured):
        exec(compile(path.read_text(), str(path), 'exec'), namespace)
    require(namespace['interests'] == data['interests'], 'Native dorm preferences changed')
    # create_MUX interprets selectors least-significant-bit first; the original
    # printer and n_to_BV use most-significant-bit first. Preserve this mismatch.
    effective = tuple(data['interests'][int(f'{i:04b}'[::-1], 2)] for i in range(16))
    optimum, expected = optimal_dorm_partitions(effective, 1)
    sat = namespace['s']
    require(sat.study_score == optimum, 'Native dorm optimum differs')
    decoded = [library.BV_to_number(sat.get_BV_from_solution(bits)) for bits in namespace['students_positions']]
    rooms = [decoded[i:i+3] for i in range(0, 15, 3)]
    require(namespace['total_in_all_groups'] == dorm_score(data['interests'], rooms),
            'Native printed direct score differs')
    require(dorm_score(effective, rooms) == optimum, 'Native effective score differs')
    for position, student in enumerate(decoded):
        bits = namespace['interests_of_student_in_position'][position]
        require(library.BV_to_number(sat.get_BV_from_solution(bits)) == effective[student],
                'Native multiplexer preference lookup changed')
    solver = z3.Solver()
    solver.set(timeout=45000)
    solver.add(*sat.study_hard, *sat.study_symmetry, sat.study_objective == optimum)
    placements = enumerate_native(z3, solver, sat.study_numbers)
    require(all(set(p) == set(range(16)) for p in placements), 'Native permutation changed')
    actual = {tuple(tuple(p[i:i+3]) for i in range(0, 15, 3)) for p in placements}
    require(actual == expected, 'Native canonical dorm partitions differ')
    published = path.parent / 'res.txt'
    published_rooms = tuple(tuple(map(int, line.split()[1:])) for line in published.read_text().splitlines()
                            if line.startswith('students:'))
    require(len(published_rooms) == 5 and len({s for room in published_rooms for s in room}) == 15,
            'Published dorm placement is invalid')
    published_score = dorm_score(data['interests'], published_rooms)
    require(f'* total in all groups= {published_score}' in published.read_text(), 'Published score is inconsistent')
    published_native_score = dorm_score(effective, published_rooms)
    require(published_native_score == optimum and
            tuple(sorted(tuple(sorted(room)) for room in published_rooms)) in actual,
            'Published placement is not a native optimum')
    result = source_result('dorm', path, z3.get_version_string(),
                           'Original program and SAT helper generate unchanged weighted clauses; disable IPAMIR, solve clauses with Z3, and break only seat/room permutation symmetry')
    result.update(native_optimum=optimum, complete_canonical_partitions=len(actual),
                  published_result_score=published_score,
                  published_native_objective=published_native_score,
                  semantic_discrepancy='The native multiplexer reverses the four selector bits relative to the printed student IDs; the result printer scores direct preferences instead of the optimized preferences',
                  helper_sha256={name: hashlib.sha256((libraries / name).read_bytes()).hexdigest()
                                 for name in ('SAT_lib.py', 'my_utils.py')},
                  limitation='Open-WBO and the default IPAMIR library were not executed')
    return result


def parse_arithmetic_expression(text):
    """Read the published arithmetic examples without executing their text."""
    def read(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in (ast.Add, ast.Sub, ast.Mult):
            return ({ast.Add: '+', ast.Sub: '-', ast.Mult: '*'}[type(node.op)], read(node.left), read(node.right))
        raise ValueError('Unexpected published arithmetic expression')
    return read(ast.parse(text, mode='eval').body)


def parse_operator_profile(text):
    tokens = re.findall(r'op\d+|\d+|[()]', text)
    require(''.join(tokens) == re.sub(r'\s+', '', text), 'Unexpected native operator syntax')
    position = 0

    def read():
        nonlocal position
        token = tokens[position]
        position += 1
        if token.isdigit():
            return int(token)
        require(token == '(', 'Expected an operator subtree')
        left = read()
        operation = tokens[position]
        position += 1
        require(operation.startswith('op'), 'Missing native operator binding')
        right = read()
        require(tokens[position] == ')', 'Unclosed operator subtree')
        position += 1
        return int(operation[2:]), left, right

    profile = read()
    require(position == len(tokens), 'Unconsumed operator syntax')
    return profile


def operator_bindings(tree, profile):
    """Return source variable choices, or None when distinct nodes need different choices."""
    bindings = {}

    def visit(t, p):
        if type(t) is int or type(p) is int:
            return t == p
        index, left, right = p
        if index in bindings and bindings[index] != t[0]:
            return False
        bindings[index] = t[0]
        return visit(t[1], left) and visit(t[2], right)

    return bindings if visit(tree, profile) else None


def check_missing_operators(z3, path):
    source = path.read_text()
    marker = 'for tree in enum_ordered(input_values):'
    require(source.count(marker) == 1, 'Native outer loop changed')
    namespace = {'__name__': '__main__'}
    exec(compile(source.split(marker)[0], str(path), 'exec'), namespace)
    require(namespace['CONST'] == 1234 and namespace['TOTAL'] == 9, 'Native expression instance changed')
    profiles, native = {}, {}
    alias_shapes = 0
    for expression, text in namespace['enum_ordered'](namespace['input_values']):
        profile = parse_operator_profile(text)
        shape = expression_shape(profile)
        require(shape not in profiles and expression_leaves(profile) == tuple(range(1, 10)), 'Native tree shapes changed')
        indices = list(map(int, re.findall(r'op(\d+)', text)))
        require(len(indices) == 8 and all(0 <= i < 8 for i in indices), 'Native operator indices changed')
        alias_shapes += len(set(indices)) != 8
        profiles[shape], native[shape] = profile, expression
        # Exactly the state reset in the original outer loop. Existing generated
        # subtrees retain their old variable indices when the generator resumes.
        namespace['n'] = -1
    require(set(profiles) == set(expression_shapes()), 'Native parenthesization family is incomplete')
    targets = {}
    for target, filename in ((0, 'Z3_0'), (1234, '1234'), (5430, 'Z3_5430'), (5432, 'Z3_5432')):
        intended = expression_solutions(target)
        allowed = {tree for tree in intended if operator_bindings(tree, profiles[expression_shape(tree)]) is not None}
        actual, actual_shapes = set(), set()
        for line in (path.parent / filename).read_text().splitlines():
            if not line.strip():
                continue
            text, claimed = line.rsplit(' = ', 1)
            tree = parse_arithmetic_expression(text)
            require(int(claimed) == target and expression_value(tree) == target and tree in allowed,
                    'Published expression is not a literal-source solution')
            shape = expression_shape(tree)
            require(shape not in actual_shapes, 'Published source repeats a tree shape')
            actual.add(tree)
            actual_shapes.add(shape)
            bindings = operator_bindings(tree, profiles[shape])
            substitutions = [(namespace['ops'][i], z3.IntVal({'+': 0, '-': 1, '*': 2}[op])) for i, op in bindings.items()]
            value = z3.simplify(z3.substitute(native[shape], *substitutions))
            require(z3.is_int_value(value) and value.as_long() == target, 'Native symbolic operator semantics differ')
        require(actual_shapes == {expression_shape(t) for t in allowed}, 'Published source omits a satisfiable literal-source shape')
        targets[target] = {'intended_assignments': len(intended), 'intended_shapes': len({expression_shape(t) for t in intended}),
                           'literal_assignments': len(allowed), 'literal_shapes': len(actual_shapes), 'published_examples': len(actual)}
    # Also run the complete original default search, without changing its solver
    # or constraints. Its output picks one assignment per satisfiable shape.
    execution = 'completed'
    try:
        process = subprocess.run([sys.executable, str(path)], text=True, capture_output=True, check=True, timeout=45)
        trees = [parse_arithmetic_expression(line.rsplit(' = ', 1)[0]) for line in process.stdout.splitlines() if line.strip()]
        require(len(trees) == targets[1234]['literal_shapes'], 'Native default search changed its shape coverage')
        require(len({expression_shape(t) for t in trees}) == len(trees)
                and all(expression_value(t) == 1234 and operator_bindings(t, profiles[expression_shape(t)]) is not None for t in trees),
                'Native default search returned an invalid expression')
    except subprocess.TimeoutExpired:
        execution = 'timeout; generator and published-output checks completed, but the full solver loop is inconclusive'
    result = source_result('missing-operators', path, z3.get_version_string(),
                           'Audit unchanged generator expressions and original index reset; validate published witnesses and compare the full intended grammar with the aliased source grammar')
    result.update(tree_shapes=len(profiles), shapes_with_aliased_operators=alias_shapes, targets=targets,
                  original_default_search=execution,
                  semantic_discrepancy='Resetting n while retaining generated subtrees reuses operator variables at distinct nodes; all four intended 5432 expressions require conflicting choices for a shared variable')
    return result


def smt_expressions(text):
    """Parse the reviewed numeric SMT listings, which contain no quoted strings."""
    tokens = re.findall(r'\(|\)|[^\s()]+', re.sub(r';[^\n]*', '', text))
    stack, forms = [], []
    for token in tokens:
        if token == '(':
            stack.append([])
        elif token == ')':
            require(bool(stack), 'Unmatched SMT closing parenthesis')
            item = stack.pop()
            (stack[-1] if stack else forms).append(item)
        else:
            (stack[-1] if stack else forms).append(token)
    require(not stack, 'Unclosed SMT expression')
    return forms


def render_smt(expression):
    return '(' + ' '.join(map(render_smt, expression)) + ')' if isinstance(expression, list) else expression


def vessel_native_assertions(z3, path, jar):
    listings = re.findall(r'\\begin\{lstlisting\}(?:\[[^\]]*\])?\s*\n(.*?)\\end\{lstlisting\}', path.read_text(), re.S)
    forms = smt_expressions(listings[0])
    objective_name = 'SurfaceOfJar' if jar else 'SurfaceOfCylinder'
    if jar:
        forms = [f for f in forms if 'SurfaceOfCylinder' not in render_smt(f)]
        fragment = next(text for text in listings if '(declare-fun SurfaceOfJar' in text)
        forms += [f for f in smt_expressions(fragment) if f != '...']
    require(['minimize', objective_name] in forms, 'Native vessel objective changed')
    assertions = [f for f in forms if isinstance(f, list) and f[0] in ('declare-fun', 'assert')]
    guards = []

    def visit(expression):
        if not isinstance(expression, list) or not expression:
            return
        if expression[0] == 'bvmul_no_overflow':
            require(len(expression) == 3, 'Review changed multiplication arity')
            a, b = map(render_smt, expression[1:])
            guards.append(f'(assert (= ((_ extract 31 16) (bvmul ((_ zero_extend 16) {a}) ((_ zero_extend 16) {b}))) (_ bv0 16)))')
        for child in expression:
            visit(child)

    for expression in assertions:
        visit(expression)
    require(len(guards) == (6 if jar else 7), 'Native overflow-guard occurrences changed')
    definition = '(define-fun bvmul_no_overflow ((a (_ BitVec 16)) (b (_ BitVec 16))) (_ BitVec 16) (bvmul a b))\n'
    return z3.parse_smt2_string(definition + '\n'.join(map(render_smt, assertions)) + '\n' + '\n'.join(guards))


def check_tomography_native(z3, kind, path):
    angles = int(kind.split('-')[1])
    data = json.loads((ROOT/'tomography/instance.json').read_text())
    case = data['cases'][str(angles)]
    generator = {}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile((path.parent/'gen.py').read_text(), str(path.parent/'gen.py'), 'exec'), generator)
    require(generator['pic'] == data['witness'], 'Native tomography image changed')
    # The three-angle solver mentioned in the book is absent from this source
    # directory. Its printed vectors are available; substitute only those inputs.
    printed = [ast.literal_eval(line.strip().rstrip(','))
               for line in (path.parent/'main_EN.tex').read_text().splitlines()
               if re.fullmatch(r'\s*\[[0-9, ]+\]\s*,?\s*', line)]
    require(printed[-3:] == data['cases']['3']['vectors'], 'Printed three-angle inputs changed')
    code = path.read_text()
    require(code.count('print (s.check())') == 1, 'Native tomography solver boundary changed')
    tree = ast.parse(code.split('print (s.check())')[0])
    declaration = next(node for node in tree.body if isinstance(node, ast.Assign)
                       and any(isinstance(target, ast.Name) and target.id == 'vectors' for target in node.targets))
    require(ast.literal_eval(declaration.value) == data['cases']['4']['vectors'],
            'Native four-angle inputs changed')
    if angles == 3:
        declaration.value = ast.parse(repr(case['vectors']), mode='eval').body
        ast.fix_missing_locations(tree)
    ns = {}
    exec(compile(tree, str(path), 'exec'), ns)
    require(ns['ANGLES'] == angles, 'Native tomography angle count changed')
    labels = [[r*11+c+1 for c in range(11)] for r in range(11)]
    rays = []
    for a in range(angles):
        theta = a*(ns['math'].pi/angles)
        rays.append([[i-1 for i in row if i] for row in ns['rotate'](labels, theta)])
        require([row.count('*') for row in generator['rotate'](generator['pic'], theta)] == case['vectors'][a],
                'Native generator and detector inputs disagree')
    require(rays == case['rays'], 'Recorded detector pixel mapping differs from native rotation')
    require({i for angle in rays for row in angle for i in row} == {r*11+c for r in range(10) for c in range(10)},
            'Native observed pixel domain changed')
    solver, cells = ns['s'], ns['cells']
    solver.set(timeout=45000)
    require(solver.check() == z3.sat, 'Native tomography synthesis is inconclusive')

    def decoded():
        result = solver.model()
        return [''.join('*' if result.eval(cell, model_completion=True).as_long() else ' ' for cell in row)
                for row in cells]

    require(tomography_readings(decoded(), angles) == case['vectors'], 'Native image fails independent detector evaluation')
    for border in (False, True):
        rows = list(data['witness'])
        if border:
            rows[-1] = rows[-1][:-1]+'*'
        solver.push()
        solver.add(*[cells[r][c] == int(mark == '*') for r, row in enumerate(rows) for c, mark in enumerate(row)])
        require(solver.check() == z3.sat, 'Native supplied image or ignored-border witness rejected')
        solver.pop()
    solver.push()
    solver.add(z3.Or([cells[r][c] != int(data['witness'][r][c] == '*')
                      for r in range(10) for c in range(10)]))
    require(solver.check() == (z3.unsat if angles == 4 else z3.sat),
            'Native observed-interior uniqueness differs')
    if angles == 3:
        require(tomography_readings(decoded(), angles) == case['vectors'], 'Native alternative image is invalid')
    solver.pop()
    result = source_result(kind, path, z3.get_version_string(),
        'Execute the original constraint-building prefix; ' +
        ('replace only vectors with the three inputs printed in the book.' if angles == 3 else 'retain all inputs.'))
    result.update(ignored_pixels=21, observed_interior_unique=angles == 4,
                  limitation='The source rotation ignores the final row and column; no full-image uniqueness or complete enumeration claim.')
    return result


def worker(kind, path):
    if kind == 'base64-decoder':
        return check_base64_native(path)
    if kind == 'unix-time':
        return check_time_native(path)
    if kind == 'source-calculator':
        return check_calculator_native(path)
    if kind == 'lzss':
        return check_lzss_native(path)
    if kind == 'strtodx':
        return check_strtodx_native(path)
    if kind == 'gol':
        return check_gol_native(path)
    if kind == 'ca1d':
        return check_ca1d_native(path)
    if kind == 'gray-code':
        return check_gray_native(path)
    if kind == 'toy-solvers':
        return check_solvers_native(path)
    if kind == 'proofs':
        return check_proofs_native(path)
    if kind == 'maxsat-extra':
        return check_maxsat_extra_native(path)
    if kind == 'equations-extra':
        return check_equations_extra_native(path)
    if kind == 'other-extra':
        return check_other_extra_native(path)
    if kind == 'toy-decompiler':
        return check_toy_decompiler_native(path)
    if kind == 'symbolic-exec':
        return check_symbolic_exec_native(path)
    if kind == 'crc64-c':
        return check_crc64_c_native(path)
    if kind == 'crc-cracker':
        return check_crc_cracker_native(path)
    if kind == 'verif-int-over':
        return check_verif_int_over_native(path)
    if kind == 'verif-popcount':
        return check_verif_popcount_native(path)
    if kind == 'verif-kmp':
        return check_verif_kmp_native(path)
    if kind == 'verif-boyer-moore':
        return check_verif_bm_native(path)
    if kind == 'synth-logic':
        return check_synth_logic_native(path)
    if kind == 'synth-program':
        return check_synth_program_native(path)
    if kind == 'synth-dfa':
        return check_synth_dfa_native(path)
    if kind == 'synth-degree-seq':
        return check_synth_degree_native(path)
    if kind in ('html-color', 'c-strcmp'):
        return check_c_unit_native(kind, path)
    if kind == 'latin-schedules':
        return check_schedule_source(path)
    if kind.startswith('regex-'):
        return check_regex_native(kind, path)
    if kind.startswith('test-suite-'):
        return check_coverage_generator(kind, path)
    import z3

    if kind.startswith('transversal-mates-'):
        return check_transversal_native(z3, kind, path)

    if kind.startswith('knuth-mates-'):
        return check_knuth_native(z3, kind, path)

    if kind.startswith('mols-'):
        return check_mols_native(z3, kind, path)

    if kind == 'latin-simple':
        return check_latin_native(z3, path)

    if kind == 'de-bruijn':
        with contextlib.redirect_stdout(io.StringIO()):
            ns = runpy.run_path(str(path))
        value, solver, chunks = ns['out'], ns['s'], ns['tmp']
        require(value.size() == 64 and len(chunks) == 64, 'Native de Bruijn dimensions changed')
        require(solver.check() == z3.sat, 'Native de Bruijn source is not SAT')
        witness = solver.model().eval(value).as_long()
        validate_de_bruijn(witness)
        require(tuple(solver.model().eval(chunk).as_long() for chunk in chunks) == de_bruijn_windows(witness),
                'Native de Bruijn windows differ from integer shifts')
        # The source uses signed shifts. Its explicit sign-bit constraint makes
        # the truncated high windows equal zero-extended bit extractions.
        guard = z3.Extract(63, 63, value) == 0
        extracted = [z3.ZeroExt(64-min(6, 64-i), z3.Extract(min(i+5, 63), i, value)) for i in range(64)]
        check = z3.Solver()
        check.add(guard, z3.Or(*[a != b for a, b in zip(chunks, extracted)]))
        require(check.check() == z3.unsat, 'Native signed shifts differ under the source sign-bit guard')
        check = z3.Solver()
        check.add(z3.Xor(z3.And(*solver.assertions()), z3.And(guard, z3.Distinct(*extracted))))
        require(check.check() == z3.unsat, 'Native source has additional or missing constraints')
        solver.push()
        solver.add(value == DE_BRUIJN_MAGIC)
        require(solver.check() == z3.sat, 'The printed 64-bit witness is rejected by its source')
        solver.pop()
        c_path = path.with_name('64.c')
        require(int(re.search(r'#define\s+MAGIC\s+(0x[0-9a-fA-F]+)', c_path.read_text()).group(1), 16)
                == DE_BRUIJN_MAGIC, 'The native C magic constant changed')
        with tempfile.TemporaryDirectory(prefix='clafer-de-bruijn-native-') as temporary:
            binary = Path(temporary)/'check'
            subprocess.run(['cc', '-std=c11', '-O2', str(c_path), '-o', str(binary)],
                           check=True, capture_output=True, text=True)
            output = subprocess.run([str(binary)], check=True, capture_output=True, text=True).stdout
        require(len(output.splitlines()) == 64, 'The original C single-bit checks changed')
        return {'case': kind, 'status': 'passed', 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                'witness': hex(witness), 'sign_guard_window_equivalence': 'unsat',
                'source_relation_equivalence': 'unsat', 'published_witness': hex(DE_BRUIJN_MAGIC),
                'original_c_self_checks': 'passed',
                'limits': 'One synthesized witness and full relation equivalence; no complete solution enumeration or MK85 execution.'}

    if kind == 'xml-c':
        require(ctypes.sizeof(ctypes.c_uint) == 4, 'Native XML profile requires a 32-bit unsigned int')
        captured = []
        with tempfile.TemporaryDirectory(prefix='clafer-xml-native-') as temporary:
            libraries = {}
            for name in ('isXMLdigit.c', 'isXMLdigit_2.c', 'isXMLdigit_bug.c'):
                source = path.parent/name
                code = re.sub(r'/\*.*?\*/|//[^\n]*', '', source.read_text(), flags=re.S)
                original, optimized = code.split('bool isXMLDigit_optimized', 1)
                actual_ranges = [(int(a, 16), int(b, 16)) for a, b in re.findall(
                    r'c\s*>=\s*(0x[\da-fA-F]+)\s*&&\s*c\s*<=\s*(0x[\da-fA-F]+)', original)]
                optimized_ranges = [(int(a, 16), int(b, 16)) for a, b in re.findall(
                    r'if\s*\(\s*c\s*<\s*(0x[\da-fA-F]+)\s*\)\s*return false;\s*if\s*\(\s*c\s*<=\s*(0x[\da-fA-F]+)\s*\)\s*return true;', optimized)]
                require(actual_ranges == xml_ranges(name == 'isXMLdigit_bug.c')
                        and optimized_ranges == xml_ranges(), 'Published XML ranges differ from retained data')
                library = Path(temporary)/(source.stem+'.so')
                subprocess.run(['gcc', '-shared', '-fPIC', '-O2', '-include', 'stdbool.h', str(source), '-o', str(library)],
                               check=True, capture_output=True, text=True, timeout=30)
                lib = ctypes.CDLL(str(library))
                for function in ('isXMLDigit', 'isXMLDigit_optimized'):
                    method = getattr(lib, function)
                    method.argtypes = [ctypes.c_uint]
                    method.restype = ctypes.c_bool
                libraries[name] = lib
                captured.append({'name': name, 'sha256': hashlib.sha256(source.read_bytes()).hexdigest()})
            observed_mutants = set()
            probes = list(range(65536))+[65536, 0x10ffff, 0x7fffffff, 0x80000000, 0xffffffff]
            for value in probes:
                for name, lib in libraries.items():
                    require(lib.isXMLDigit(value) == xml_original(value, name == 'isXMLdigit_bug.c')
                            and lib.isXMLDigit_optimized(value) == xml_original(value), 'Compiled XML result differs')
                bug = libraries['isXMLdigit_bug.c']
                if bug.isXMLDigit(value) != bug.isXMLDigit_optimized(value):
                    observed_mutants.add(value)
            require(observed_mutants == xml_inputs() ^ xml_inputs(True), 'Compiled XML mutation inputs differ')
        result = source_result(kind, path, z3.get_version_string(),
            'Compile the original, annotated and mutated C programs; preserve their conditions and compare every 16-bit input plus selected larger unsigned-32-bit inputs. This is not a full 32-bit enumeration.')
        result.update(unsigned_int_bits=32, companion_sources=captured,
                      accepted_inputs=len(xml_inputs()), mutation_inputs=sorted(observed_mutants))
        return result

    if kind.startswith('xml-smt'):
        forms = [form for form in smt_expressions(path.read_text())
                 if isinstance(form, list) and form[0] in ('declare-fun', 'assert')]
        require(forms[-1][0] == 'assert' and forms[-1][1][0] == 'or', 'XML source query structure changed')
        original = z3.Solver()
        original.set(timeout=15000)
        original.add(z3.parse_smt2_string('\n'.join(map(render_smt, forms))))
        scalar = z3.BitVec('f1_c', 16)
        expected = {(3792,)} if kind.endswith('mutation') else set()
        require(enumerate_native(z3, original, [scalar], cap=2) == expected, 'Original SMT XML counterexamples differ')
        base_assertions = z3.parse_smt2_string('\n'.join(map(render_smt, forms[:-1])))
        expressions = xml_symbolic_flags(z3, scalar, kind.endswith('mutation'))
        declared_flags = {form[1] for form in forms if form[0] == 'declare-fun' and form[3] == 'Bool'}
        require(declared_flags == expressions.keys(), 'Source Boolean point declarations differ')
        substitutions = [(z3.Bool(name), expression) for name, expression in expressions.items()]
        substitutions.append((z3.BitVec('f2_c', 16), scalar))
        totality = z3.Solver()
        totality.set(timeout=15000)
        totality.add(z3.Not(z3.substitute(z3.And(*base_assertions), *substitutions)))
        require(totality.check() == z3.unsat, 'Literal reference does not satisfy the original base for every input')
        uniqueness = z3.Solver()
        uniqueness.set(timeout=15000)
        uniqueness.add(base_assertions, z3.Or(*[z3.Xor(z3.Bool(name), expression)
                                               for name, expression in expressions.items()]))
        require(uniqueness.check() == z3.unsat, 'Source point flags differ from the literal reference')
        for value in (0, 47, 48, 57, 58, 2534, 3792, 3793, 3801, 3872, 3881, 3882, 65535):
            reference = xml_literal_flags(value, kind.endswith('mutation'))
            require(all(z3.is_true(z3.simplify(z3.substitute(expression, (scalar, z3.BitVecVal(value, 16)))))
                        == reference[name] for name, expression in expressions.items()),
                    'Symbolic and integer point references differ')
        intervals = xml_ranges()
        if kind.endswith('mutation'):
            intervals[13] = intervals[13][0]+1, intervals[13][1]
        truth = z3.Or(*[z3.And(z3.UGE(scalar, low), z3.ULE(scalar, high)) for low, high in intervals])
        proof = z3.Solver()
        proof.set(timeout=15000)
        proof.add(base_assertions, z3.Xor(z3.Bool('f1_returns_true'), truth))
        require(proof.check() == z3.unsat, 'Native SMT reference output differs from the retained ranges')
        base = z3.Solver()
        base.add(base_assertions, scalar == 0)
        require(base.check() == z3.sat, 'Native XML base at zero is inconsistent')
        model = base.model()
        flags = {name: z3.is_true(model.eval(z3.Bool(name)))
                 for name in ('f2_p1_2', 'f2_p2_1', 'f2_returns_true', 'f2_returns_false')}
        require(flags == {'f2_p1_2': True, 'f2_p2_1': True, 'f2_returns_true': False, 'f2_returns_false': True},
                'Original SMT early-return bookkeeping changed')
        result = source_result(kind, path, z3.get_version_string(),
            'Parse original assertions and enumerate the complete counterexample input set. Prove totality and uniqueness of every literal point flag over all 16-bit inputs, and separately validate the output relation. The original point equations continue after an early false return.')
        result.update(counterexamples=sorted(value[0] for value in expected), zero_input_flags=flags,
                      literal_point_reference={'totality': 'unsat', 'uniqueness': 'unsat', 'input_bits': 16})
        return result

    if kind.startswith('fixed-'):
        case = kind.removeprefix('fixed-')
        code = path.read_text()
        if case == 'equation-3':
            active = 's.add(ceiling((x-0x100)/2) == floor(x/2))'
            inactive = '#s.add(ceiling((x-0x100)/3) == floor(x/3))'
            require(code.count(active) == 1 and code.count(inactive) == 1,
                    'Original fixed-point alternatives changed')
            code = code.replace(active, '#'+active).replace(inactive, inactive[1:])
        ns = {}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(code, str(path), 'exec'), ns)
        original = z3.And(*ns['s'].assertions())
        require(ns['s'].check() == z3.sat, 'Original fixed-point query is not SAT')
        x = ns['x']
        if case == 'add':
            characterization = (x & 255)+(ns['y'] & 255) == 256
            count = 255*256*256
        else:
            divisor = int(case[-1])
            high, low = z3.LShR(x, 8), x & 255
            if divisor == 2:
                characterization = z3.Or(z3.And(high != 128, high % 2 == 0),
                    z3.And(high < 128, high % 2 == 1, low <= 1),
                    z3.And(high > 128, high % 2 == 1, z3.Or(low == 0, low == 255)))
            else:
                characterization = z3.Or(z3.And(high < 128, high % 3 == 0),
                    z3.And(high < 128, high % 3 == 1, low <= 2),
                    z3.And(high > 128, high % 3 == 1),
                    z3.And(high > 128, high % 3 == 0, low >= 254),
                    z3.And(high > 128, high % 3 == 2, low == 0))
            count = 0
            for value in range(65536):
                accepted = equation_accepts(value, divisor)
                require(accepted == fixed_classifier(value, divisor), 'Full-word classifier differs')
                count += accepted
        for values in fixed_probes(case):
            substitutions = [(ns[name], z3.BitVecVal(value, 16))
                             for name, value in zip(('x', 'y'), values)]
            actual = z3.simplify(z3.substitute(original, *substitutions))
            expected = add_accepts(*values) if case == 'add' else equation_accepts(values[0], int(case[-1]))
            require(z3.is_true(actual) == expected and (z3.is_true(actual) or z3.is_false(actual)),
                    'Native fixed-point predicate differs from independent arithmetic')
        proof = z3.Solver()
        proof.set(timeout=45000)
        proof.add(z3.Xor(original, characterization))
        status = proof.check()
        require(status in (z3.unsat, z3.unknown), 'Native source differs from full-word characterization')
        result = source_result(kind, path, z3.get_version_string(),
            'Preserve all original bit-vector operations and query expressions; activate divisor 3 only for its supplied alternative. Compare boundary evaluations and prove the full 16-bit input characterization.')
        result.update(equivalence_result=str(status), complete_solution_count=count,
                      count_basis='Independent full-word characterization; the original relation has this count only when equivalence is UNSAT.')
        if status == z3.unknown:
            result.update(status='inconclusive', reason=proof.reason_unknown())
        return result

    if kind.startswith('floor-'):
        result = source_result(kind, path, z3.get_version_string(),
                               'Run the original Q8.8 program and validate witnesses and base assumptions; activate the second equation exactly where supplied. Exact-real reference queries are separate and use native ToInt.')
        result.update(check_floor_native(z3, int(kind[-1]), path))
        return result

    if kind.startswith('sorting-'):
        size = int(kind.split('-')[-1])
        binary = '-binary-' in kind
        original_solver = z3.Solver
        def limited_solver(*args, **kwargs):
            solver = original_solver(*args, **kwargs)
            solver.set(timeout=45000)
            if binary:
                for i in range(size):
                    value = z3.Int(f'input_{i}')
                    solver.add(value >= 0,value <= 1)
            return solver
        captured = io.StringIO()
        with patch.object(z3,'Solver',limited_solver), contextlib.redirect_stdout(captured):
            ns = runpy.run_path(str(path))
        data = json.loads((ROOT/'sorting-networks/instances.json').read_text())['networks'][str(size)]
        require([[list(pair) for pair in layer] for layer in ns['data']] == data['layers']
                and ns['order'] == size, 'Native sorting network wiring changed')
        status = captured.getvalue().splitlines()[-1]
        require(status in ('unsat','unknown'), 'Native sorting network has a counterexample')
        probes = (itertools.product(range(-2,3),repeat=4) if size == 4 else sorting_probes(size,binary))
        checked = 0
        # The source aliases tmp to inputs and overwrites that list. Recreate
        # the original symbolic inputs, not the final output expressions.
        variables = [z3.Int(f'input_{i}') for i in range(size)]
        for inputs in probes:
            substitutions = [(var,z3.IntVal(value)) for var,value in zip(variables,inputs)]
            actual = tuple(z3.simplify(z3.substitute(expr,*substitutions)).as_long() for expr in ns['tmp'])
            require(actual == tuple(sorted(inputs)) == evaluate_network(inputs)[0],
                    'Native sorting output differs from independent multiset sorting')
            checked += 1
        result = source_result(kind,path,z3.get_version_string(),
            ('Add zero/one bounds to the original integer input symbols; retain all original comparator and counterexample expressions. ' if binary else '')
            +'Execute the program with a 45-second solver timeout; compare retained comparator data and evaluate native output expressions on independently checked inputs.')
        result.update(query_result=status, proof_domain='zero/one integer inputs' if binary else 'unbounded integer inputs', evaluated_inputs=checked,
                      input_checks='All inputs in [-2,2]^4' if size == 4 else
                      'Every binary population count plus alternating and endpoint patterns' if binary else
                      'Selected ascending, descending, equal, repeated and large signed inputs')
        if status == 'unknown':
            result.update(status='inconclusive',reason=ns['s'].reason_unknown())
        return result

    if kind.startswith('mines-brute-'):
        data = json.loads((ROOT/'minesweeper/instances.json').read_text())
        result = source_result(kind,path,z3.get_version_string(),'Invoke the unchanged exhaustive function on one original test fixture, without its outer driver.')
        result.update(check_brute(path.resolve(),data,kind.removeprefix('mines-brute-')))
        return result
    if kind == 'mines-popcount':
        result = source_result(kind,path,z3.get_version_string(),'Load both unchanged DIMACS fixtures; compare complete enumeration and direct evaluation on every eight-bit input.')
        result['fixtures'] = check_population_fixtures(z3,path)
        return result
    if kind in ('mines-smt','mines-optimized','mines-cnf','mines-network'):
        data = json.loads((ROOT/'minesweeper/instances.json').read_text())
        path = path.resolve()
        if kind == 'mines-network':
            details = check_network(z3,path,data,path.parents[3]/'libs')
        else:
            details = check_smt_or_cnf(z3,path,data,optimized=kind=='mines-optimized',cnf=kind=='mines-cnf')
        result = source_result(kind,path,z3.get_version_string(),
            'Invoke unchanged source functions on their supplied boards. For CNF variants, retain every generated clause and use Z3 in place of the external SAT binary. Remove only the final temporary probe to check base consistency and both values at every hidden cell.')
        result['boards'] = details
        if kind in ('mines-smt','mines-optimized'):
            result['fragment'] = 'Also instantiate the same source equations on the introductory 3-by-3 fragment; the base is UNSAT. Its all-cells-safe output is vacuous and is not accepted as a safe-cell classification.'
        if kind=='mines-optimized':
            result['frontier_limitation'] = 'Python negative indexing and the empty string being a substring of the digit string can cause extra boundary probes. No constrained hidden cell is missed on these boards.'
        return result

    if kind == 'adder':
        lines = [line.split() for line in path.read_text().splitlines() if line.strip() and not line.startswith('c')]
        require(lines[0] == ['p', 'cnf', '4', '4'], 'Native adder header changed')
        clauses = [list(map(int, row)) for row in lines[1:]]
        require(len(clauses) == 4 and all(row[-1] == 0 and all(1 <= abs(n) <= 4 for n in row[:-1]) for row in clauses),
                'Native adder clause structure changed')
        variables = z3.Bools('aH aL bH bL')
        solver = z3.Solver()
        for clause in clauses:
            solver.add(z3.Or([variables[n-1] if n > 0 else z3.Not(variables[-n-1]) for n in clause[:-1]]))
        assignments = enumerate_native(z3, solver, variables)
        actual = {(2*int(aH)+int(aL), 2*int(bH)+int(bL), 3) for aH, aL, bH, bL in assignments}
        require(actual == two_bit_additions(3), 'Native adder inputs differ')
        # Evaluate every input directly too: this catches a mistaken literal mapping.
        for a, b, result in two_bit_additions():
            bits = (bool(a & 2), bool(a & 1), bool(b & 2), bool(b & 1))
            accepted = all(any(bits[abs(n)-1] == (n > 0) for n in row[:-1]) for row in clauses)
            require(accepted == (result == 3), 'Native clause truth table differs')
        table_path = path.with_name('truth1.tex')
        table = table_path.read_text().replace('\\HLcell{}', '')
        rows = re.findall(r' & ([01]) & ([01]) & ([01]) & ([01]) & ([01]) & ([01]) \\\\', table)
        require(len(rows) == 16, 'Published adder table changed')
        triples = {(2*int(aH)+int(aL), 2*int(bH)+int(bL), 2*int(qH)+int(qL))
                   for aH, aL, bH, bL, qH, qL in rows}
        require(triples == two_bit_additions(), 'Published complete truth table differs')
        return source_result(kind, path, z3.get_version_string(),
            'Load the unchanged DIMACS clauses into Z3, enumerate their complete inputs, evaluate every clause independently on all two-bit input pairs, and compare the full published truth table. No MiniSat or CryptoMiniSat execution claim.')

    if kind.startswith('school-'):
        if kind == 'school-cbmc':
            solver = z3.Solver()
            solver.add(z3.parse_smt2_string(path.read_text()))
            variables = [z3.BitVec(f'main::1::{name}!0@1#1', 32) for name in ('circle', 'square', 'triangle')]
            original = list(solver.assertions())
            actual = enumerate_native(z3, solver, variables)
            require(actual == school_word_solutions(), 'Exported CBMC word solutions differ')
            solver = z3.Solver()
            solver.add(*original, *[v >= 0 for v in variables])
            require(enumerate_native(z3, solver, variables) == {(5, 2, 1)}, 'Signed nonnegative guards differ')
            result = source_result(kind, path, z3.get_version_string(),
                'Parse the original exported assertions and enumerate only the three input words. Also check the signed nonnegative guards from eq2.c against the same word equations.')
            result.update(unsigned_solutions=sorted(actual), signed_solutions=sorted(
                tuple(n if n < WORD_MODULUS//2 else n-WORD_MODULUS for n in row) for row in actual),
                limitation='The exported file is from unsigned eq3.c. No fresh CBMC execution or claim about defined ISO C behavior of the signed programs.')
            return result
        if kind == 'school-klee':
            queries = re.split(r'^; Query \d+ --', path.read_text(), flags=re.M)[1:]
            require(len(queries) == 3, 'KLEE query inventory changed')
            projections = []
            for q, query in enumerate(queries):
                # Each query declares a fresh array namespace and ends in exit.
                query = query.split('\n', 1)[1]
                solver = z3.Solver()
                solver.add(z3.parse_smt2_string(query))
                names = ('circle',) if q == 0 else ('square',) if q == 1 else ('square', 'triangle')
                arrays = [z3.Array(name, z3.BitVecSort(32), z3.BitVecSort(8)) for name in names]
                words = [z3.Concat(*[z3.Select(a, z3.BitVecVal(i, 32)) for i in (3, 2, 1, 0)]) for a in arrays]
                expected = ({(5,)} if q == 0 else {(s,) for c, s, t in school_word_solutions() if c == 5}
                            if q == 1 else {(s, t) for c, s, t in school_word_solutions() if c == 5})
                actual = enumerate_native(z3, solver, words)
                require(actual == expected, 'KLEE selected-word projection differs')
                projections.append(sorted(actual))
            result = source_result(kind, path, z3.get_version_string(),
                'Parse each original exported SMT query in its own solver. Enumerate the selected little-endian 32-bit words, ignoring unconstrained array indices.')
            result.update(query_projections=projections,
                limitation='The exported queries already fix circle to 5. No fresh KLEE execution or equivalence claim with the generic C path formula.')
            return result
        if kind == 'school-linear-smt':
            listings = re.findall(r'\\begin\{lstlisting\}\s*\n(.*?)\\end\{lstlisting\}', path.read_text(), re.S)
            sources = [listing for listing in listings if listing.startswith('(declare-const x Real)')]
            require(len(sources) == 1, 'Native linear SMT listing changed')
            solver = z3.Solver()
            solver.add(z3.parse_smt2_string(sources[0]))
            variables = z3.Reals('x y z')
        else:
            ns = {}
            with contextlib.redirect_stdout(io.StringIO()):
                exec(compile(python_listing(path), str(path), 'exec'), ns)
            solver = ns['s']
            variables = [ns[n] for n in (('circle', 'square', 'triangle') if kind == 'school-ordinary' else 'xyz')]
        if kind == 'school-ordinary':
            require(enumerate_native(z3, solver, variables) == {(5, 2, 1)}, 'Native unbounded integer solution differs')
        else:
            require(solver.check() == z3.sat, 'Native real equations are not SAT')
            values = [solver.model().eval(v) for v in variables]
            require(tuple(Fraction(v.numerator_as_long(), v.denominator_as_long()) for v in values)
                    == school_linear_solution(), 'Native exact real solution differs')
            solver.add(z3.Or([v != value for v, value in zip(variables, values)]))
            require(solver.check() == z3.unsat, 'Native real uniqueness is unestablished')
        return source_result(kind, path, z3.get_version_string(),
            'Execute the original listing with Python 2 print syntax adapted when needed; establish uniqueness with a blocking constraint.')

    if kind.startswith('consecutive-'):
        from math import isqrt
        target = int(kind.split('-')[1])
        maximum = (isqrt(1+8*target)-1)//2
        source = ast.parse(path.read_text())
        declarations = [node for node in source.body if isinstance(node, (ast.ImportFrom, ast.FunctionDef))]
        ns = {}
        exec(compile(ast.Module(body=declarations, type_ignores=[]), str(path), 'exec'), ns)
        require(ns['attempt'].__code__.co_varnames[:2] == ('terms', 'N'), 'Native consecutive function changed')
        loops = [node for node in source.body if isinstance(node, ast.For)]
        require(len(loops) == 1 and ast.unparse(loops[0].iter) == 'range(2, N)', 'Native candidate lengths changed')
        output = io.StringIO()
        # Positivity and consecutiveness prove that every longer length is UNSAT.
        with contextlib.redirect_stdout(output):
            for length in range(1, maximum+1):
                ns['attempt'](length, target)
        rows = [tuple(map(int, m)) for m in re.findall(r'\((\d+) terms\) (\d+) \+ \.\.\. \+ (\d+) == (\d+)', output.getvalue())]
        require(len(rows) == len(output.getvalue().splitlines()), 'Unexpected consecutive source output')
        require(all(last == first+length-1 and total == target for length, first, last, total in rows),
                'Native sequence endpoints differ')
        actual = {(first, length) for length, first, last, total in rows}
        require(actual == consecutive_sums(target), 'Native consecutive solutions differ')
        result = source_result(kind, path, z3.get_version_string(),
            'Invoke the unchanged constraint-building function for every feasible positive length, including one for the prose interpretation. Longer lengths have minimum sum exceeding the target; the original driver excludes length one.')
        result.update(prose_solutions=len(actual), source_driver_solutions=sum(length > 1 for first, length in actual))
        return result
    if kind == 'coin-sums':
        code = path.read_text()
        require(code.count('\nwhile True:') == 1, 'Native coin enumeration boundary changed')
        ns = {}
        exec(compile(code.split('\nwhile True:')[0], str(path), 'exec'), ns)
        variables = [ns[name] for name in 'abcdefgh']
        native = z3.And(ns['s'].assertions())
        bounded = z3.And([z3.And(v >= 0, v <= 200//value) for v, value in zip(variables, COIN_VALUES)] +
                         [z3.Sum([v*value for v, value in zip(variables, COIN_VALUES)]) == 200])
        equivalence = z3.Solver()
        equivalence.add(z3.Xor(native, bounded))
        require(equivalence.check() == z3.unsat, 'Bounded coin relation differs from native constraints')
        witnesses = [(3, 1, 1, 0, 2, 1, 1, 0)]
        witnesses += [tuple(200//value if i == j else 0 for i in range(8)) for j, value in enumerate(COIN_VALUES)]
        for counts in witnesses:
            ns['s'].push()
            ns['s'].add(*[v == count for v, count in zip(variables, counts)])
            require(ns['s'].check() == z3.sat, 'Native coin witness rejected')
            ns['s'].pop()
        require(len(coin_sums()) == coin_sum_count() == 73682, 'Independent coin counts differ from the published result')
        result = source_result(kind, path, z3.get_version_string(),
            'Execute the original constraint-building prefix and prove exact equivalence to the bounded count relation; validate the published mixture and each single-denomination payment.')
        result['limitation'] = 'The original model-blocking enumeration loop is not executed; complete counting uses independent exhaustive recursion and dynamic programming.'
        return result
    if kind.startswith('tomography-'):
        return check_tomography_native(z3, kind, path)
    if kind.startswith('crossword-'):
        key = kind.removeprefix('crossword-')
        data = json.loads((ROOT/'crossword/instance.json').read_text())
        case = data['cases'][key]
        source = path.read_text()
        tree = ast.parse(source)
        declaration = next(node for node in tree.body if isinstance(node, ast.Assign)
                           and any(isinstance(target, ast.Name) and target.id == 'pattern' for target in node.targets))
        patterns = [ast.literal_eval(declaration.value)]
        for node in tree.body:
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str) and 'pattern=[' in node.value.value:
                patterns.extend(ast.literal_eval(statement.value) for statement in ast.parse(node.value.value).body
                                if isinstance(statement, ast.Assign))
        require(case['pattern'] in patterns, 'Crossword grid is absent from native source')
        if key == 'british':
            require(case['pattern'] == patterns[0], 'Active native crossword grid changed')
        else:
            lines = source.splitlines(keepends=True)
            source = ''.join(lines[:declaration.lineno-1]) + 'pattern='+repr(case['pattern'])+'\n' + ''.join(lines[declaration.end_lineno:])
        require(source.count('\nN=10\n') == 1, 'Native crossword enumeration boundary changed')
        source = source.split('\nN=10\n', 1)[0]
        dictionary = path.parent/'words.txt'
        words = [line.strip() for line in dictionary.read_text().splitlines()]
        require(words == data['words'] and len(words) == len(set(words)), 'Native crossword dictionary changed')
        original_open = open

        def dictionary_open(filename, *args, **kwargs):
            return original_open(dictionary if str(filename) == 'words.txt' else filename, *args, **kwargs)

        ns = {'__name__': '__main__'}
        with patch('builtins.open', dictionary_open):
            exec(compile(source, str(path), 'exec'), ns)
        slots = crossword_slots(case['pattern'])
        for prefix, field in (('h', 'horizontal'), ('v', 'vertical')):
            require([(cells[0], cells[-1]) for name, cells in slots if name.startswith(prefix)] == ns[field],
                    'Native crossword slot scanner differs from maximal-run semantics')
        require(ns['words'] == words, 'Native dictionary parsing changed')
        if 'witness' in case:
            for r, row in enumerate(case['witness']):
                for c, letter in enumerate(row):
                    if letter != ' ':
                        ns['s'].add(ns['chars'][r][c] == ord(letter))
        require(ns['s'].check() == z3.sat, 'Native crossword has no conclusive witness')
        model = ns['s'].model()
        rows = tuple(''.join(chr(model.eval(ns['chars'][r][c]).as_long()) if mark == '*' else ' '
                             for c, mark in enumerate(row)) for r, row in enumerate(case['pattern']))
        texts = validate_crossword(rows, case['pattern'], set(words))
        indices = tuple(model.eval(v).as_long() for v in ns['horizontal_idx']+ns['vertical_idx'])
        require(all(0 <= i < len(words) for i in indices) and len(set(indices)) == len(indices)
                and tuple(words[i] for i in indices) == texts,
                'Native word indices differ from the decoded grid')
        if 'witness' in case:
            require(rows == tuple(case['witness']), 'Published native crossword fill changed')
        result = source_result(kind, path, z3.get_version_string(),
                               'Original dictionary and constraint-building prefix; select the recorded source pattern. '
                               + ('Fix the published fill and check SAT, without free synthesis.' if 'witness' in case
                                  else 'Find and independently validate one fill, without complete enumeration.'))
        result['dictionary_sha256'] = hashlib.sha256(dictionary.read_bytes()).hexdigest()
        return result
    if kind.startswith('golf-'):
        key = kind.removeprefix('golf-')
        case = json.loads((ROOT/'social-golfer/instances.json').read_text())['cases'][key]
        groups, players, weeks = (case[k] for k in ('groups', 'players_per_group', 'weeks'))
        code = path.read_text()
        require(code.count('\ntmp_cnf_fname=') == 1 and code.count('\nSYMM=True\n') == 1,
                'Native golfer generator boundary or symmetry option changed')
        code = code.split('\ntmp_cnf_fname=', 1)[0]
        if not case['symmetry']:
            code = code.replace('\nSYMM=True\n', '\nSYMM=False\n')
        ns = {'__name__': '__main__'}
        with patch.object(sys, 'argv', [str(path), str(groups), str(players), str(weeks)]):
            exec(compile(code, str(path), 'exec'), ns)
        require((ns['G'], ns['P'], ns['W'], ns['SYMM']) == (groups, players, weeks, case['symmetry']),
                'Native golfer parameters changed')
        clauses = ns['clauses']
        count = ns['cnt']-1
        require(all(clause and all(type(lit) is int and 1 <= abs(lit) <= count for lit in clause) for clause in clauses),
                'Native golfer clauses have invalid literals')
        if 'witness' in case:
            schedule = case['witness']
            validate_golf_schedule(schedule, groups, players, weeks, case['symmetry'])
            true_variables = set()
            for week, row in enumerate(schedule):
                for group, occupants in enumerate(row):
                    for seat, person in enumerate(occupants):
                        true_variables.add(ns['G_vars'][person-1][seat][group][week])
                        true_variables.add(ns['G_vars_prime'][person-1][group][week])
            require(all(any((lit > 0) == (abs(lit) in true_variables) for lit in clause) for clause in clauses),
                    'Supplied golf schedule violates original native clauses')
            adaptation = 'Original clause-generation prefix; check the supplied complete Boolean assignment against every clause. External Kissat driver is not run.'
            result = source_result(kind, path, z3.get_version_string(), adaptation)
            result['clause_count'] = len(clauses)
            return result
        variables = [None] + [z3.Bool(f'golf_{i}') for i in range(1, count+1)]
        solver = z3.Solver()
        solver.add([z3.Or([variables[lit] if lit > 0 else z3.Not(variables[-lit]) for lit in clause])
                    for clause in clauses])
        membership = [variables[ns['G_vars_prime'][person][group][week]]
                      for week in range(weeks) for group in range(groups) for person in range(groups*players)]
        assignments = enumerate_native(z3, solver, membership, cap=4096)
        actual = set()
        size = groups*players
        for assignment in assignments:
            schedule = []
            for week in range(weeks):
                row = []
                for group in range(groups):
                    offset = (week*groups+group)*size
                    row.append(tuple(i+1 for i in range(size) if assignment[offset+i]))
                schedule.append(tuple(row))
            actual.add(validate_golf_schedule(schedule, groups, players, weeks, case['symmetry']))
        expected = small_golf_schedules(groups, players, weeks, case['symmetry'])
        require(actual == expected, 'Native complete projected golf schedules differ')
        result = source_result(kind, path, z3.get_version_string(),
                               'Original clause-generation prefix, configuring only SYMM; enumerate group-membership projections with Z3 instead of the external Kissat driver')
        result.update(canonical_schedules=len(actual), membership_assignments=len(assignments))
        return result
    if kind.startswith('menage-'):
        couples = int(kind.split('-')[1])
        source = path.read_text()
        require(source.count('COUPLES=3') == 1, 'Native ménage parameter changed')
        source = source.replace('COUPLES=3', f'COUPLES={couples}')
        statuses = []
        original_check = z3.Solver.check

        def capture_status(solver, *args, **kwargs):
            status = original_check(solver, *args, **kwargs)
            statuses.append(status)
            return status

        ns = {'__name__': '__main__', '__file__': str(path)}
        with patch.object(z3.Solver, 'check', new=capture_status), contextlib.redirect_stdout(io.StringIO()):
            exec(compile(source, str(path), 'exec'), ns)
        require(statuses and statuses[-1] == z3.unsat and all(s == z3.sat for s in statuses[:-1]),
                'Native ménage enumeration is inconclusive')
        actual = set()
        for model in ns['results']:
            seating = tuple((sex, model.eval(row[i]).as_long())
                            for i in range(couples) for sex, row in enumerate((ns['men'], ns['women'])))
            validate_menage_seating(seating, couples)
            actual.add(seating)
        require(len(actual) == len(ns['results']) and actual == menage_seatings(couples),
                'Native complete ménage seatings differ')
        return source_result(kind, path, z3.get_version_string(),
                             'Original assertions and enumeration; configure only COUPLES, preserving labeled seats and fixed sex parity')
    if kind == 'dependency-order':
        data = json.loads((ROOT / 'dependency-order/instance.json').read_text())
        with contextlib.redirect_stdout(io.StringIO()):
            ns = runpy.run_path(str(path), run_name='__main__')
        require(ns['TOTAL'] == data['vertices'], 'Native dependency graph size changed')
        expected = topological_orders(data['vertices'], data['before'])
        actual = enumerate_native(z3, ns['s'], ns['order'], cap=len(expected)+1)
        projected = {tuple(sorted(range(data['vertices']), key=row.__getitem__)) for row in actual}
        require(projected == expected and tuple(ns['order_to_print']) in expected,
                'Native complete topological orders differ')
        return source_result(kind, path, z3.get_version_string(),
                             'Unmodified native program; enumerate all orderings from its original assertions')
    if kind.startswith('marriage-'):
        data = json.loads((ROOT / 'stable-marriage/instance.json').read_text())
        snapshots, statuses = [], []
        original_check = z3.Solver.check

        def capture_first(solver, *args, **kwargs):
            if not snapshots:
                snapshots.append(tuple(solver.assertions()))
            status = original_check(solver, *args, **kwargs)
            statuses.append(status)
            return status

        with patch.object(z3.Solver, 'check', new=capture_first), contextlib.redirect_stdout(io.StringIO()):
            ns = runpy.run_path(str(path), run_name='__main__')
        require(ns['SIZE'] == 10 and ns['MenStr'] == data['men'] and ns['WomenStr'] == data['women'],
                'Native matching population changed')
        require([ns['ManPrefer'][i] for i in range(10)] == data['men_preferences']
                and [ns['WomanPrefer'][i] for i in range(10)] == data['women_preferences'],
                'Native preference orders changed')
        require(snapshots and all(s in (z3.sat, z3.unsat) for s in statuses), 'Native matching checks are inconclusive')
        fields = (ns['ManChoice'] + ns['WomanChoice'] + ns['ManChoiceInOwnRating'] + ns['WomanChoiceInOwnRating']
                  + [v for row in ns['ManWouldPrefer'] for v in row]
                  + [v for row in ns['WomanWouldPrefer'] for v in row])
        expected = set()
        mp, wp = data['men_preferences'], data['women_preferences']
        for matching in stable_matchings(mp, wp):
            husbands = tuple(matching.index(w) for w in range(10))
            mr = tuple(mp[m].index(w) for m, w in enumerate(matching))
            wr = tuple(wp[w].index(m) for w, m in enumerate(husbands))
            expected.add((*matching, *husbands, *mr, *wr,
                          *(mp[m].index(w) < mr[m] for m in range(10) for w in range(10)),
                          *(wp[w].index(m) < wr[w] for w in range(10) for m in range(10))))
        solver = z3.Solver()
        solver.add(snapshots[0])
        require(enumerate_native(z3, solver, fields) == expected, 'Native complete matchings or auxiliary ratings differ')
        models = ns['results'] if kind == 'marriage-enumerate' else [ns['mdl']]
        actual = set()
        for model in models:
            actual.add(tuple(z3.is_true(model.eval(v)) if z3.is_bool(v) else model.eval(v).as_long() for v in fields))
        require(actual and actual <= expected, 'Native printed or enumerated model is invalid')
        if kind == 'marriage-enumerate':
            require(actual == expected and len(models) == len(expected) and statuses[-1] == z3.unsat,
                    'Original native enumeration is incomplete')
        return source_result(kind, path, z3.get_version_string(),
                             'Unmodified native program; preserve assertions before enumeration blocking and compare complete matchings, reciprocal indices, ranks and preference flags')
    if kind == 'circuit':
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            namespace = runpy.run_path(str(path), run_name='__main__')
        require(namespace['TOTAL_TESTS'] == 32 and namespace['OUTPUTS_TOTAL'] == 15,
                'Native circuit dimensions changed')
        for i, name in enumerate(CIRCUIT_OUTPUTS):
            require(namespace['OUT_'+name.upper()] == i, 'Native gate index changed')
            for value, key in ((False, 'out_false_if'), (True, 'out_true_if')):
                expected = [t for t in range(32) if circuit_signals(t)[name] == value]
                require(namespace[key][i] == expected, 'Native gate truth table differs')
        tests, optimizer = namespace['tests'], namespace['opt']
        objectives = optimizer.objectives()
        require(len(objectives) == 1 and z3.simplify(objectives[0]-z3.Sum(tests)).as_long() == 0,
                'Native circuit objective changed')
        suites = minimum_circuit_suites()
        minimum = len(next(iter(suites)))
        model = namespace['m']
        require(tuple(i for i, t in enumerate(tests) if model.eval(t).as_long()) in suites,
                'Native optimizer returned a nonminimum suite')
        solver = z3.Solver()
        solver.add(optimizer.assertions())
        solver.add(z3.Sum(tests) == minimum)
        assignments = enumerate_native(z3, solver, tests, cap=len(suites)+1)
        require({tuple(i for i, bit in enumerate(row) if bit) for row in assignments} == suites,
                'Native complete minimum circuit suites differ')
        published = tuple(int(line, 2) for line in (path.parent/'out.txt').read_text().splitlines()
                          if re.fullmatch('[01]{5}', line))
        require(tuple(sorted(published)) in suites, 'Published circuit suite is not minimum')
        result = source_result(kind, path, z3.get_version_string(),
                               'Unmodified native program; enumerate all minimum suites from its original assertions')
        result.update(minimum_tests=minimum, minimum_suites=len(suites))
        return result
    if kind == 'balanced-groups':
        data = json.loads((ROOT / 'balanced-groups/instance.json').read_text())
        conflicts = []
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.NotEq):
                sides = [node.left, node.comparators[0]]
                require(all(isinstance(a, ast.Subscript) and isinstance(a.value, ast.Name)
                            and a.value.id == 'person' and isinstance(a.slice, ast.Constant)
                            and type(a.slice.value) is int for a in sides), 'Native conflict syntax changed')
                conflicts.append([a.slice.value for a in sides])
        require(conflicts == data['conflicts'], 'Native conflicts differ from the reviewed instance')
        with contextlib.redirect_stdout(io.StringIO()):
            namespace = runpy.run_path(str(path), run_name='__main__')
        require(namespace['PERSONS'] == 16 and namespace['GROUPS'] == 4, 'Native group sizes changed')
        validate_balanced_groups(list(namespace['groups'].values()), conflicts)
        model = namespace['m']
        assignment = [model.eval(v).as_long() for v in namespace['person']]
        require(len(assignment) == 16 and all(0 <= g < 4 for g in assignment), 'Native assignment domain changed')
        validate_balanced_groups([[p for p, g in enumerate(assignment) if g == group] for group in range(4)], conflicts)
        return source_result(kind, path, z3.get_version_string(), 'Unmodified native program; validate its complete partition witness')
    if kind == 'registers':
        data = json.loads((ROOT / 'register-allocation/instance.json').read_text())
        code = path.read_text()
        source_live = []
        for node in ast.walk(ast.parse(code)):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'Distinct':
                require(all(isinstance(a, ast.Subscript) and isinstance(a.value, ast.Name)
                            and a.value.id == 'v' and isinstance(a.slice, ast.Constant)
                            and type(a.slice.value) is int for a in node.args), 'Native live-set syntax changed')
                source_live.append([a.slice.value for a in node.args])
        require(source_live == data['live_sets'], 'Native live sets differ from the reviewed instance')
        minimum = register_minimum(source_live)
        captured, output = [], io.StringIO()
        original_solver = z3.Solver

        def capture_solver(*args, **kwargs):
            solver = original_solver(*args, **kwargs)
            captured.append(solver)
            return solver

        with patch.object(z3, 'Solver', side_effect=capture_solver), contextlib.redirect_stdout(output):
            runpy.run_path(str(path), run_name='__main__')
        require(len(captured) == 12, 'Native palette attempts changed')
        for colors, solver in zip(range(12, 0, -1), captured):
            status = solver.check()
            require(status == (z3.sat if colors >= minimum else z3.unsat), 'Native palette feasibility differs')
            if status == z3.sat:
                model = solver.model()
                assignment = tuple(model.eval(z3.Int(f'v{i}')).as_long() for i in range(1, 17))
                validate_register_assignment(assignment, colors, source_live)
        printed = output.getvalue().strip().split('* colors= ')[1:]
        require(len(printed) == 3, 'Native printed palette count changed')
        for colors, block in zip((12, 11, 10), printed):
            lines = block.strip().splitlines()
            require(int(lines[0]) == colors and len(lines) == 17, 'Native allocation output changed')
            assignment = []
            for i, line in enumerate(lines[1:], 1):
                name, register = line.split('=')
                require(name == f'v{i}', 'Native variable output order changed')
                assignment.append(data['registers'].index(register.lower()))
            validate_register_assignment(assignment, colors, source_live)
        result = source_result(kind, path, z3.get_version_string(),
                               'Unmodified native program; retain solver objects for assertion and witness checks')
        result['minimum_registers'] = minimum
        return result
    if kind == 'jumps':
        code = re.search(r'\\begin\{lstlisting\}\[style=custompy[^\]]*\]\s*\n(.*?)\\end\{lstlisting\}', path.read_text(), re.S)[1]
        for old, new in (('print s.check()', 'print(s.check())'), ('print s.model()', 'print(s.model())')):
            require(code.count(old) == 1, 'Native jump listing print syntax changed')
            code = code.replace(old, new)
        namespace = {'__name__': '__main__'}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(code, str(path), 'exec'), namespace)
        require(tuple(namespace[f'block{i}_size'] for i in range(1, 6)) == JUMP_BODIES, 'Native block sizes changed')
        sizes = [namespace[f'JMP_{i}_size'] for i in range(1, 6)]
        distances = [namespace[f'JMP_{i}_offset'] for i in range(1, 6)]
        objectives = namespace['s'].objectives()
        require(len(objectives) == 1 and z3.simplify(objectives[0]-z3.Sum(sizes)).as_long() == 0, 'Native jump objective changed')
        solver = z3.Solver()
        solver.add(namespace['s'].assertions())
        actual = enumerate_native(z3, solver, sizes + distances)
        expected = set()
        for widths in jump_solutions(True):
            _, offsets = jump_layout(widths)
            ds = tuple(o if JUMP_TARGETS[i] > i else -o-widths[i] for i, o in enumerate(offsets))
            expected.add((*widths, *ds))
        require(actual == expected, 'Native complete jump layouts differ')
        result = source_result(kind, path, z3.get_version_string(), 'Python 3 print syntax only; preserve the simplified distance equations and forced shortest forms')
        result['minimum_jump_bytes'] = min(sum(row[:5]) for row in actual)
        return result
    if kind == 'missing-operators':
        return check_missing_operators(z3, path)
    if kind == 'keypad':
        listing = re.search(r'\\begin\{lstlisting\}\[style=custompy[^\]]*\]\s*\n(.*?)\\end\{lstlisting\}', path.read_text(), re.S)[1]
        code = re.sub(r'^(\s*)print (.+)$', r'\1print(\2)', listing, flags=re.M)
        namespace = {'__name__': '__main__'}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(code, str(path), 'exec'), namespace)
        names = ('from_r', 'from_c', 'to_r', 'to_c', 'n1', 'n2', 'n3', 'n4')
        actual = {tuple(model.eval(namespace[name]).as_long() for name in names) for model in namespace['results']}
        require(actual == keypad_rectangles(), 'Native keypad rectangles or rotations differ')
        require(len(namespace['results']) == len(actual), 'Native keypad duplicated a rectangle')
        require(code.count('prove=False') == code.count('enumerate_rectangles=True') == 1,
                'Native keypad mode selection changed')
        proof = code.replace('prove=False', 'prove=True').replace('enumerate_rectangles=True', 'enumerate_rectangles=False')
        namespace = {'__name__': '__main__'}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(proof, str(path), 'exec'), namespace)
        require(namespace['s'].check() == z3.unsat, 'Native keypad weak counterexample query differs')
        result = source_result(kind, path, z3.get_version_string(),
                               'Python 3 print syntax; run both original modes by switching only the two mode flags')
        result['proof_scope'] = 'Native UNSAT excludes simultaneous failure of all twelve divisibility tests; it does not prove that every rotation is divisible by every listed divisor'
        return result
    if kind.startswith('multiple-choice-'):
        if kind.endswith('python'):
            with contextlib.redirect_stdout(io.StringIO()):
                namespace = runpy.run_path(str(path), run_name='__main__')
            solver = namespace['s']
            variables = [namespace[name] for name in 'abcdef']
        else:
            solver = z3.Solver()
            solver.add(z3.parse_smt2_file(str(path)))
            variables = z3.Bools('a b c d e f')
        require(enumerate_native(z3, solver, variables) == multiple_choice_answers(),
                'Native multiple-choice answers differ')
        return source_result(kind, path, z3.get_version_string())
    if kind == 'dorm':
        return check_dorm_native(z3, path)
    if kind.startswith('vessel-'):
        jar = kind == 'vessel-jar'
        solver = z3.Solver()
        solver.set(timeout=45000)
        solver.add(vessel_native_assertions(z3, path, jar))
        variables = [z3.BitVec(name, 16) for name in ('Radius', 'Height', 'SurfaceOfJar' if jar else 'SurfaceOfCylinder')]
        actual = enumerate_native(z3, solver, variables, cap=512)
        expected = {(r, h, vessel_surface((r, h), 1 if jar else 2)) for r, h in vessel_dimensions()}
        require(actual == expected, 'Native vessel dimensions or surface values differ')
        result = source_result(kind, path, z3.get_version_string(),
                               'Expand each nonstandard multiplication into bvmul plus a zero-high-half product guard; enumerate all original bit-vector assertions with Z3')
        result.update(feasible_dimensions=len(actual), minimum_surface=min(s for r, h, s in actual),
                      limitation='MK85 executable not run; complete feasible enumeration establishes the source objective minimum')
        return result

    if kind == 'reverse-digits-smt':
        listings = re.findall(r'\\begin\{lstlisting\}(?:\[[^\]]*\])?\s*\n(.*?)\\end\{lstlisting\}',
                              path.read_text(), re.S)
        code = next(code for code in listings if '(set-logic QF_BV)' in code)
        require(code.count('(get-all-models)') == 1, 'Native enumeration command changed')
        # The printed disabled alternatives each have an uncommented second line.
        # Remove exactly those two disabled assertions; active assertions stay verbatim.
        for first, last in (('a', 'c'), ('c', 'a')):
            disabled = (f';(assert (= (bvurem (bvadd (bvmul {first} (_ bv100 8))\n'
                        f'(bvmul b (_ bv00 8)) {last}) #x04) #x00))')
            require(code.count(disabled) == 1, 'Disabled SMT alternative changed')
            code = code.replace(disabled, '; Disabled remainder alternative omitted.')
        solver = z3.Solver()
        solver.add(z3.parse_smt2_string(code.replace('(get-all-models)', '')))
        variables = [z3.BitVec(v, 8) for v in 'abc']
        require(enumerate_native(z3, solver, variables) == reversed_digit_numbers(True),
                'Native SMT digit assignments differ')
        return source_result(kind, path, z3.get_version_string(),
                             'Load active SMT assertions unchanged into Z3; omit two malformed commented-out alternatives and replace get-all-models with complete enumeration')
    if kind in ('weighing', 'run-limited', 'recurrence', 'reverse-digits-python'):
        with contextlib.redirect_stdout(io.StringIO()):
            ns = {}
            exec(compile(python_listing(path), str(path), 'exec'), ns)
        require(ns['s'].check() == z3.unsat, 'Native listing enumeration did not complete')
        if kind == 'weighing':
            variables = [ns[v] for v in ('w1', 'w3', 'w9', 'obj', 'obj_w')]
            actual = {tuple(model.eval(v).as_long() for v in variables) for model in ns['results']}
            require(actual == weighing_solutions(), 'Native weighing arrangements differ')
            for model in ns['results']:
                require(model.eval(ns['left']).as_long() == model.eval(ns['right']).as_long() > 0,
                        'Native pans are unbalanced')
        elif kind == 'run-limited':
            actual = {tuple(bool(model.eval(ns['a']).as_long() & (1 << i)) for i in range(10))
                      for model in ns['results']}
            require(actual == run_limited_words(), 'Native bit-vector strings differ')
        elif kind == 'recurrence':
            actual = {tuple(model.eval(ns[f'x{i}']).as_long() for i in range(1, 8))
                      for model in ns['results']}
            require(actual == recurrence_solutions(), 'Native nonlinear recurrence differs')
        else:
            # The listing reuses c inside its blocking loop; recover the original symbols.
            variables = z3.Ints('a b c')
            actual = {tuple(model.eval(v).as_long() for v in variables) for model in ns['results']}
            require(actual == reversed_digit_numbers(), 'Native Python digit assignments differ')
        return source_result(kind, path, z3.get_version_string(), 'Extract first listing; adapt print syntax only')
    if kind == 'kids-smt':
        code = path.read_text()
        require(code.count('(get-all-models)') == 1, 'Native enumeration command changed')
        solver = z3.Solver()
        solver.add(z3.parse_smt2_string(code.replace('(get-all-models)', '')))
        variables = [z3.BitVec(v, 2) for v in 'EFGH']
        require(enumerate_native(z3, solver, variables) == fruit_assignments('smt'),
                'Native SMT fruit assignments differ')
        return source_result(kind, path, z3.get_version_string(),
                             'MK85 get-all-models replaced by complete Z3 enumeration; assertions unchanged')
    if kind == 'kids-prose':
        with contextlib.redirect_stdout(io.StringIO()):
            ns = runpy.run_path(str(path))
        require(ns['s'].check() == z3.unsat, 'Native fruit enumeration did not complete')
        actual = {tuple(m.eval(ns[v]).as_long() for v in 'EFGH') for m in ns['results']}
        require(actual == fruit_assignments('prose'), 'Native Python fruit assignments differ')
        return source_result(kind, path, z3.get_version_string())
    if kind == 'nonogram':
        # Stop after the unchanged source's first witness, before its exit(0).
        code, separator, remainder = path.read_text().partition('\nexit(0)\n')
        require(bool(separator) and 'while s.check() == sat:' in remainder, 'Native execution structure changed')
        with contextlib.redirect_stdout(io.StringIO()):
            ns = {}
            exec(compile(code, str(path), 'exec'), ns)
        data = json.loads((ROOT / 'nonogram/instance.json').read_text())
        require(ns['rows'] == data['rows'] and ns['cols'] == data['cols'], 'Native nonogram clues changed')
        solver, variables = ns['s'], ns['row_merged_islands']
        actual = enumerate_native(z3, solver, variables)
        for board in actual:
            validate_nonogram(board, data['rows'], data['cols'])
        require(actual == nonogram_solutions(data['rows'], data['cols']), 'Native nonogram solution set differs')
        return source_result(kind, path, z3.get_version_string(),
                             'Stop before source exit(0); enumerate all row bitmaps with unchanged assertions')
    if kind.startswith('fol-'):
        solver = z3.Solver()
        solver.add(z3.parse_smt2_file(str(path)))
        expected = (boolean_identity_values()[kind[-1]] if kind.startswith('fol-identity-')
                    else quantified_boolean(kind[-3:].upper()))
        require(solver.check() == (z3.sat if expected else z3.unsat), 'Native Boolean game differs')
        return source_result(kind, path, z3.get_version_string())
    if kind == 'pour':
        process = subprocess.run([sys.executable, str(path)], capture_output=True,
                                 text=True, check=True, timeout=45)
        states = [tuple(map(int, m)) for m in re.findall(r'^state \d+, (\d+)-(\d+)-(\d+)$',
                                                       process.stdout, re.M)]
        validate_pour_path(states)
        require(tuple(states) in shortest_pour_paths(), 'Native plan is not shortest')
        attempts = list(map(int, re.findall(r'^\* try (\d+)$', process.stdout, re.M)))
        require(attempts == list(range(len(states))), 'Native shortest-plan search changed')
        operations = re.findall(r'^op_(\d+) = ([ABC])->([ABC])$', process.stdout, re.M)
        require(len(operations) == len(states) - 1, 'Native plan lost an operation')
        for i, (index, source, destination) in enumerate(operations):
            require(int(index) == i, 'Native operation order changed')
            src, dst = 'ABC'.index(source), 'ABC'.index(destination)
            require(states[i+1][src] < states[i][src] and states[i+1][dst] > states[i][dst],
                    'Native operation label does not match the transfer')
        return source_result(kind, path, z3.get_version_string())
    if kind == 'clique':
        data = json.loads((ROOT / 'clique/instance.json').read_text())
        edges = [tuple(map(int, match)) for match in
                 re.findall(r'UndirectedEdge\[(\d+), (\d+)\]', path.read_text())]
        require(edges == list(map(tuple, data['edges'])) and max(max(e) for e in edges) == data['vertices'],
                'Native graph data changed')
        result = source_result(kind, path, z3.get_version_string(),
                               'Input graph comparison only; Open-WBO driver not executed')
        result['status'] = 'input-checked'
        return result
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        if kind in ('subset', 'reciprocals'):
            text = path.read_text(encoding='utf-8')
            code = text.split(r'\begin{lstlisting}[style=custompy]', 1)[1].split(r'\end{lstlisting}', 1)[0]
            replacements = (
                ('print "unsat"', 'print("unsat")'),
                ('print set[i],', 'print(set[i], end=" ")'),
                ('print ""', 'print("")'),
            ) if kind == 'subset' else (
                ('print s.check()', 'print(s.check())'),
                ('print "the model:"', 'print("the model:")'),
                ('print m\n', 'print(m)\n'),
                ('print "the answer:", m.evaluate (1/x + 1/y)',
                 'print("the answer:", m.evaluate(1/x + 1/y))'),
            )
            for before, after in replacements:
                require(before in code, 'Source listing changed; review the adaptation')
                code = code.replace(before, after)
            ns = {'__name__': '__main__'}
            exec(compile(code, str(path), 'exec'), ns)
        elif kind == 'animals':
            solver = z3.Solver()
            solver.add(z3.parse_smt2_file(str(path)))
            ns = {'s': solver}
        elif kind == 'queens':
            solver, variables = read_dimacs(z3, path)
            ns = {'s': solver, 'variables': variables}
        else:
            ns = runpy.run_path(str(path), run_name='__main__')
    if kind.startswith('polite-'):
        require(tuple(ns[f'cash_register_{v}'] for v in NOTE_VALUES) == REGISTER_NOTES
                and tuple(ns[f'customer_wallet_{v}'] for v in NOTE_VALUES) == WALLET_NOTES
                and ns['checkout'] == 2135, 'Native transaction inputs changed')
        variables = [ns[f'from_{side}_{v}'] for side in ('cash_register', 'customer_wallet') for v in NOTE_VALUES]
        score = polite_penalty if kind == 'polite-small-notes' else sum
        all_transactions = polite_transactions()
        optimum = min(map(score, all_transactions))
        expected = {t for t in all_transactions if score(t) == optimum}
        require(ns['s'].check() == z3.sat, 'Native transaction optimizer inconclusive')
        model = ns['s'].model()
        require(tuple(model.eval(v).as_long() for v in variables) in expected, 'Native optimum differs')
        solver = z3.Solver()
        solver.add(ns['s'].assertions())
        objective = z3.Sum([v*w for v, w in zip(variables, REGISTER_PENALTIES)]) if kind == 'polite-small-notes' else z3.Sum(variables)
        solver.add(objective == optimum)
        require(enumerate_native(z3, solver, variables) == expected, 'Native optimal transactions differ')
        return source_result(kind, path, z3.get_version_string(),
                             'Execute original optimizer, then enumerate its unchanged assertions at the independently checked optimum')
    if kind == 'vm-packing':
        data = json.loads((ROOT / 'vm-packing/instance.json').read_text())
        servers, vms = (tuple(map(tuple, data[key])) for key in ('servers', 'vms'))
        require(tuple(ns['servers']) == servers and tuple(ns['vms']) == vms, 'Native VM packing inputs changed')
        check_vm_output(captured.getvalue(), servers, vms)
        return source_result(kind, path, z3.get_version_string())
    if kind == 'backup':
        data = json.loads((ROOT / 'backup/instance.json').read_text())
        require(ns['files'] == data['files'] and ns['storages'] == data['storages'], 'Native backup inputs changed')
        check_backup_output(captured.getvalue(), data['storages'], data['files'], data['required_storage'])
        return source_result(kind, path, z3.get_version_string())
    solver = ns['s']
    if kind == 'menu':
        # This source exhausts its own solver, and shadows c/d during blocking.
        variables = [z3.Int(name) for name in 'abcdef']
        actual = {tuple(m.eval(v).as_long() for v in variables) for m in ns['results']}
        require(solver.check() == z3.unsat, 'Native menu enumeration did not complete')
        require(actual == menu_orders(), 'Native menu orders differ')
    else:
        require(solver.check() == z3.sat, 'Native example is not SAT')
        model = solver.model()
    if kind == 'subset':
        require(ns['set'] == [-7, -3, -2, 5, 8], 'Native subset instance changed')
        actual = set()
        for _ in range(128):
            status = solver.check()
            if status == z3.unsat:
                break
            require(status == z3.sat, 'Inconclusive native enumeration')
            model = solver.model()
            bits = [model.eval(v).as_long() for v in ns['vars']]
            require(all(b in (0, 1) for b in bits), 'Invalid native indicator')
            actual.add(tuple(v for v, b in zip(ns['set'], bits) if b))
            solver.add(z3.Or([v != b for v, b in zip(ns['vars'], bits)]))
        else:
            raise ValueError('Native enumeration cap reached')
        require(actual == subset_solutions(), 'Native subset solutions differ')
    elif kind == 'popsicles':
        result = tuple(model.eval(ns[k]).as_long() for k in ('box1pop', 'box3pop', 'box5pop'))
        feasible = purchases()
        optimum = max(a + 3 * b + 5 * c for a, b, c in feasible)
        require(result in feasible, 'Invalid native purchase')
        require(model.eval(ns['cost_total']).as_long() == 8, 'Native spending changed')
        require(model.eval(ns['pop_total']).as_long() == result[0] + 3 * result[1] + 5 * result[2]
                == optimum, 'Native optimum differs from exhaustive reference')
    elif kind == 'sudoku':
        givens = json.loads((ROOT / 'sudoku/instance.json').read_text())['rows']
        require(ns['puzzle'] == ''.join(givens), 'Native Sudoku instance changed')
        cells = [cell for row in ns['cells'] for cell in row]
        board = tuple(model.eval(cell).as_long() for cell in cells)
        validate_sudoku(board, givens)
        require(sudoku_solutions(givens) == [board], 'Native Sudoku differs from reference')
        solver.add(z3.Or([cell != digit for cell, digit in zip(cells, board)]))
        require(solver.check() == z3.unsat, 'Native Sudoku uniqueness not established')
    elif kind == 'calculator':
        require(enumerate_native(z3, solver, [ns[name] for name in ('x', 'y', 'z')])
                == {(2, 3, 5)}, 'Native calculator differs')
    elif kind == 'fred':
        require(enumerate_native(z3, solver, [ns[name] for name in ('eg', 'fg', 'tg')])
                == fred_verdicts(), 'Native verdicts differ')
    elif kind == 'alphametics':
        require(enumerate_native(z3, solver, [ns[name] for name in 'DEMNORSY'])
                == alphametic_solutions(), 'Native alphametic assignments differ')
    elif kind == 'assignment':
        choices = tuple(model.eval(v).as_long() for v in ns['choice'])
        feasible = assignment_solutions()
        require(choices in feasible and assignment_cost(choices) == min(map(assignment_cost, feasible))
                == model.eval(ns['final_sum']).as_long(), 'Native assignment optimum differs')
        base = z3.Solver()
        base.add(solver.assertions())
        require(enumerate_native(z3, base, ns['choice']) == feasible, 'Native assignment feasible set differs')
    elif kind == 'workshop':
        variables = [ns[name] for name in ('cut_A', 'cut_B', 'cut_C', 'cut_D')]
        result = tuple(model.eval(v).as_long() for v in variables)
        feasible = workshop_plans()
        require(result in feasible and sum(result) == min(map(sum, feasible)), 'Native workshop optimum differs')
        require(model.eval(ns['workpieces_total']).as_long() == sum(result), 'Native workpiece total differs')
        require(model.eval(ns['out_A']).as_long() == 800 and model.eval(ns['out_B']).as_long() == 400,
                'Native workshop outputs changed')
        feasibility = z3.Solver()
        feasibility.add(solver.assertions())
        require(enumerate_native(z3, feasibility, variables) == feasible, 'Native workshop feasible set differs')
    elif kind == 'animals':
        variables = [z3.BitVec(name, 16) for name in ('dog', 'cat', 'rabbit')]
        require(enumerate_native(z3, solver, variables) == animal_weights(), 'Native modular weights differ')
    elif kind == 'queens':
        assignments = enumerate_native(z3, solver, ns['variables'])
        boards = set()
        for assignment in assignments:
            rows = [[c for c in range(8) if assignment[8 * r + c]] for r in range(8)]
            require(all(len(row) == 1 for row in rows), 'Native CNF permits an invalid row')
            boards.add(tuple(row[0] for row in rows))
        require(boards == queen_boards(), 'Native CNF boards differ')
    elif kind == 'committees':
        require(tuple(tuple(sorted(ns['S'][i])) for i in range(1, 7)) == COMMITTEES,
                'Native committee memberships changed')
        require(enumerate_native(z3, solver, ns['Color_or_Hour']) == committee_schedules(),
                'Native schedules differ')
    elif kind == 'reciprocals':
        x, y = ns['x'], ns['y']
        a, b = (model.eval(v).as_fraction() for v in (x, y))
        require(a > 0 and b > 0 and a + b == 4 * a * b and 1 / a + 1 / b == 4,
                'Invalid native exact-real witness')
        solver.push()
        solver.add(1 / x + 1 / y != 4)
        require(solver.check() == z3.unsat, 'Native reciprocal property not established')
        solver.pop()
        solver.add(x == 1)
        require(solver.check() == z3.sat and solver.model().eval(y).as_fraction() == Fraction(1, 3),
                'Book rational witness does not satisfy the native constraints')
    return source_result(kind, path, z3.get_version_string(),
                         'Python 3 print statements only' if kind in ('subset', 'reciprocals') else
                         'Published DIMACS clauses loaded into Z3, without symmetry blocking'
                         if kind == 'queens' else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources', type=Path, required=True, help='Local current_tree source root')
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--filter', default='.*', help='Regular expression matching source check IDs')
    parser.add_argument('--report', type=Path,
                        default=Path(tempfile.gettempdir()) / 'clafer-sat-smt-native-checks.json')
    parser.add_argument('--worker', choices=SOURCES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.worker, args.sources / SOURCES[args.worker])))
        return
    report = []
    for kind in SOURCES:
        if not re.search(args.filter, kind):
            continue
        started = time.monotonic()
        process = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), '--worker', kind,
             '--sources', str(args.sources.resolve())],
            capture_output=True, text=True, timeout=args.timeout, check=True)
        row = json.loads(process.stdout)
        row['elapsed_seconds'] = round(time.monotonic() - started, 3)
        report.append(row)
        # Each row is an independent completed case. Preserve it if a later
        # source check is interrupted; missing cases have no reported outcome.
        args.report.parent.mkdir(parents=True, exist_ok=True)
        pending = args.report.with_suffix(args.report.suffix + '.partial')
        pending.write_text(json.dumps(report, indent=2) + '\n')
        pending.replace(args.report)
        print(f"{kind}: {row['status']} ({row['elapsed_seconds']:.2f}s)", flush=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    require(bool(report), 'Filter selected no source checks')
    args.report.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
