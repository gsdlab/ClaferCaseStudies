"""Checks that the independent oracles and witness decoder reject bad evidence."""
import copy
import json
import importlib.util
import io
import tarfile
import tempfile
from pathlib import Path
import unittest
from fractions import Fraction
from collections import Counter
from math import comb
from itertools import combinations, permutations, product
from unittest.mock import patch
from check_native import finite_dfa_language, smt_expressions, render_smt, parse_arithmetic_expression, parse_operator_profile, operator_bindings
from harness.problems.coverage_data import COVERAGE_VARIANTS, coverage_candidates, coverage_clauses, group_coverage, read_coverage_archive
from harness.problems.minesweeper_data import minesweeper_analysis, validate_mines, mine_witness
from harness.native.minesweeper_native import dimacs as mine_dimacs
from verify import check_mine_classification
from verify import check_sorting_probes, check_sorting_consistency
from harness.problems.sorting_networks import evaluate_network, project_sorting, sorting_expected, sorting_probes, network_pairs, integer_constant
from harness.problems.floor_ceiling import inequality_holds, equation_holds, additivity_witness, project_floor, check_floor_case
from harness.native.floor_ceiling_native import word_floor, word_ceiling, word_divide
from harness.problems.fixed_point import (equation_accepts, classifier as fixed_classifier, add_accepts,
                         division_values, decode_division, project_fixed, check_fixed_case)
from harness.problems.xml_digits import (original_result as xml_original, optimized_execution as xml_optimized,
                        accepted_inputs as xml_inputs, project_xml, check_xml_case)
from harness.problems.xml_smt import literal_flags, flow_differs, project_smt, check_smt_case
from harness.problems.de_bruijn import (MAGIC as DE_BRUIJN_MAGIC, windows as de_bruijn_windows,
                      validate_word as validate_de_bruijn, decode as decode_de_bruijn,
                      check_case as check_de_bruijn)
from harness.problems.latin_squares import (PRINTED as LATIN_PRINTED, squares as latin_squares, validate as validate_latin,
                          decode as decode_latin, check_case as check_latin)
from harness.problems.orthogonal_latin import pairs as orthogonal_pairs, validate_pair, decode as decode_pair
from harness.problems.latin_mates import mates as latin_mates, canonical_mate, transform_mate, transversals
from harness.problems.knuth_mates import (validate_fixture as validate_knuth_fixture, complete_mates,
                         check_case as check_knuth_mates)
from harness.problems.transversal_mates import selection as transversal_selection, decode as decode_cover
from harness.problems.latin_schedules import (complete as complete_schedules, coverage as schedule_coverage,
                             validate_schedule, decode as decode_schedule)
from harness.problems.html_color import (PRINTED as COLOR_PRINTED, NAMES as COLOR_NAMES,
                        classify as classify_color, route as color_route,
                        decode as decode_color, check_case as check_color)
from harness.problems.c_strcmp import expected as strcmp_expected, decode as decode_strcmp
from harness.problems.base64_decoder import (ALPHABET as B64_ALPHABET, PREFIX as B64_PREFIX, accepted as base64_accepted,
                            decode as decode_base64, check_case as check_base64)
from harness.native.base64_native import source_length as base64_source_length
import harness.problems.unix_time as time_examples
import harness.problems.calculator as calculator_examples
import harness.problems.lzss as lzss_examples

from verify import ROOT, check_catalog, invoke, check_golf_cover, project, project_expression, purchases, subset_solutions, sudoku_solutions, validate_sudoku, validate_pour_path, validate_nonogram
from harness.problems.reference_problems import (
    animal_weights, committee_schedules, menu_orders, queen_boards, queen_orbit, workshop_plans,
    alphametic_solutions, fred_verdicts, assignment_solutions, assignment_cost,
    maximum_cliques, minimum_backup_selections,
    quantified_boolean, boolean_identity_values, shortest_pour_paths,
    finite_regex_languages, winning_boolean_strategies, boolean_identity_counterexamples,
    fruit_assignments, line_patterns, run_lengths, nonogram_solutions,
    weighing_solutions, bachet_weight_sets, run_limited_words, recurrence_solutions, reversed_digit_numbers,
    feasible_vm_selections, pareto_vm_selections, vm_objectives, minimum_cover,
    NOTE_VALUES, REGISTER_NOTES, WALLET_NOTES, REGISTER_PENALTIES, polite_transactions, polite_penalty,
    dorm_score, optimal_dorm_partitions, vessel_dimensions, vessel_surface, multiple_choice_answers, keypad_rectangles,
    expression_counts, expression_solutions, expression_shapes, expression_shape, expression_value, expression_text, expression_leaves, shape_leaves,
    JUMP_BODIES, JUMP_TARGETS, jump_layout, jump_solutions,
    REGISTER_WITNESS, validate_register_assignment, register_minimum,
    validate_balanced_groups,
    CIRCUIT_INPUTS, CIRCUIT_OUTPUTS, CIRCUIT_GATES, circuit_signals, circuit_coverage, minimum_circuit_suites,
    stable_matchings, validate_stable_matching, topological_orders,
    validate_golf_schedule, small_golf_schedules,
    validate_menage_seating, menage_seatings,
    crossword_slots, validate_crossword,
    tomography_readings,
    COIN_VALUES, consecutive_sums, coin_sums, coin_sum_count,
    WORD_MODULUS, school_word_solutions, school_linear_solution,
    two_bit_additions,
)


class ReferenceTest(unittest.TestCase):
    def test_lzss_complete_compression_oracle_and_minimum(self):
        self.assertEqual(lzss_examples.minimum(),15)
        self.assertEqual(lzss_examples.complete_inputs(14),frozenset())
        self.assertEqual(len(lzss_examples.complete_inputs(15)),64)
        self.assertEqual(len(lzss_examples.complete_inputs(16,True)),32)
        self.assertIn(lzss_examples.PRINTED15,lzss_examples.complete_inputs(15))
        self.assertIn(lzss_examples.PRINTED16,lzss_examples.complete_inputs(16,True))
        unconstrained=lzss_examples.complete_inputs(16)
        self.assertEqual(len(unconstrained),8320)
        self.assertEqual(Counter(lzss_examples.execute(raw)[3] for raw in unconstrained),
                         {'partialCopy':8192,'exhausted':128})

    def test_lzss_overlapping_copies_initial_spaces_and_partial_tokens(self):
        self.assertEqual(lzss_examples.execute(bytes((1,65,238,240)))[0],b'AAAA')
        self.assertEqual(lzss_examples.execute(bytes((0,0,0)))[0],b'   ')
        with self.assertRaisesRegex(ValueError,'uninitialized'):
            lzss_examples.execute(bytes((0,238,240)))
        with self.assertRaisesRegex(ValueError,'capacity'):
            lzss_examples.execute(lzss_examples.FORMATTED15)
        self.assertEqual(lzss_examples.execute(lzss_examples.FORMATTED15,24)[0],lzss_examples.TARGET+b' ')
        for raw,tail in ((bytes((255,)),'finalFlag'),(bytes((0,9)),'finalFlagAndPartialCopy'),
                         (bytes((1,65,9)),'partialCopy'),(bytes((1,65)),'exhausted')):
            self.assertEqual(lzss_examples.execute(raw)[3],tail)

    @staticmethod
    def lzss_fixture(raw):
        def item(name,value=None,children=None,uid=None):
            result={'ident':name,'uid':uid or name,'elements':children or []}
            if value is not None:result['value']=value
            return result
        def bit(name,position):
            return item(name,children=[item('position',position),item('value',1<<position)])
        roots=[item(f'out{i}',children=[item('position',i),item('value',c),
                                      item('ringHigh',(4078+i)%4096//256),item('ringLow',(4078+i)%256)])
               for i,c in enumerate(lzss_examples.TARGET)]
        _,tokens,end,tail=lzss_examples.execute(raw)
        children=[item('byte',children=[item('position',i),item('value',c)],uid=f'byte-{i}')
                  for i,c in enumerate(raw)]
        for t in tokens:
            i=t['index'];parts=[item(k,t[k]) for k in ('index','inPosition','outPosition','outputLength','consumed','flagPosition')]
            parts += [bit('bit',i%8),item('flag',f'byte-{t["flagPosition"]}'),item('data',f'byte-{t["dataPosition"]}')]
            if i:parts.append(item('predecessor',f'token-{i-1}'))
            kind=item('literal') if t['literal'] else item('copy',children=[
                item('second',f'byte-{t["dataPosition"]+1}'),item('high',t['offset']//256),item('low',t['offset']%256)])
            parts.append(item('kind',children=[kind]));children.append(item('token',children=parts,uid=f'token-{i}'))
        tail_fields=[item('trailingFlag',f'byte-{end}')] if tail=='finalFlagAndPartialCopy' else []
        children += [item('last',f'token-{len(tokens)-1}'),item('endCursor',end),bit('nextBit',len(tokens)%8),
                     item('tail',children=[item(tail,children=tail_fields)])]
        return {'elements':roots+[item('stream',children=children)]}

    def test_lzss_decoder_checks_every_token_and_reference(self):
        for size,restricted in ((15,False),(16,True)):
            for raw in lzss_examples.complete_inputs(size,restricted):
                fixture=self.lzss_fixture(raw)
                self.assertEqual(lzss_examples.decode(fixture,size,restricted),raw)
        fixture=self.lzss_fixture(lzss_examples.PRINTED15)
        fixture['elements'].reverse()
        self.assertEqual(lzss_examples.decode(fixture,15),lzss_examples.PRINTED15)
        bad=self.lzss_fixture(lzss_examples.PRINTED15)
        bad['elements'][0]['elements'][-1]['value']=239
        with self.assertRaises(ValueError):lzss_examples.decode(bad,15)
        bad=self.lzss_fixture(lzss_examples.PRINTED15)
        token=next(x for x in bad['elements'][-1]['elements'] if x['ident']=='token' and x['uid']=='token-1')
        next(x for x in token['elements'] if x['ident']=='predecessor')['value']='token-1'
        with self.assertRaises(ValueError):lzss_examples.decode(bad,15)
        bad=self.lzss_fixture(lzss_examples.PRINTED15)
        token=next(x for x in bad['elements'][-1]['elements'] if x['ident']=='token')
        next(x for x in token['elements'] if x['ident']=='flag')['value']='missing-byte'
        with self.assertRaises(ValueError):lzss_examples.decode(bad,15)

    def test_lzss_minimum_requires_consistency_and_models_match_generator(self):
        encoding={'id':'lzss-test','model':'lzss/input-14.cfr','lzss_size':14,'lzss_case':'minimum'}
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError,'consistency'):
                lzss_examples.check_case(encoding,ROOT,temporary,lambda *args:[])
        spec=importlib.util.spec_from_file_location('lzss_generate',ROOT/'lzss/generate.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        for name,text in module.models().items():
            self.assertEqual((ROOT/'lzss'/name).read_text(),text)

    def test_lzss_copy_ranges_match_mutable_ring_simulation(self):
        spec=importlib.util.spec_from_file_location('lzss_generate',ROOT/'lzss/generate.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        catalogue={(p,o):n for p,o,n in module.copy_ranges()}
        # An independent mutable ring, rather than the oracle's address formula.
        for position in range(len(lzss_examples.TARGET)):
            base=[32]*4078+[None]*18
            cursor=4078
            for c in lzss_examples.TARGET[:position]:
                base[cursor]=c;cursor=(cursor+1)%4096
            for offset in range(4096):
                ring=base.copy();write=cursor;maximum=0
                for k in range(min(18,len(lzss_examples.TARGET)-position)):
                    c=ring[(offset+k)%4096]
                    if c!=lzss_examples.TARGET[position+k]:break
                    ring[write]=c;write=(write+1)%4096;maximum=k+1
                self.assertEqual(catalogue.get((position,offset),0),maximum if maximum>=3 else 0)

    def test_calculator_complete_binary_oracle_and_error_outcomes(self):
        self.assertEqual(len(calculator_examples.expected()),500)
        self.assertEqual(sum(answer is None for _,answer in calculator_examples.expected()),20)
        def item(name,value=None,elements=None):
            record={'ident':name,'elements':elements or []}
            if value is not None:record['value']=value
            return record
        for raw,answer in calculator_examples.expected():
            a,b=raw[0]-48,raw[2]-48
            operator=next(k for k,v in calculator_examples.OPERATORS.items() if ord(v)==raw[1])
            outcome=item('zeroDivisor') if answer is None else item('value',answer)
            expression=item('expression',elements=[item('left',a),item('right',b),
                item('operator',elements=[item(operator)]),
                item('input',elements=[item(k,v) for k,v in zip(('first','middle','last','terminator'),raw)]),
                item('outcome',elements=[outcome])])
            fixture={'elements':[expression]}
            self.assertEqual(calculator_examples.decode(fixture),(raw,answer))
            expression['elements'][-1]['elements']=[item('value',0 if answer is None else answer+1)]
            with self.assertRaises(ValueError):calculator_examples.decode(fixture)
        for op in '/%':
            self.assertEqual(calculator_examples.expected(op),
                             {(bytes((48+i,ord(op),48,0)),None) for i in range(10)})

    def test_calculator_rejects_empty_complete_evidence(self):
        encoding={'id':'calc-test','model':'calculator/binary.cfr'}
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                calculator_examples.check_case(encoding,ROOT,temporary,lambda *args:[])

    def test_unix_time_year_reductions_cover_every_source_day(self):
        faults=[]
        for day in range(49711):
            row=time_examples.expected(day*86400)
            year=row['year'];offset=year-1900
            start=365*(year-1970)+(year-1)//4-492-((year-1)//100-19)+(year-1)//400-4
            self.assertEqual(start,row['yearStart'])
            leap_days=(offset-1)//4-17-(offset-1)//100+(offset>100)
            carried=leap_days+row['dayOfYear']
            self.assertEqual((offset-70+carried//365,carried%365),divmod(day,365))
            self.assertEqual((day//365+day%365+4)%7,row['weekday'])
            if time_examples.expected(day*86400,True)['month'] is None:
                faults.append(day)
        self.assertEqual(faults,[11322])

    @staticmethod
    def time_fixture(timestamp,buggy=False,representation='ordinal'):
        oracle=time_examples.expected(timestamp,buggy)
        def item(name,value=None,elements=None):
            result={'ident':name,'uid':name,'elements':elements or []}
            if value is not None:result['value']=value
            return result
        roots=[];start=0
        for i,name in enumerate(time_examples.NAMES):
            fields=[item('number',i),item('start',start),item('length',time_examples.LENGTHS[i])]
            if i>1:fields.append(item('afterFebruary'))
            if i==1:fields.append(item('february'))
            roots.append(item(name,elements=fields));start+=time_examples.LENGTHS[i]
        day,clock=divmod(timestamp,86400);hour,clock=divmod(clock,3600);minute,second=divmod(clock,60)
        values={'hour':hour,'minute':minute,'second':second,'dayOfYear':oracle['dayOfYear'],
                'weekday':oracle['weekday']}
        if representation=='ordinal':
            values.update(dayNumber=day,**{k:oracle[k] for k in ('year','yearStart','monthYear')})
        else:
            values.update(dayBlock=day//365,dayRemainder=day%365,yearOffset=oracle['year']-1900,
                          leapsBefore=oracle['yearStart']-365*(oracle['year']-1970))
        fields=[item(k,v) for k,v in values.items()]
        fields += [item(k) for k in ('leap','monthLeap') if oracle[k]]
        if buggy and representation=='split':fields.append(item('faulty'))
        if oracle['month'] is None:
            outcome=item('invalidMonth')
        else:
            month=oracle['month']
            length=time_examples.LENGTHS[month-1]+(month==2 and oracle['monthLeap'])
            outcome=item('date',elements=[item('month',time_examples.NAMES[month-1]),item('day',oracle['day']),
                                          item('start',oracle['dayOfYear']-oracle['day']+1),item('length',length)])
        fields.append(item('outcome',elements=[outcome]))
        return {'elements':roots+[item('conversion',elements=fields)]}

    def test_unix_time_decoder_rejects_false_dates_and_lost_flags(self):
        for representation in ('ordinal','split'):
            for buggy in (False,True):
                for t in (0,978243712,1645488640,1645568542,time_examples.MAXIMUM):
                    fixture=self.time_fixture(t,buggy,representation)
                    self.assertEqual(time_examples.decode(fixture,buggy,representation)[0],t)
            bad=self.time_fixture(978243712,True,representation)
            bad['elements'][-1]['elements'][-1]['elements']=[]
            with self.assertRaises(ValueError):time_examples.decode(bad,True,representation)
            bad=self.time_fixture(1645568542,False,representation)
            parts=bad['elements'][-1]['elements'][-1]['elements'][0]['elements']
            parts[0]['value']='unknown-month'
            with self.assertRaises(ValueError):time_examples.decode(bad,False,representation)
            bad=self.time_fixture(time_examples.MAXIMUM,False,representation)
            next(x for x in bad['elements'][-1]['elements'] if x['ident']=='second')['value']=16
            with self.assertRaises(ValueError):time_examples.decode(bad,False,representation)

    def test_unix_time_no_empty_proof_and_generated_models_match(self):
        encoding={'id':'date-test','model':'unix-time/fixed.cfr','time_case':'fixed-safety'}
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError,'consistency'):
                time_examples.check_case(encoding,ROOT,temporary,lambda *args:[])
        spec=importlib.util.spec_from_file_location('time_generate',ROOT/'unix-time/generate.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        for name,text in module.models().items():
            self.assertEqual((ROOT/'unix-time'/name).read_text(),text)

    def test_base64_successful_length_and_discarded_bits(self):
        self.assertEqual([base64_source_length(n) for n in range(32)], [3*n//4 for n in range(32)])
        self.assertEqual([n for n in range(32) if base64_source_length(n)==16], [22])
        tail=bytes((0,255,1,254,2,253,3,252))
        for last in B64_ALPHABET[48:]:
            for stop in set(range(256))-set(B64_ALPHABET):
                raw=B64_PREFIX+bytes((last,stop))+tail+b'\0'
                self.assertEqual(base64_accepted(raw),raw)
        raw=B64_PREFIX+b'w'+bytes(10)
        for wrong in (b'B'+raw[1:],raw[:22]+b'A'+raw[23:],raw[:31]+b'\1'):
            with self.assertRaises(ValueError):
                base64_accepted(wrong)

    def test_base64_decoders_preserve_all_bytes_and_allow_equal_bag_values(self):
        fixtures=json.loads((ROOT/'base64-decoder/instances.json').read_text())['inputs']
        def fixture(raw,kind):
            def byte(name,value): return {'ident':name,'value':value}
            def symbol(name,ascii):
                return {'ident':name,'value':B64_ALPHABET.index(ascii),'elements':[byte('ascii',ascii)]}
            fields=[]
            for i in range(5):
                fields.append({'ident':f'q_{i}','elements':
                    [symbol(name,raw[4*i+j]) for j,name in enumerate('abcd')]
                    +[byte(name,3*i+j) for j,name in enumerate(('first','second','third'))]})
            fields += [symbol('lastA',raw[20]),symbol('lastB',raw[21]),byte('lastOutput',15),
                       byte('stop',raw[22]),byte('finalNul',raw[31])]
            if kind=='named': fields += [byte(f's_{i}',raw[23+i]) for i in range(8)]
            else: fields += [{'ident':'suffix','value':raw[23+i],'elements':[byte('position',i)]}
                             for i in range(8)]
            return {'elements':[{'ident':'input','elements':fields}]}
        for kind in ('named','indexed'):
            for raw in fixtures.values():
                self.assertEqual(decode_base64(fixture(raw,kind),kind),bytes(raw))
        bad=fixture(fixtures['canonical-padded'],'indexed')
        bad['elements'][0]['elements'][-1]['elements'][0]['value']=0
        with self.assertRaisesRegex(ValueError, 'positions repeat'):
            decode_base64(bad,'indexed')
        bad=fixture(fixtures['published'],'named')
        bad['elements'][0]['elements'][0]['elements'][-1]['value']=99
        with self.assertRaisesRegex(ValueError, 'Decoded quad'):
            decode_base64(bad,'named')

    def test_base64_prefix_check_rejects_empty_evidence(self):
        encoding={'id':'b64-test','model':'base64-decoder/named.cfr',
                  'suffix_encoding':'named','base64_case':'prefixes'}
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, 'sixteen-prefix'):
                check_base64(encoding,ROOT,temporary,lambda *args: [])

    def test_base64_capacity_includes_the_terminating_nul(self):
        encoding={'id':'b64-capacity','model':'base64-decoder/capacity.cfr','base64_case':'capacity'}
        rows=[{'elements':[
            {'ident':'prefixLength','value':n},{'ident':'returned','value':3*n//4},
            {'ident':'written','value':3*n//4+1}]+([{'ident':'overflow'}] if n>=23 else [])}
            for n in range(32)]
        with tempfile.TemporaryDirectory() as temporary:
            check_base64(encoding,ROOT,temporary,lambda *args: rows)
            rows[23]['elements'].pop()
            with self.assertRaisesRegex(ValueError, 'capacity classification'):
                check_base64(encoding,ROOT,temporary,lambda *args: rows)

    def test_base64_models_match_generator(self):
        spec=importlib.util.spec_from_file_location('base64_generate',ROOT/'base64-decoder/generate.py')
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name,text in module.generated().items():
            self.assertEqual((ROOT/'base64-decoder'/name).read_text(),text)

    def test_color_byte_equivalence_and_source_priority(self):
        for byte in range(256):
            self.assertEqual(byte//16 == byte%16, byte%17 == 0)
        self.assertEqual([classify_color(rgb) for rgb in COLOR_PRINTED], [1,2,3,4,6,6,6,5])
        self.assertEqual(len({color_route(rgb) for rgb in COLOR_PRINTED}), 8)
        self.assertEqual(classify_color((255,255,255)), 5)  # white is not one of the source's four names
        self.assertEqual(classify_color((255,0,0)), 2)       # name wins over short hex
        for invalid in ((-1,0,0),(256,0,0),(True,0,0)):
            with self.assertRaisesRegex(ValueError, 'three bytes'):
                classify_color(invalid)

    def test_color_decoder_checks_nibbles_presence_and_return_priority(self):
        def fixture(rgb):
            code = classify_color(rgb)
            items = [{'ident': c, 'value': v, 'elements': [
                {'ident': 'hi', 'value': v//16}, {'ident': 'lo', 'value': v%16}]}
                for c,v in zip('rgb',rgb)]
            items += [{'ident': c+'Repeated'} for c,v in zip('rgb',rgb) if v//16 == v%16]
            items += [{'ident':'representation','elements':[{'ident':COLOR_NAMES[code-1]}]},
                      {'ident':'code','value':code}]
            return {'elements':[{'ident':'color','elements':items}]}
        for rgb in COLOR_PRINTED:
            self.assertEqual(decode_color(fixture(rgb),'nibbles'), (rgb,classify_color(rgb)))
        bad = fixture((17,34,51))
        bad['elements'][0]['elements'][0]['elements'][0]['value'] = 2
        with self.assertRaisesRegex(ValueError, 'Nibble differs'):
            decode_color(bad,'nibbles')
        bad = fixture((255,0,0))
        bad['elements'][0]['elements'][-2]['elements'][0]['ident'] = 'shortHex'
        with self.assertRaisesRegex(ValueError, 'priority'):
            decode_color(bad,'nibbles')
        bad = fixture((1,1,1))
        bad['elements'][0]['elements'].append({'ident':'rRepeated'})
        with self.assertRaisesRegex(ValueError, 'presence differs'):
            decode_color(bad,'nibbles')

    def test_color_equivalence_requires_a_satisfiable_base(self):
        encoding={'id':'color-test','model':'html-color/nibbles.cfr',
                  'color_encoding':'nibbles','color_case':'equivalence'}
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, 'base is inconsistent'):
                check_color(encoding,ROOT,temporary,lambda *args: [])

    def test_color_models_match_generator(self):
        spec=importlib.util.spec_from_file_location('color_generate',ROOT/'html-color/generate.py')
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name,text in module.generated().items():
            self.assertEqual((ROOT/'html-color'/name).read_text(),text)

    def test_custom_strcmp_complete_driver_and_decoder(self):
        expected=strcmp_expected()
        self.assertEqual(len(expected),676)
        self.assertEqual(Counter(row[2] for row in expected),{-1:325,0:26,1:325})
        fixture={'elements':[
            {'ident':'left','elements':[{'ident':'letter','value':97},{'ident':'terminator','value':0}]},
            {'ident':'right','elements':[{'ident':'letter','value':99},{'ident':'terminator','value':0}]},
            {'ident':'difference','value':-2},{'ident':'result','value':-1}]}
        self.assertEqual(decode_strcmp(fixture),(97,99,-1))
        bad=copy.deepcopy(fixture)
        bad['elements'][0]['elements'][1]['value']=1
        with self.assertRaisesRegex(ValueError, 'driver assumptions'):
            decode_strcmp(bad)
        bad=copy.deepcopy(fixture)
        bad['elements'][3]['value']=1
        with self.assertRaisesRegex(ValueError, 'result differs'):
            decode_strcmp(bad)

    def test_schedule_complete_sets_and_pairwise_coverage(self):
        data = json.loads((ROOT/'latin-schedules/instances.json').read_text())
        for count, total in ((1, 4), (2, 2), (3, 2)):
            schedules = complete_schedules(count)
            self.assertEqual(len(schedules), total)
            self.assertIn(validate_schedule(data['witnesses'][str(count)]), schedules)
            for matrices in schedules:
                for cols in combinations(range(count+2), 2):
                    self.assertEqual(schedule_coverage(matrices, cols), frozenset(product(range(4), repeat=2)))
                if count >= 2:
                    triples = schedule_coverage(matrices, (1, 2, 3))
                    self.assertEqual(len(triples), 16)
                    self.assertEqual(len(set(product(range(4), repeat=3))-triples), 48)
        first = next(iter(complete_schedules(1)))[0]
        with self.assertRaisesRegex(ValueError, 'Ordered symbol pairs'):
            validate_schedule((first, first))

    def test_schedule_decoder_rejects_moved_compiler_and_unknown_target(self):
        matrices = next(iter(complete_schedules(3)))
        fixture = {'elements': [{'ident': f'l{i}', 'uid': f'l{i}$1'} for i in range(4)] + [
            {'ident': f'day{r}', 'elements': [{'ident': f'computer{c}', 'elements': [
                {'ident': 'compiler', 'value': f'l{c}$1'}, *[
                    {'ident': name, 'value': f'l{matrices[k][r][c]}$1'}
                    for k, name in enumerate(('optimization', 'framework', 'system'))]]}
                    for c in range(4)]} for r in range(4)]}
        self.assertEqual(decode_schedule(fixture, 3), matrices)
        bad = copy.deepcopy(fixture)
        bad['elements'][4]['elements'][0]['elements'][0]['value'] = 'l1$1'
        with self.assertRaisesRegex(ValueError, 'Compiler moved'):
            decode_schedule(bad, 3)
        bad['elements'][4]['elements'][0]['elements'][0]['value'] = 'unknown'
        with self.assertRaisesRegex(ValueError, 'Unknown parameter'):
            decode_schedule(bad, 3)

    def test_schedule_models_match_generator(self):
        spec = importlib.util.spec_from_file_location('schedule_generate', ROOT/'latin-schedules/generate.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        data = json.loads((ROOT/'latin-schedules/instances.json').read_text())
        for name, text in module.generated(data).items():
            self.assertEqual((ROOT/'latin-schedules'/name).read_text(), text)

    def test_transversal_presence_decoding_rejects_bad_evidence(self):
        first, mate = next(iter(orthogonal_pairs(3, True)))
        candidates = transversals(first)
        index = {columns: i for i, (_, columns) in enumerate(candidates)}
        selected = tuple(sorted(index[tuple(row.index(symbol) for row in mate)] for symbol in range(3)))
        fixture = {'elements': [{'ident': 'cover', 'elements': [{'ident': f't{i}'} for i in selected]}]}
        self.assertEqual(transversal_selection(fixture, len(candidates), 3), selected)
        self.assertEqual(decode_cover(first, candidates, selected), mate)
        with self.assertRaisesRegex(ValueError, 'distinct transversals'):
            decode_cover(first, candidates, (selected[0],)*3)
        invalid = copy.deepcopy(fixture)
        invalid['elements'][0]['elements'][0]['value'] = True
        with self.assertRaisesRegex(ValueError, 'plain presence'):
            transversal_selection(invalid, len(candidates), 3)
        invalid = copy.deepcopy(fixture)
        invalid['elements'][0]['elements'][0]['ident'] = 't999'
        with self.assertRaisesRegex(ValueError, 'invalid candidates'):
            transversal_selection(invalid, len(candidates), 3)
        data = json.loads((ROOT/'knuth-mates/instances.json').read_text())['cases']['a']['original']
        with self.assertRaisesRegex(ValueError, 'overlap'):
            decode_cover(data, transversals(data), tuple(range(10)))

    def test_transversal_models_match_generator(self):
        spec = importlib.util.spec_from_file_location('transversal_generate', ROOT/'transversal-mates/generate.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        data = json.loads((ROOT/'knuth-mates/instances.json').read_text())
        for name, text in module.generated(data).items():
            self.assertEqual((ROOT/'transversal-mates'/name).read_text(), text)

    def test_transversal_exact_covers_match_independent_small_pairs(self):
        for n in (2, 3, 4):
            expected = orthogonal_pairs(n)
            for first in latin_squares(n, True):
                result = latin_mates(first)
                self.assertTrue(result['complete'])
                self.assertEqual(result['mates'], {b for a, b in expected
                    if a == first and canonical_mate(b) == b})
        first, _ = next(iter(orthogonal_pairs(3, True)))
        self.assertFalse(latin_mates(first, limit=1)['complete'])
        self.assertFalse(latin_mates(first, seconds=1e-12)['complete'])

    def test_knuth_original_and_driver_coordinates_are_bijective(self):
        data = json.loads((ROOT/'knuth-mates/instances.json').read_text())
        for case, values in data['cases'].items():
            validate_knuth_fixture(values)
            self.assertNotEqual(values['original'], values['normalized'])
            if case != 'e':
                first = tuple(map(tuple, values['original']))
                actual = complete_mates(first)
                expected = {tuple(map(tuple, m)) for m in values['published_mates_original']}
                self.assertEqual(actual, expected)
                reduced = complete_mates(tuple(map(tuple, values['normalized'])))
                self.assertEqual(reduced, {transform_mate(first, mate) for mate in actual})
                self.assertEqual(len(actual), {'a': 2, 'b': 0, 'c': 6, 'd': 0}[case])
        bad = copy.deepcopy(data['cases']['a'])
        bad['published_mates_normalized'][0] = bad['published_mates_normalized'][1]
        with self.assertRaisesRegex(ValueError, 'mapping'):
            validate_knuth_fixture(bad)

    def test_knuth_models_match_generator(self):
        spec = importlib.util.spec_from_file_location('knuth_generate', ROOT/'knuth-mates/generate.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        data = json.loads((ROOT/'knuth-mates/instances.json').read_text())
        for name, text in module.generated(data).items():
            self.assertEqual((ROOT/'knuth-mates'/name).read_text(), text)

    def test_knuth_empty_results_require_consistency_and_every_witness_is_checked(self):
        rows = json.loads((ROOT/'encodings.json').read_text())['encodings']
        negative = next(e for e in rows if e['id'] == 'knuth-mates-b-original')
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, 'base is not consistent'):
                check_knuth_mates(negative, ROOT, temporary, lambda *args: [])
        witnesses = next(e for e in rows if e['id'] == 'knuth-mates-a-original-witnesses')
        def image(square):
            return {'elements': [{'ident': f'r_{r}', 'elements': [
                {'ident': f'c_{c}', 'value': value} for c, value in enumerate(row)]}
                for r, row in enumerate(square)]}
        fixture = json.loads((ROOT/'knuth-mates/instances.json').read_text())['cases']['a']
        expected = sorted(tuple(map(tuple, m)) for m in fixture['published_mates_original'])
        visited = []
        def run(path, label, cap, complete):
            visited.append(label)
            if label == 'consistency':
                return [image(tuple(tuple((r+c) % 10 for c in range(10)) for r in range(10)))]
            return [image(expected[0])] if label == 'witness-0' else []
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, 'fixed published mate'):
                check_knuth_mates(witnesses, ROOT, temporary, run)
        self.assertEqual(visited, ['consistency', 'witness-0', 'witness-1'])

    def test_orthogonal_pair_counts_and_source_normalization(self):
        self.assertEqual(len(orthogonal_pairs(2)), 0)
        self.assertEqual(len(orthogonal_pairs(3)), 72)
        self.assertEqual(len(orthogonal_pairs(3, True)), 1)
        self.assertEqual(len(orthogonal_pairs(4)), 6912)
        self.assertEqual(len(orthogonal_pairs(4, True)), 2)
        first, mate = next(iter(orthogonal_pairs(3, True)))
        self.assertEqual(first, ((0, 1, 2), (1, 2, 0), (2, 0, 1)))
        self.assertEqual(mate, ((0, 2, 1), (1, 0, 2), (2, 1, 0)))
        with self.assertRaisesRegex(ValueError, 'Ordered symbol pairs'):
            validate_pair(first, first, True)
        with self.assertRaisesRegex(ValueError, 'Reduced'):
            validate_latin(mate, True)
        data = json.loads((ROOT/'orthogonal-latin/instances.json').read_text())
        for key, pair in data['witnesses'].items():
            self.assertEqual(len(validate_pair(pair['first'], pair['mate'], True)[0]), int(key))

    def test_orthogonal_decoders_validate_auxiliaries_and_references(self):
        a, b = next(iter(orthogonal_pairs(3, True)))
        def square(name, values):
            return {'ident': name, 'elements': [{'ident': f'r_{r}', 'elements': [
                {'ident': f'c_{c}', 'value': value} for c, value in enumerate(row)]}
                for r, row in enumerate(values)]}
        arithmetic = {'elements': [square('first', a), square('mate', b)] + [
            {'ident': f'code_{r}_{c}', 'value': 3*a[r][c]+b[r][c]} for r in range(3) for c in range(3)]}
        self.assertEqual(decode_pair(arithmetic, 3, 'arithmetic', True), (a, b))
        bad = copy.deepcopy(arithmetic)
        bad['elements'][-1]['value'] += 1
        with self.assertRaisesRegex(ValueError, 'Pair code'):
            decode_pair(bad, 3, 'arithmetic', True)
        refs = {'elements': [{'ident': f's_{i}', 'uid': f's_{i}$1'} for i in range(3)] + [
            {'ident': f'p_{i}_{j}', 'uid': f'p_{i}_{j}$1', 'elements': [
                {'ident': 'first', 'value': f's_{i}$1'}, {'ident': 'second', 'value': f's_{j}$1'}]}
            for i in range(3) for j in range(3)] + [
            {'ident': f'r_{r}', 'elements': [{'ident': f'c_{c}', 'value': f'p_{a[r][c]}_{b[r][c]}$1'}
                                           for c in range(3)]} for r in range(3)]}
        self.assertEqual(decode_pair(refs, 3, 'references', True), (a, b))
        bad = copy.deepcopy(refs)
        bad['elements'][3]['elements'][0]['value'] = 's_1$1'
        with self.assertRaisesRegex(ValueError, 'wrong symbol target'):
            decode_pair(bad, 3, 'references', True)

    def test_orthogonal_models_match_generator(self):
        spec = importlib.util.spec_from_file_location('mols_generate', ROOT/'orthogonal-latin/generate.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        data = json.loads((ROOT/'orthogonal-latin/instances.json').read_text())
        for name, text in module.generated(data).items():
            self.assertEqual((ROOT/'orthogonal-latin'/name).read_text(), text)

    def test_latin_complete_sets_and_reduction(self):
        self.assertEqual([len(latin_squares(n)) for n in (1, 2, 3, 4)], [1, 2, 12, 576])
        self.assertEqual([len(latin_squares(n, True)) for n in (1, 2, 3, 4)], [1, 1, 1, 4])
        for n in (3, 4):
            reduced = {square for square in latin_squares(n)
                       if square[0] == tuple(range(n)) and tuple(row[0] for row in square) == tuple(range(n))}
            self.assertEqual(latin_squares(n, True), reduced)
        self.assertEqual(validate_latin(LATIN_PRINTED, True), LATIN_PRINTED)
        with self.assertRaisesRegex(ValueError, 'column'):
            validate_latin(((0, 1), (0, 1)))
        with self.assertRaisesRegex(ValueError, 'Reduced'):
            validate_latin(((1, 0), (0, 1)), True)

    def test_latin_decoder_rejects_missing_and_multiple_choices(self):
        for kind in ('integers', 'cube'):
            fixture = {'elements': [{'ident': f'r_{r}', 'elements': [
                {'ident': f'c_{c}', **({'value': value} if kind == 'integers' else
                                    {'elements': [{'ident': f'v_{value}'}]})}
                for c, value in enumerate(row)]} for r, row in enumerate(((0, 1), (1, 0)))]}
            self.assertEqual(decode_latin(fixture, 2, kind, True), ((0, 1), (1, 0)))
            bad = copy.deepcopy(fixture)
            bad['elements'][0]['elements'].pop()
            with self.assertRaisesRegex(ValueError, 'cell population'):
                decode_latin(bad, 2, kind)
            bad = copy.deepcopy(fixture)
            first = bad['elements'][0]['elements'][0]
            if kind == 'cube':
                first['elements'].append({'ident': 'v_1'})
            else:
                first['value'] = True
            with self.assertRaises(ValueError):
                decode_latin(bad, 2, kind)

    def test_latin_generated_models_match(self):
        spec = importlib.util.spec_from_file_location('latin_generate', ROOT/'latin-squares/generate.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name, text in module.generated().items():
            self.assertEqual((ROOT/'latin-squares'/name).read_text(), text)

    def test_latin_checker_compares_projections_after_complete_enumeration(self):
        rows = [{'elements': [{'ident': f'r_{r}', 'elements': [
            {'ident': f'c_{c}', 'value': value} for c, value in enumerate(row)]}
            for r, row in enumerate(square)]} for square in latin_squares(3)]
        rows.append(copy.deepcopy(rows[0]))
        calls = []
        def run(path, label, cap, complete):
            calls.append((label, cap, complete))
            return rows if label == 'solutions' else []
        encoding = {'id': 'latin-projection', 'order': 3, 'latin_encoding': 'integers',
                    'latin_case': 'complete', 'enumeration_cap': 64, 'model': 'latin-squares/integers-3.cfr'}
        with tempfile.TemporaryDirectory() as directory:
            check_latin(encoding, ROOT, directory, run)
        self.assertEqual(calls, [('solutions', 64, True), ('duplicate', 2, True)])

    def test_de_bruijn_source_padding_and_lookup(self):
        self.assertEqual(validate_de_bruijn(DE_BRUIJN_MAGIC), DE_BRUIJN_MAGIC)
        chunks = de_bruijn_windows(DE_BRUIJN_MAGIC)
        self.assertEqual(chunks[:4], (32, 48, 24, 44))
        self.assertEqual(chunks[-6:], (30, 15, 7, 3, 1, 0))
        self.assertEqual(de_bruijn_windows((1 << 64)-1)[-6:], (63, 31, 15, 7, 3, 1))
        for invalid in (0, 1 << 63, DE_BRUIJN_MAGIC ^ 1):
            with self.assertRaises(ValueError):
                validate_de_bruijn(invalid)

    def test_de_bruijn_decoder_rejects_changed_windows_and_links(self):
        fixture = {'elements': []}
        # Explicit expected fields: one named position per source bit.
        for i in range(64):
            fields = [{'ident': 'window', 'value': (DE_BRUIJN_MAGIC >> i) & 63}]
            if DE_BRUIJN_MAGIC & (1 << i):
                fields.append({'ident': 'bit'})
            if i < 63:
                fields.append({'ident': 'successor', 'value': f'p{i+1}$1'})
            fixture['elements'].append({'ident': f'p{i}', 'uid': f'p{i}$1', 'elements': fields})
        self.assertEqual(decode_de_bruijn(fixture), DE_BRUIJN_MAGIC)
        bad = copy.deepcopy(fixture)
        bad['elements'][0]['elements'][0]['value'] = 0
        with self.assertRaisesRegex(ValueError, 'Window values'):
            decode_de_bruijn(bad)
        bad = copy.deepcopy(fixture)
        bad['elements'][0]['elements'][-1]['value'] = 'p0$1'
        with self.assertRaisesRegex(ValueError, 'successor chain'):
            decode_de_bruijn(bad)
        encoding = {'id': 'proof', 'de_bruijn_case': 'equivalence', 'model': 'de-bruijn/equivalence.cfr'}
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'one complete window'):
                check_de_bruijn(encoding, ROOT, directory, lambda *args: [])

    def test_de_bruijn_generated_models_match(self):
        spec = importlib.util.spec_from_file_location('de_bruijn_generate', ROOT/'de-bruijn/generate.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name, text in module.generated().items():
            self.assertEqual((ROOT/'de-bruijn'/name).read_text(), text)

    def test_literal_xml_output_and_flow_characterization(self):
        difference_count = 0
        for value in range(65536):
            flags = literal_flags(value)
            self.assertEqual(flags['f1_returns_true'], xml_original(value))
            self.assertEqual(flags['f2_returns_true'], xml_original(value))
            self.assertEqual(flags['f1_returns_false'], not flags['f1_returns_true'])
            self.assertEqual(flags['f2_returns_false'], not flags['f2_returns_true'])
            difference = flow_differs(value)
            self.assertEqual(difference, value < 3872 and not xml_original(value))
            difference_count += difference
        self.assertEqual(difference_count, 3733)
        self.assertTrue(literal_flags(3792)['f1_returns_true'])
        self.assertFalse(literal_flags(3792, True)['f1_returns_true'])
        self.assertTrue(literal_flags(3792, True)['f2_returns_true'])

    def test_literal_xml_decoder_preserves_source_fallthrough(self):
        # Hand-evaluated source state at zero: both f2's false-return and
        # continuation points are true at every stage.
        names = set()
        for i in range(1, 16):
            names.update((f'f1_p{i}_1', f'f1_p{i}_3', f'f2_p{i}_1', f'f2_c{i}_1',
                          f'f2_p{i}_2', f'f2_c{i}_2', f'f2_p{i}_5'))
        names.update(('f1_p16', 'f2_p16', 'f1_returns_false', 'f2_returns_false'))
        fixture = {'elements': [{'ident': name} for name in sorted(names)] +
                   [{'ident': name, 'elements': [{'ident': byte, 'value': 0} for byte in ('high', 'low')]}
                    for name in ('f1_c', 'f2_c')]}
        self.assertEqual(project_smt(fixture), 0)
        bad = copy.deepcopy(fixture)
        bad['elements'] = [item for item in bad['elements'] if item['ident'] != 'f2_p2_1']
        with self.assertRaisesRegex(ValueError, 'Literal SMT point'):
            project_smt(bad)
        bad = copy.deepcopy(fixture)
        bad['elements'][-1]['elements'][-1]['value'] = 1
        with self.assertRaisesRegex(ValueError, 'inputs must agree'):
            project_smt(bad)
        encoding = {'xml_smt_case': 'equivalence', 'model': 'xml-digits/smt-equivalence.cfr',
                    'consistency_model': 'xml-digits/smt-base.cfr'}
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'base must have'):
                check_smt_case(encoding, ROOT, directory, lambda *args: [])

    def test_literal_xml_generated_models_match(self):
        spec = importlib.util.spec_from_file_location('xml_smt_generate', ROOT/'xml-digits/generate-smt.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name, text in module.generated().items():
            self.assertEqual((ROOT/'xml-digits'/name).read_text(), text)

    def test_xml_original_and_optimized_truth_and_mutation(self):
        self.assertEqual(len(xml_inputs()), 149)
        self.assertEqual(xml_inputs() ^ xml_inputs(True), set(range(0x9e6, 0x9f0)))
        for value in range(65536):
            self.assertEqual(xml_original(value), xml_optimized(value)[0])
        for value in (65536, 0x10ffff, 0x80000000, 0xffffffff):
            self.assertFalse(xml_original(value))
            self.assertFalse(xml_optimized(value)[0])
        _, stages = xml_optimized(0)
        self.assertIn('returnFalse', stages[0])
        self.assertTrue(all('reached' not in stage for stage in stages[1:]))

    def test_xml_decoder_rejects_early_return_fallthrough(self):
        # At input zero, the first branch returns false. Later conditions are
        # true as predicates, but no later statement is reached.
        fixture = {'elements': [
            {'ident': 'input', 'elements': [{'ident': f'byte{i}', 'value': 0} for i in range(4)]},
            {'ident': 'optimizedFalse'}]}
        for i in range(15):
            flags = ['below', 'atMost']+(['reached', 'returnFalse'] if i == 0 else [])
            fixture['elements'].append({'ident': f'stage{i}', 'elements': [{'ident': name} for name in flags]})
        self.assertEqual(project_xml(fixture), 0)
        bad = copy.deepcopy(fixture)
        bad['elements'][3]['elements'].append({'ident': 'reached'})
        with self.assertRaisesRegex(ValueError, 'early-return'):
            project_xml(bad)
        bad = copy.deepcopy(fixture)
        bad['elements'][0]['elements'][0]['value'] = True
        with self.assertRaisesRegex(ValueError, 'input byte'):
            project_xml(bad)
        encoding = {'xml_case': 'equivalence', 'model': 'xml-digits/c-equivalence.cfr',
                    'consistency_model': 'xml-digits/c-base.cfr'}
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'base must have'):
                check_xml_case(encoding, ROOT, directory, lambda *args: [])

    def test_xml_generated_models_match(self):
        spec = importlib.util.spec_from_file_location('xml_generate', ROOT/'xml-digits/generate.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name, text in module.generated().items():
            self.assertEqual((ROOT/'xml-digits'/name).read_text(), text)

    def test_fixed_point_full_word_classifiers_and_division_bounds(self):
        for divisor, count in ((2, 32768), (3, 22017)):
            accepted = 0
            for value in range(65536):
                valid = equation_accepts(value, divisor)
                self.assertEqual(valid, fixed_classifier(value, divisor))
                accepted += valid
                fields, negative = division_values(value, divisor)
                mh, ml = fields['magnitudeWhole'], fields['magnitudeFraction']
                qh, ql = fields['quotientWhole'], fields['quotientFraction']
                self.assertTrue(0 <= mh <= 128 and 0 <= qh <= 64)
                self.assertEqual(qh, mh//divisor)
                self.assertEqual(ql, (256*(mh % divisor)+ml)//divisor)
                self.assertEqual(fields['remainder'], (256*(mh % divisor)+ml) % divisor)
                self.assertEqual(negative, value >= 32768)
            self.assertEqual(accepted, count)
        # Check every fraction pair with whole-byte patterns that include wraparound.
        for low_x, low_y in product(range(256), repeat=2):
            for high_x, high_y in ((0, 0), (127, 128), (255, 255)):
                self.assertEqual(add_accepts(256*high_x+low_x, 256*high_y+low_y), low_x+low_y == 256)

    @staticmethod
    def fixed_word_fixture(high, low, ceiling):
        fields = [{'ident': 'whole', 'value': high}, {'ident': 'fraction', 'value': low},
                  {'ident': 'ceilingWhole', 'value': ceiling}]
        if low:
            fields.append({'ident': 'fractional'})
        return {'elements': fields}

    def test_fixed_point_decoder_rejects_wrong_carry_and_signed_zero(self):
        fixture = {'elements': [
            {'ident': 'x', **self.fixed_word_fixture(255, 255, 0)},
            {'ident': 'y', **self.fixed_word_fixture(0, 1, 1)},
            {'ident': 'total', **self.fixed_word_fixture(0, 0, 0)}, {'ident': 'carry'}]}
        self.assertEqual(project_fixed('add', fixture), (65535, 1))
        bad = copy.deepcopy(fixture)
        bad['elements'].pop()
        with self.assertRaisesRegex(ValueError, 'carry'):
            project_fixed('add', bad)
        numbers = {'inputWhole': 255, 'inputFraction': 255, 'divisor': 2,
                   'magnitudeWhole': 0, 'magnitudeFraction': 1,
                   'quotientWhole': 0, 'quotientFraction': 0, 'remainder': 1}
        division = {'elements': [{'ident': name, 'value': value} for name, value in numbers.items()]
                    + [{'ident': 'negative'}, {'ident': 'output', **self.fixed_word_fixture(0, 0, 0)}]}
        self.assertEqual(decode_division(division, 65535, 2), 0)
        bad = copy.deepcopy(division)
        bad['elements'][-1] = {'ident': 'output', **self.fixed_word_fixture(255, 255, 0)}
        with self.assertRaisesRegex(ValueError, 'division result'):
            decode_division(bad, 65535, 2)
        bad = copy.deepcopy(division)
        bad['elements'][4]['value'] = 2
        with self.assertRaisesRegex(ValueError, 'intermediates'):
            decode_division(bad, 65535, 2)

    def test_fixed_point_equivalence_rejects_an_inconsistent_base(self):
        encoding = {'fixed_case': 'add', 'profile': 'equivalence',
                    'model': 'fixed-point/add-equivalence.cfr', 'consistency_model': 'fixed-point/add-base.cfr'}
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'satisfiability: base'):
                check_fixed_case(encoding, ROOT, directory, lambda *args: [])

    def test_fixed_point_generated_models_match(self):
        spec = importlib.util.spec_from_file_location('fixed_generate', ROOT/'fixed-point/generate.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name, text in module.generated().items():
            self.assertEqual((ROOT/'fixed-point'/name).read_text(), text)

    def test_floor_closed_forms_and_negative_boundaries(self):
        from math import floor
        for denominator in range(1, 9):
            for numerator in range(-64, 65):
                x = Fraction(numerator, denominator)
                for n in range(floor(x)-1, floor(x)+2):
                    for letter in 'abc':
                        self.assertTrue(inequality_holds(letter, x, n))
                    self.assertEqual(not inequality_holds('d', x, n), n < x < n+1)
                for divisor in (2, 3):
                    k = floor(x/divisor)
                    self.assertEqual(equation_holds(divisor, x), divisor*k <= x <= divisor*k+1)
        self.assertTrue(additivity_witness(Fraction(-3, 4), Fraction(-1, 4)))
        self.assertFalse(additivity_witness(Fraction(3, 4), Fraction(3, 4)))

    def test_floor_decoder_rejects_corrupt_auxiliaries(self):
        fixture = {'elements': [
            {'ident': 'x', 'elements': [
                {'ident': 'value', 'value': {'type': 'real', 'exact': '-3/4'}},
                {'ident': 'floorValue', 'value': -1},
                {'ident': 'ceilingValue', 'value': 0}]},
            {'ident': 'n', 'value': -1}]}
        self.assertEqual(project_floor('inequality-d', fixture), (Fraction(-3, 4), -1))
        for index, value in ((1, 0), (2, -1), (1, True)):
            bad = copy.deepcopy(fixture)
            bad['elements'][0]['elements'][index]['value'] = value
            with self.assertRaises(ValueError):
                project_floor('inequality-d', bad)
        with self.assertRaises(ValueError):
            project_floor('inequality-a', fixture)
        bad = copy.deepcopy(fixture)
        bad['elements'][0]['elements'].append(bad['elements'][0]['elements'][0])
        with self.assertRaises(ValueError):
            project_floor('inequality-d', bad)

    def test_floor_proofs_require_consistent_base(self):
        encoding = {'id': 'test', 'floor_case': 'inequality-a',
                    'model': 'floor-ceiling/inequality-a-counterexample.cfr',
                    'consistency_model': 'floor-ceiling/inequalities.cfr'}
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'satisfiability for base'):
                check_floor_case(encoding, ROOT, directory, lambda *args: [])

    def test_fixed_point_reference_preserves_signed_division_and_wrap(self):
        self.assertEqual(word_floor(65535), 65280)
        self.assertEqual(word_ceiling(65535), 0)
        self.assertEqual(word_divide(65535, 2), 0)  # -1/2 truncates toward zero.
        self.assertEqual(word_divide(65533, 2), 65535)
        self.assertEqual(word_divide(32768, 2), 49152)

    def test_floor_parity_decoder_checks_negative_integer_decomposition(self):
        def item(name, value, lower, upper):
            return {'ident': name, 'elements': [
                {'ident': 'value', 'value': {'type': 'real', 'exact': value}},
                {'ident': 'floorValue', 'value': lower},
                {'ident': 'ceilingValue', 'value': upper}]}
        fixture = {'elements': [
            {'ident': 'n', 'value': -3}, {'ident': 'quotient', 'value': -2},
            {'ident': 'odd'}, item('half', '-3/2', -2, -1),
            item('upperArgument', '-1', -1, -1), item('lowerArgument', '-2', -2, -2)]}
        self.assertEqual(project_floor('halves-a', fixture, query=False, parity=True), (-3,))
        for change in ('remove-odd', 'quotient'):
            bad = copy.deepcopy(fixture)
            if change == 'remove-odd':
                bad['elements'].pop(2)
            else:
                bad['elements'][1]['value'] = -1
            with self.assertRaisesRegex(ValueError, 'Parity decomposition'):
                project_floor('halves-a', bad, query=False, parity=True)

    def test_sorting_networks_preserve_order_and_duplicates(self):
        for inputs in product(range(-2,3),repeat=4):
            output, _ = evaluate_network(inputs)
            self.assertEqual(output,tuple(sorted(inputs)))
            # Thresholding commutes with the complete comparator circuit.
            for threshold in range(-3,4):
                bits = tuple(int(x > threshold) for x in inputs)
                self.assertEqual(evaluate_network(bits)[0],tuple(int(x > threshold) for x in output))
        for inputs in sorting_probes(32,False):
            self.assertEqual(evaluate_network(inputs)[0],tuple(sorted(inputs)))
        self.assertEqual(len(network_pairs(32)),185)
        self.assertEqual({sum(bits) for bits in sorting_probes(32,True)},set(range(33)))
        mutant = {'id':'sorting-presence-4-broken-counterexample','projection':'sorting-presence-4-broken'}
        self.assertEqual(sorting_expected(mutant),{(1,0,1,0),(0,1,0,1)})
        inputs = tuple(int(i in (0,1,2,4)) for i in range(32))
        self.assertEqual(tuple(i for i,x in enumerate(evaluate_network(inputs,True)[0]) if x),(27,29,30,31))
        self.assertEqual(tuple(i for i,x in enumerate(evaluate_network(inputs)[0]) if x),(28,29,30,31))

    @staticmethod
    def sorting_fixture(presence):
        # Hand-evaluated execution of the published five-comparator circuit.
        values = {'inputs':(1,0,1,0), 'gate0':(1,1), 'gate1':(0,0),
                  'gate2':(0,1), 'gate3':(0,1), 'gate4':(0,1), 'outputs':(0,0,1,1)}
        roots = []
        for name,row in values.items():
            fields = ['low','high'] if name.startswith('gate') else [f'x{i}' for i in range(4)]
            children = [{'ident':field} if presence else {'ident':field,'value':2 if value else -2}
                        for field,value in zip(fields,row) if value or not presence]
            roots.append({'ident':name,'elements':children})
        return {'elements':roots}

    def test_sorting_decoder_rejects_wrong_gates_outputs_and_types(self):
        for presence in (True,False):
            fixture = self.sorting_fixture(presence)
            kind = 'sorting-'+('presence' if presence else 'integers')+'-4'
            self.assertEqual(project_sorting(kind,fixture),(1,0,1,0) if presence else (2,-2,2,-2))
            for target in ('gate1','outputs'):
                bad = copy.deepcopy(fixture)
                obj = next(e for e in bad['elements'] if e['ident']==target)
                if presence:
                    obj['elements'].append({'ident':'high' if target=='gate1' else 'x0'})
                else:
                    obj['elements'][0]['value']=2
                with self.assertRaisesRegex(ValueError,'output'):
                    project_sorting(kind,bad)
            bad = copy.deepcopy(fixture)
            wire = bad['elements'][0]['elements'][0]
            wire['value'] = 1 if presence else True
            with self.assertRaisesRegex(ValueError,'wire type'):
                project_sorting(kind,bad)
            bad = copy.deepcopy(fixture)
            bad['elements'].append(bad['elements'][0])
            with self.assertRaisesRegex(ValueError,'Repeated'):
                project_sorting(kind,bad)

    def test_sorting_probes_reject_a_witness_for_different_inputs(self):
        encoding = {'id':'sorting-presence-4','model':'sorting-networks/presence-4.cfr','projection':'sorting-presence-4'}
        with tempfile.TemporaryDirectory() as directory:
            with patch('verify.invoke',return_value=[self.sorting_fixture(True)]):
                with self.assertRaisesRegex(ValueError,'Fixed sorting input'):
                    check_sorting_probes(Path('unused'),'choco',encoding,1,directory,Path(directory))
            encoding['consistency_model'] = encoding['model']
            with patch('verify.invoke',return_value=[]):
                with self.assertRaisesRegex(ValueError,'inconsistent base'):
                    check_sorting_consistency(Path('unused'),'choco',encoding,1,Path(directory))

    def test_sorting_generation_keeps_supplied_wiring(self):
        spec = importlib.util.spec_from_file_location('sorting_generate',ROOT/'sorting-networks/generate.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        data = json.loads((ROOT/'sorting-networks/instances.json').read_text())
        self.assertEqual(network_pairs(4),((0,2),(1,3),(0,1),(2,3),(1,2)))
        for name,text in module.generated(data).items():
            self.assertEqual((ROOT/'sorting-networks'/name).read_text(),text)

    def test_large_integer_probes_keep_their_exact_values(self):
        import ast
        for value in (0,-2,2**31,2**80,-(2**80+31)):
            text = integer_constant(value)
            tree = ast.parse(text,mode='eval')
            self.assertTrue(all(0 <= node.value <= 1000000000 for node in ast.walk(tree) if isinstance(node,ast.Constant)))
            self.assertEqual(eval(compile(tree,'integer probe','eval'),{'__builtins__':{}}),value)

    def test_minesweeper_components_match_small_complete_truth_tables(self):
        # Fixed physical neighbor masks for a 2-by-3 board, independent of the
        # coordinate traversal used by the component search.
        neighborhoods = (26, 61, 50, 19, 47, 22)
        boards = set()
        for layout in range(64):
            safe = [i for i in range(6) if not layout & (1 << i)]
            for subset in range(1 << len(safe)):
                cells = ['?']*6
                for bit, i in enumerate(safe):
                    if subset & (1 << bit):
                        cells[i] = str((layout & neighborhoods[i]).bit_count())
                boards.add((''.join(cells[:3]), ''.join(cells[3:])))
        for rows in boards:
            expected = {layout for layout in range(64) if all(mark == '?' or
                (not layout & (1 << i) and (layout & neighborhoods[i]).bit_count() == int(mark))
                for i, mark in enumerate(''.join(rows)))}
            analysis = minesweeper_analysis(rows)
            actual = {sum(parts) for parts in product(*(solutions for _, solutions in analysis['components']))}
            self.assertEqual(actual, expected)
            self.assertEqual(analysis['count'], len(expected))
            for index in analysis['hidden']:
                for value in (0, 1):
                    witness = mine_witness(rows, index, value)
                    self.assertEqual(witness is not None, any(bool(mask & (1 << index)) == bool(value) for mask in expected))
                    if witness is not None:
                        self.assertIn(witness, expected)
        self.assertIsNone(minesweeper_analysis(('1',)))
        self.assertEqual(minesweeper_analysis(('0',))['count'], 1)
        self.assertEqual(minesweeper_analysis(('???','???'))['count'], 64)

    def test_minesweeper_source_boards_and_inconsistent_fragment(self):
        data = json.loads((ROOT/'minesweeper/instances.json').read_text())
        for key, case in data['cases'].items():
            analysis = minesweeper_analysis(tuple(case['rows']))
            if key == 'fragment':
                self.assertIsNone(analysis)
                continue
            width = len(case['rows'][0])
            self.assertEqual([divmod(i,width) for i in analysis['safe']], list(map(tuple,case['published_safe'])))
            self.assertEqual(set(analysis['hidden']), set(analysis['safe']) | set(analysis['mines']) | set(analysis['ambiguous']))
            self.assertEqual(sum(len(analysis[n]) for n in ('safe','mines','ambiguous')),len(analysis['hidden']))
        self.assertEqual(minesweeper_analysis(tuple(data['cases']['board4']['rows']))['count'],1)

    def test_minesweeper_decoder_and_probe_guard(self):
        rows = json.loads((ROOT/'minesweeper/instances.json').read_text())['cases']['board4']['rows']
        mask = minesweeper_analysis(tuple(rows))['witness']
        image = {'elements':[{'ident':f'r{r}','elements':[{'ident':f'c{c}'} for c in range(9)
                                                       if mask & (1 << (r*9+c))]} for r in range(9)]}
        self.assertEqual(project('mines-presence-board4',image,[]),(mask,))
        bad = copy.deepcopy(image)
        bad['elements'][0]['elements'].append({'ident':'c0'})
        with self.assertRaisesRegex(ValueError,'revealed clue'):
            project('mines-presence-board4',bad,[])
        bad = copy.deepcopy(image)
        bad['elements'][0]['elements'][0]['value'] = 1
        with self.assertRaisesRegex(ValueError,'plain feature'):
            project('mines-presence-board4',bad,[])
        encoding = {'id':'mines-presence-board4','model':'minesweeper/board4-presence.cfr','projection':'mines-presence-board4'}
        with tempfile.TemporaryDirectory() as directory:
            with patch('verify.invoke',return_value=[]):
                with self.assertRaisesRegex(ValueError,'base consistency'):
                    check_mine_classification(Path('unused'),'choco',encoding,1,directory,Path(directory))
            with patch('verify.invoke',return_value=[image]):
                with self.assertRaisesRegex(ValueError,'Mine probe differs'):
                    check_mine_classification(Path('unused'),'choco',encoding,1,directory,Path(directory))

    def test_minesweeper_generation_retains_all_cells(self):
        spec = importlib.util.spec_from_file_location('mines_generate', ROOT/'minesweeper/generate.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        data = json.loads((ROOT/'minesweeper/instances.json').read_text())
        for name, text in module.generated(data).items():
            self.assertEqual((ROOT/'minesweeper'/name).read_text(),text)

    def test_minesweeper_cnf_reader_rejects_truncated_or_invalid_literals(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'probe.cnf'
            path.write_text('c example\np cnf 3 1\n1 -3 0\n')
            self.assertEqual(mine_dimacs(path),(3,[(1,-3)]))
            for text in ('p cnf 3 2\n1 -3 0\n','p cnf 3 1\n1 -3\n',
                         'p cnf 3 1\n1 -4 0\n','p cnf 3 1\n1 0 -3 0\n'):
                path.write_text(text)
                with self.assertRaisesRegex(ValueError,'clauses'):
                    mine_dimacs(path)

    def test_population_count_decoder_preserves_the_blocked_assignment(self):
        image = {'elements':[{'ident':'b1'},{'ident':'b8'}]}
        self.assertEqual(project('popcount-two-of-eight',image,[]),(1,8))
        with self.assertRaisesRegex(ValueError,'Blocked'):
            project('popcount-two-of-eight-blocked',image,[])
        image['elements'].append({'ident':'b2'})
        with self.assertRaisesRegex(ValueError,'exactly two'):
            project('popcount-two-of-eight',image,[])

    def test_two_bit_adder_presence_and_overflow(self):
        self.assertEqual(two_bit_additions(3), {(0, 3, 3), (1, 2, 3), (2, 1, 3), (3, 0, 3)})
        for a, b, result in two_bit_additions():
            elements = [{'ident': name, 'elements': [{'ident': bit} for mask, bit in ((1, 'low'), (2, 'high'))
                                                    if n & mask]}
                        for name, n in zip(('left', 'right', 'result'), (a, b, result))]
            elements += [{'ident': name} for name, present in (('carry', a & b & 1), ('highXor', (a ^ b) & 2)) if present]
            self.assertEqual(project('adder-gates', {'elements': elements}, []), (a, b, result))
            integer = {'elements': [{'ident': name, 'value': n} for name, n in zip(('left', 'right', 'result'), (a, b, result))]}
            self.assertEqual(project('adder-integers', integer, []), (a, b, result))
            bad = copy.deepcopy(elements)
            if any(e['ident'] == 'carry' for e in bad):
                bad = [e for e in bad if e['ident'] != 'carry']
            else:
                bad.append({'ident': 'carry'})
            with self.assertRaisesRegex(ValueError, 'carry'):
                project('adder-gates', {'elements': bad}, [])
            integer['elements'][2]['value'] = (result+1) % 4
            with self.assertRaisesRegex(ValueError, 'addition'):
                project('adder-integers', integer, [])

    def test_school_equations_domains_and_exact_arithmetic(self):
        modulus = WORD_MODULUS
        expected = {(c, s, s-1) for c in (5, 5+modulus//2) for s in (2, 2+modulus//2)}
        self.assertEqual(school_word_solutions(), expected)
        self.assertEqual(school_linear_solution(), (1, -2, -2))
        def instance(row, names=('circle', 'square', 'triangle')):
            return {'elements': [{'ident': name, 'value': value} for name, value in zip(names, row)]}
        for row in expected:
            self.assertEqual(project('school-unsigned-int', instance(row), []), row)
            signed = tuple(n if n < modulus//2 else n-modulus for n in row)
            self.assertEqual(project('school-signed-int', instance(signed), []), signed)
        with self.assertRaisesRegex(ValueError, 'domain'):
            project('school-unsigned-int', instance((-2147483643, 2, 1)), [])
        with self.assertRaisesRegex(ValueError, 'Ordinary integer equations'):
            project('school-ordinary-int', instance((5+modulus//2, 2, 1)), [])
        with self.assertRaisesRegex(ValueError, 'KLEE export'):
            project('school-klee-q2-int', instance((5+modulus//2, 2, 1)), [])
        real = instance(({'exact': '1'}, {'exact': '-2'}, {'exact': '-2'}), 'xyz')
        self.assertEqual(project('school-linear-real', real, []), (1, -2, -2))
        real['elements'][0]['value']['exact'] = '1000000000000000001/1000000000000000000'
        with self.assertRaisesRegex(ValueError, 'exactly'):
            project('school-linear-real', real, [])
        real['elements'][0]['value'] = 1.0
        with self.assertRaisesRegex(ValueError, 'exact real'):
            project('school-linear-real', real, [])

    def test_school_bits_decoder_checks_auxiliaries_and_signs(self):
        def bit(name):
            return {'ident': name}
        def word(name, n):
            return {'ident': name, 'elements': [bit(f'b{k}') for k in range(32) if n & (1 << k)]}
        def multiply(name, a, b):
            parts = [(i, j) for i in range(32) for j in range(32-i) if (a >> i) & (b >> j) & 1]
            fields = [word('bits', a*b % WORD_MODULUS)]
            fields += [bit(f'p{i}_{j}') for i, j in parts]
            for k in range(33):
                partial = sum(1 << (i+j) for i, j in parts if i+j < k)
                fields.append({'ident': f'carry{k}', 'value': partial >> k})
            return {'ident': name, 'elements': fields}
        def add(name, a, b):
            carries = [k for k in range(33) if ((a % (1 << k)) + (b % (1 << k))) >> k]
            return {'ident': name, 'elements': [bit(f'carry{k}') for k in carries]}
        def circuit(c, s, t):
            cs, ct = c*s % WORD_MODULUS, c*t % WORD_MODULUS
            return {'elements': [word('circle', c), word('square', s), word('triangle', t),
                multiply('cs', c, s), multiply('ct', c, t),
                add('doubleCircle', c, c), add('addSquare', cs, s), add('addCircle', ct, c)]}
        def columns(image):
            image = copy.deepcopy(image)
            for obj in image['elements']:
                if obj['ident'] not in ('cs', 'ct'):
                    continue
                parts = [e for e in obj['elements'] if e['ident'].startswith('p')]
                obj['elements'] = [e for e in obj['elements'] if not e['ident'].startswith('p')]
                by_column = [[] for _ in range(32)]
                for part in parts:
                    i, j = map(int, part['ident'][1:].split('_'))
                    by_column[i+j].append(bit(f'p{i}'))
                obj['elements'] += [{'ident': f'column{k}', 'elements': entries} for k, entries in enumerate(by_column)]
            return image
        for row in school_word_solutions():
            image = circuit(*row)
            self.assertEqual(project('school-unsigned-bits', image, []), row)
            self.assertEqual(project('school-unsigned-columns', columns(image), []), row)
            signed = tuple(n if n < WORD_MODULUS//2 else n-WORD_MODULUS for n in row)
            self.assertEqual(project('school-signed-bits', image, []), signed)
        original = circuit(5+WORD_MODULUS//2, 2, 1)
        with self.assertRaisesRegex(ValueError, 'high bit'):
            project('school-nonnegative-bits', original, [])
        bad = copy.deepcopy(original)
        bad['elements'][3]['elements'].append(bit('p0_0'))
        with self.assertRaisesRegex(ValueError, 'Partial product'):
            project('school-unsigned-bits', bad, [])
        bad = copy.deepcopy(original)
        next(e for e in bad['elements'][3]['elements'] if e['ident'] == 'carry32')['value'] += 1
        with self.assertRaisesRegex(ValueError, 'Product carry'):
            project('school-unsigned-bits', bad, [])
        bad = copy.deepcopy(original)
        bad['elements'][5]['elements'].append(bit('carry0'))
        with self.assertRaisesRegex(ValueError, 'Adder carry'):
            project('school-unsigned-bits', bad, [])
        bad = copy.deepcopy(original)
        bad['elements'][0]['elements'].append(bit('b32'))
        with self.assertRaisesRegex(ValueError, 'Unknown word bit'):
            project('school-unsigned-bits', bad, [])
        bad = columns(original)
        next(e for e in bad['elements'][3]['elements'] if e['ident'] == 'column0')['elements'].append(bit('p1'))
        with self.assertRaisesRegex(ValueError, 'column changed'):
            project('school-unsigned-columns', bad, [])

    def test_school_generated_models_are_reproducible(self):
        spec = importlib.util.spec_from_file_location('school_generate', ROOT/'school-equations/generate.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name, text in module.generated().items():
            self.assertEqual((ROOT/'school-equations'/name).read_text(), text)

    def test_consecutive_sums_include_the_trivial_answer(self):
        self.assertEqual(consecutive_sums(15), {(15, 1), (7, 2), (4, 3), (1, 5)})
        self.assertEqual(len(consecutive_sums(1050)), 12)
        self.assertIn((1050, 1), consecutive_sums(1050))
        self.assertIn((13, 35), consecutive_sums(1050))
        self.assertEqual(consecutive_sums(1), {(1, 1)})

    def test_consecutive_decoder_rejects_gaps_and_repetition(self):
        def image(terms):
            return {'elements': [{'ident': 'terms', 'value': n} for n in terms]}
        self.assertEqual(project('consecutive-set-15', image([6, 4, 5]), []), (4, 3))
        with self.assertRaisesRegex(ValueError, 'gaps'):
            project('consecutive-set-15', image([3, 5, 7]), [])
        with self.assertRaisesRegex(ValueError, 'distinct'):
            project('consecutive-set-15', image([5, 5, 5]), [])
        with self.assertRaisesRegex(ValueError, 'nonpositive'):
            project('consecutive-set-15', image(range(6)), [])
        with self.assertRaisesRegex(ValueError, 'excludes one-term'):
            project('consecutive-source-15', {'elements': [{'ident': 'first', 'value': 15}, {'ident': 'terms', 'value': 1}]}, [])

    def test_coin_count_recursion_and_dynamic_programming_agree(self):
        self.assertEqual(len(coin_sums()), coin_sum_count())
        self.assertEqual(coin_sum_count(), 73682)
        self.assertIn((3, 1, 1, 0, 2, 1, 1, 0), coin_sums())
        for counts in coin_sums():
            self.assertEqual(sum(n*v for n, v in zip(counts, COIN_VALUES)), 200)
        counts = (3, 1, 1, 0, 2, 1, 1, 0)
        explicit = {'elements': [{'ident': f'p{value}', 'value': n} for value, n in zip(COIN_VALUES, counts)]}
        coins = {'elements': [{'ident': f'p{value}'} for value, n in zip(COIN_VALUES, counts) for _ in range(n)]}
        self.assertEqual(project('coin-sums-counts', explicit, []), counts)
        self.assertEqual(project('coin-sums-multiplicity', coins, []), counts)
        explicit['elements'][0]['value'] = -197
        with self.assertRaisesRegex(ValueError, 'total 200'):
            project('coin-sums-counts', explicit, [])

    def test_tomography_observed_and_ignored_pixels(self):
        data = json.loads((ROOT/'tomography/instance.json').read_text())
        for angles in (3, 4):
            self.assertEqual(tomography_readings(data['witness'], angles), data['cases'][str(angles)]['vectors'])
            # Check every input pixel's detector contribution, including pixels
            # overwritten by collisions; this covers the whole linear transform.
            for index in range(121):
                single = [''.join('*' if r*11+c == index else ' ' for c in range(11)) for r in range(11)]
                expected = [[ray.count(index) for ray in angle] for angle in data['cases'][str(angles)]['rays']]
                self.assertEqual(tomography_readings(single, angles), expected)
            changed = list(data['witness'])
            changed[-1] = '*'*11
            changed = [row[:-1]+'*' for row in changed]
            self.assertEqual(tomography_readings(changed, angles), data['cases'][str(angles)]['vectors'])
            changed[0] = changed[0][:4]+' '+changed[0][5:]
            self.assertNotEqual(tomography_readings(changed, angles), data['cases'][str(angles)]['vectors'])
        with self.assertRaisesRegex(ValueError, '11-by-11'):
            tomography_readings(['*'], 4)

    def test_tomography_decoder_does_not_hide_border_or_invalid_pixels(self):
        data = json.loads((ROOT/'tomography/instance.json').read_text())
        instance = {'elements': [{'ident': f'r{r}', 'elements': [{'ident': f'c{c}'}
                                 for c, mark in enumerate(row) if mark == '*']}
                                for r, row in enumerate(data['witness'])]}
        self.assertEqual(project('tomography-4-witness', instance, []), ())
        with self.assertRaisesRegex(ValueError, 'changes only ignored'):
            project('tomography-3-alternative', instance, [])
        border = copy.deepcopy(instance)
        border['elements'][-1]['elements'].append({'ident': 'c10'})
        self.assertEqual(project('tomography-4-border', border, []), ())
        with self.assertRaisesRegex(ValueError, 'Supplied tomography image changed'):
            project('tomography-4-witness', border, [])
        bad = copy.deepcopy(instance)
        bad['elements'][0]['elements'].pop()
        with self.assertRaisesRegex(ValueError, 'detector readings'):
            project('tomography-4', bad, [])
        bad = copy.deepcopy(instance)
        bad['elements'][-1]['elements'].append({'ident': 'c11'})
        with self.assertRaisesRegex(ValueError, 'Unknown tomography pixel'):
            project('tomography-4', bad, [])

    def test_crossword_scanning_and_published_fill(self):
        self.assertEqual(crossword_slots(['**', '**']), (
            ('h0', ((0, 0), (0, 1))), ('h1', ((1, 0), (1, 1))),
            ('v0', ((0, 0), (1, 0))), ('v1', ((0, 1), (1, 1)))))
        self.assertEqual(crossword_slots(['* *']), ())
        self.assertEqual(validate_crossword(('ab', 'cd'), ['**', '**'], {'ab', 'cd', 'ac', 'bd'}),
                         ('ab', 'cd', 'ac', 'bd'))
        with self.assertRaisesRegex(ValueError, 'repeats'):
            validate_crossword(('ab', 'ba'), ['**', '**'], {'ab', 'ba'})
        with self.assertRaisesRegex(ValueError, 'outside the dictionary'):
            validate_crossword(('ab', 'cd'), ['**', '**'], {'ab', 'cd', 'ac'})
        with self.assertRaisesRegex(ValueError, 'blocked cells'):
            validate_crossword(('ab', 'cd'), ['* ', '**'], {'ab', 'cd', 'ac', 'bd'})
        data = json.loads((ROOT/'crossword/instance.json').read_text())
        self.assertEqual(len(data['words']), len(set(data['words'])))
        self.assertIn('mr|mr', data['words'])
        for case in data['cases'].values():
            slots = crossword_slots(case['pattern'])
            self.assertEqual({cell for _, cells in slots for cell in cells},
                             {(r, c) for r, row in enumerate(case['pattern']) for c, mark in enumerate(row) if mark == '*'})
        case = data['cases']['british']
        self.assertEqual(validate_crossword(case['witness'], case['pattern'], set(data['words']))[:3],
                         ('spur', 'stimulated', 'congratulations'))

    def test_crossword_decoder_checks_shared_characters(self):
        data = json.loads((ROOT/'crossword/instance.json').read_text())
        case = data['cases']['british']
        rows = case['witness']
        cells = [{'ident': f'c{r}_{c}', 'value': letter} for r, row in enumerate(rows)
                 for c, letter in enumerate(row) if letter != ' ']
        entries = [{'ident': name, 'elements': [{'ident': 'text', 'value': ''.join(rows[r][c] for r, c in cells)}]}
                   for name, cells in crossword_slots(case['pattern'])]
        instance = {'elements': cells+entries}
        self.assertEqual(project('crossword-british-witness', instance, []), ())
        mismatch = copy.deepcopy(instance)
        mismatch['elements'][-1]['elements'][0]['value'] = 'teacher'
        with self.assertRaisesRegex(ValueError, 'does not match'):
            project('crossword-british', mismatch, [])
        multi = copy.deepcopy(instance)
        multi['elements'][0]['value'] = 'sp'
        with self.assertRaisesRegex(ValueError, 'not one character'):
            project('crossword-british', multi, [])
        integer_cells = [dict(cell, value=ord(cell['value'])) for cell in cells]
        integer_entries = []
        for name, positions in crossword_slots(case['pattern']):
            word = ''.join(rows[r][c] for r, c in positions)
            choices = [w for w in data['words'] if len(w) == len(word)]
            integer_entries.append({'ident': name, 'elements': [
                {'ident': 'index', 'value': choices.index(word)},
                *[{'ident': f'l{i}', 'value': ord(letter)} for i, letter in enumerate(word)]]})
        integer_instance = {'elements': integer_cells+integer_entries}
        self.assertEqual(project('crossword-british-ascii-witness', integer_instance, []), ())
        wrong_index = copy.deepcopy(integer_instance)
        wrong_index['elements'][-1]['elements'][0]['value'] = -1
        with self.assertRaisesRegex(ValueError, 'dictionary index differs'):
            project('crossword-british-ascii', wrong_index, [])
        wrong_letter = copy.deepcopy(integer_instance)
        wrong_letter['elements'][-1]['elements'][1]['value'] = ord('z')
        with self.assertRaisesRegex(ValueError, 'character field differs'):
            project('crossword-british-ascii', wrong_letter, [])

    def test_menage_labeled_seats_parity_and_ring_closure(self):
        for couples, count in ((1, 0), (2, 0), (3, 6), (4, 48), (5, 1560)):
            fixed = menage_seatings(couples)
            self.assertEqual(len(fixed), count)
            swapped = {tuple((1-sex, pair) for sex, pair in seats) for seats in fixed}
            self.assertEqual(menage_seatings(couples, True), fixed | swapped)
            for seating in fixed | swapped:
                validate_menage_seating(seating, couples, True)
        # Independent brute-force people permutations for the smallest SAT case.
        people = tuple((sex, pair) for sex in (0, 1) for pair in range(3))
        brute = {row for row in permutations(people)
                 if all(row[i][0] != row[(i+1) % 6][0] and row[i][1] != row[(i+1) % 6][1]
                        for i in range(6))}
        self.assertEqual(menage_seatings(3, True), brute)
        # All internal edges are legal; only the closing edge joins spouses.
        with self.assertRaisesRegex(ValueError, 'neighbors'):
            validate_menage_seating(((0, 0), (1, 2), (0, 1), (1, 3), (0, 2), (1, 1), (0, 3), (1, 0)), 4)

    def test_menage_decoder_distinguishes_both_counting_conventions(self):
        seating = next(iter(menage_seatings(3)))
        elements = [{'ident': f'c{i}', 'uid': f'pair{i}'} for i in range(3)]
        elements += [{'ident': f'p{i}', 'uid': f'place{i}', 'elements': [
            {'ident': 'man', 'value': f'pair{seating[2*i][1]}'},
            {'ident': 'woman', 'value': f'pair{seating[2*i+1][1]}'},
            {'ident': 'following', 'value': f'place{(i+1) % 3}'}]} for i in range(3)]
        instance = {'elements': elements}
        self.assertEqual(project('menage-3', instance, []), seating)
        swapped = copy.deepcopy(instance)
        swapped['elements'].append({'ident': 'womanFirst'})
        self.assertEqual(project('menage-3-both', swapped, []), tuple((1-sex, pair) for sex, pair in seating))
        with self.assertRaisesRegex(ValueError, 'Unexpected ménage sex swap'):
            project('menage-3', swapped, [])
        broken = copy.deepcopy(instance)
        broken['elements'][-1]['elements'][-1]['value'] = 'place1'
        with self.assertRaisesRegex(ValueError, 'ring changed'):
            project('menage-3', broken, [])
        repeated = copy.deepcopy(instance)
        repeated['elements'][4]['elements'][0]['value'] = repeated['elements'][3]['elements'][0]['value']
        with self.assertRaisesRegex(ValueError, 'missing or repeated'):
            project('menage-3', repeated, [])

    def test_golf_coverage_requires_all_witnesses_and_exhaustion(self):
        schedules = sorted(small_golf_schedules(2, 2, 3, False))
        encoding = {'id': 'golf-2-2-3-free', 'model': 'social-golfer/2-2-3-free.cfr',
                    'projection': 'golf-2-2-3-free'}
        with tempfile.TemporaryDirectory() as directory:
            def check():
                check_golf_cover(None, 'alloy', encoding, set(schedules), 1, directory, Path(directory))

            # The first six SAT answers alone are insufficient: an additional
            # query must exclude all six partitions and conclude UNSAT.
            with patch('verify.invoke', side_effect=[[object()] for _ in schedules]+[[]]) as solve, \
                    patch('verify.project', side_effect=schedules):
                check()
                self.assertEqual(solve.call_count, len(schedules)+1)
                self.assertFalse(solve.call_args_list[0].kwargs['complete'])
                self.assertEqual(solve.call_args.args[4], 2)
            with patch('verify.invoke', side_effect=[[object()] for _ in range(len(schedules)+1)]), \
                    patch('verify.project', side_effect=schedules):
                with self.assertRaisesRegex(ValueError, 'outside the complete reference set'):
                    check()
            with patch('verify.invoke', return_value=[]):
                with self.assertRaisesRegex(ValueError, 'lacks a valid witness'):
                    check()
            with patch('verify.invoke', return_value=[object()]), \
                    patch('verify.project', return_value=schedules[-1]):
                with self.assertRaisesRegex(ValueError, 'lacks a valid witness'):
                    check()

    def test_golf_partitions_and_partner_bound(self):
        weeks = (((1, 2), (3, 4)), ((1, 3), (2, 4)), ((1, 4), (2, 3)))
        self.assertEqual(small_golf_schedules(2, 2, 3), {weeks})
        self.assertEqual(small_golf_schedules(2, 2, 3, False), set(permutations(weeks)))
        self.assertFalse(small_golf_schedules(2, 2, 4))
        for schedule in permutations(weeks):
            validate_golf_schedule(schedule, 2, 2, 3, False)
        with self.assertRaisesRegex(ValueError, 'pair meets more than once'):
            validate_golf_schedule((weeks[0], weeks[1], weeks[0]), 2, 2, 3, False)
        with self.assertRaisesRegex(ValueError, 'missing or repeated'):
            validate_golf_schedule((((1, 2), (2, 4)), *weeks[1:]), 2, 2, 3, False)
        cases = json.loads((ROOT/'social-golfer/instances.json').read_text())['cases']
        for key in ('5-4-5', '7-3-9'):
            case = cases[key]
            validate_golf_schedule(case['witness'], case['groups'], case['players_per_group'], case['weeks'])

    def test_golf_decoder_checks_membership_and_object_identity(self):
        def instance(schedule):
            size = sum(len(group) for group in schedule[0])
            elements = [{'ident': f'p_{i - 1}', 'uid': f'person{i}', 'elements': [{'ident': 'rank', 'value': i}]}
                        for i in range(1, size+1)]
            for week, row in enumerate(schedule, 1):
                groups = []
                for group, occupants in enumerate(row, 1):
                    seats = [{'ident': f's_{j - 1}', 'value': f'person{p}'} for j, p in enumerate(occupants, 1)]
                    members = [{'ident': 'members', 'value': f'person{p}'} for p in occupants]
                    groups.append({'ident': f'g_{group - 1}', 'uid': f'week{week}group{group}', 'elements': seats+members})
                elements.append({'ident': f'w_{week - 1}', 'uid': f'week{week}', 'elements':
                                 [{'ident': 'index', 'value': week-1}] + groups})
            return {'elements': elements}

        schedule = next(iter(small_golf_schedules(2, 2, 3)))
        valid = instance(schedule)
        self.assertEqual(project('golf-2-2-3', valid, []), schedule)
        mismatched = copy.deepcopy(valid)
        mismatched['elements'][4]['elements'][1]['elements'][-1]['value'] = 'person3'
        with self.assertRaisesRegex(ValueError, 'membership does not match'):
            project('golf-2-2-3', mismatched, [])
        reused = copy.deepcopy(valid)
        reused['elements'][5]['elements'][1]['uid'] = 'week1group1'
        with self.assertRaisesRegex(ValueError, 'group identity is reused'):
            project('golf-2-2-3', reused, [])
        reverse = tuple(tuple(tuple(reversed(group)) for group in reversed(week)) for week in schedule)
        self.assertEqual(project('golf-2-2-3-free', instance(reverse), []), schedule)
        with self.assertRaisesRegex(ValueError, 'symmetry order changed'):
            project('golf-2-2-3', instance(reverse), [])
        case = json.loads((ROOT/'social-golfer/instances.json').read_text())['cases']['7-3-9']
        self.assertEqual(project('golf-7-3-9-witness', instance(case['witness']), []), ())

    def test_stable_matching_search_against_small_permutations(self):
        # Every preference profile for two pairs; also varied three-pair profiles.
        profiles = [(rows[:2], rows[2:]) for rows in product(tuple(permutations(range(2))), repeat=4)]
        import random
        randomizer = random.Random(0)
        for _ in range(48):
            rows = [tuple(randomizer.sample(range(3), 3)) for _ in range(6)]
            profiles.append((rows[:3], rows[3:]))
        for men, women in profiles:
            size, expected = len(men), set()
            for matching in permutations(range(size)):
                if not any(men[m].index(w) < men[m].index(matching[m])
                           and women[w].index(m) < women[w].index(matching.index(w))
                           for m in range(size) for w in range(size)):
                    expected.add(matching)
            self.assertEqual(stable_matchings(men, women), expected)
        self.assertEqual(stable_matchings(((0, 1), (1, 0)), ((1, 0), (0, 1))), {(0, 1), (1, 0)})

    def test_matching_decoders_validate_both_spouses_and_ranks(self):
        data = json.loads((ROOT/'stable-marriage/instance.json').read_text())
        matching = (8, 2, 3, 5, 9, 1, 6, 4, 7, 0)
        self.assertEqual(stable_matchings(data['men_preferences'], data['women_preferences']), {matching})
        validate_stable_matching(matching, data['men_preferences'], data['women_preferences'])
        with self.assertRaisesRegex(ValueError, 'blocking pair'):
            validate_stable_matching(tuple(range(10)), data['men_preferences'], data['women_preferences'])
        elements = []
        for i, man in enumerate(data['men']):
            elements.append({'ident': man, 'uid': f'm{i}', 'elements': [
                {'ident': 'wife', 'value': f'w{matching[i]}'},
                {'ident': 'rank', 'value': data['men_preferences'][i].index(matching[i])}]})
        for i, woman in enumerate(data['women']):
            husband = matching.index(i)
            elements.append({'ident': woman, 'uid': f'w{i}', 'elements': [
                {'ident': 'husband', 'value': f'm{husband}'},
                {'ident': 'rank', 'value': data['women_preferences'][i].index(husband)}]})
        instance = {'elements': elements}
        self.assertEqual(project('marriage-references', instance, []), matching)
        wrong_rank = copy.deepcopy(instance)
        wrong_rank['elements'][0]['elements'][1]['value'] = 0
        with self.assertRaisesRegex(ValueError, 'partner rank changed'):
            project('marriage-references', wrong_rank, [])
        nonreciprocal = copy.deepcopy(instance)
        nonreciprocal['elements'][10]['elements'][0]['value'] = 'm0'
        with self.assertRaisesRegex(ValueError, 'not reciprocal'):
            project('marriage-references', nonreciprocal, [])
        presence = {'elements': [{'ident': man, 'elements': [{'ident': data['women'][matching[i]]}]}
                                 for i, man in enumerate(data['men'])]}
        self.assertEqual(project('marriage-presence', presence, []), matching)
        repeated = copy.deepcopy(presence)
        repeated['elements'][1]['elements'] = repeated['elements'][0]['elements']
        with self.assertRaisesRegex(ValueError, 'not a bijection'):
            project('marriage-presence', repeated, [])

    def test_dependency_search_and_decoder(self):
        possible = tuple(combinations(range(4), 2))
        for mask in range(1 << len(possible)):
            edges = [e for i, e in enumerate(possible) if mask & (1 << i)]
            expected = {p for p in permutations(range(4)) if all(p.index(a) < p.index(b) for a, b in edges)}
            self.assertEqual(topological_orders(4, edges), expected)
        self.assertFalse(topological_orders(3, [(0, 1), (1, 2), (2, 0)]))
        data = json.loads((ROOT/'dependency-order/instance.json').read_text())
        order = (5, 7, 1, 3, 0, 4, 6, 2)
        self.assertIn(order, topological_orders(data['vertices'], data['before']))
        instance = {'elements': [{'ident': f't{i}', 'uid': f'task{i}', 'elements': [
            {'ident': 'position', 'value': order.index(i)}] + [
            {'ident': f't{i}__needs', 'value': f'task{a}'} for a, b in data['before'] if b == i]
        } for i in range(8)]}
        self.assertEqual(project('dependency-order', instance, []), order)
        collision = copy.deepcopy(instance)
        collision['elements'][0]['elements'][0]['value'] = order.index(1)
        with self.assertRaisesRegex(ValueError, 'share a position'):
            project('dependency-order', collision, [])
        reverse = copy.deepcopy(instance)
        for e in reverse['elements']:
            e['elements'][0]['value'] = 7-e['elements'][0]['value']
        with self.assertRaisesRegex(ValueError, 'prerequisite follows'):
            project('dependency-order', reverse, [])

    def test_circuit_truth_table_fault_simulation_and_minimum_suites(self):
        for i in range(32):
            signals = circuit_signals(i)
            # Independent arithmetic specification: the network multiplies
            # the two-bit x input by the three-bit y input.
            self.assertEqual(sum(signals[f'z{b+1}'] << b for b in range(5)), (i & 3)*(i >> 2))

        def packed(stuck=None):
            # Evaluate all inputs together using bitwise integer operations,
            # independently of the scalar Boolean evaluator.
            values = {name: sum(1 << i for i in range(32) if i & (1 << bit))
                      for bit, name in enumerate(CIRCUIT_INPUTS)}
            for name, op, a, b in CIRCUIT_GATES:
                if stuck is not None and name == stuck[0]:
                    values[name] = (1 << 32)-1 if stuck[1] else 0
                elif op == 'and':
                    values[name] = values[a] & values[b]
                elif op == 'or':
                    values[name] = values[a] | values[b]
                else:
                    values[name] = values[a] ^ values[b]
            return values

        correct = packed()
        actual = circuit_coverage(True)
        for gate_index, gate in enumerate(CIRCUIT_OUTPUTS):
            for stuck in (0, 1):
                faulty, detected = packed((gate, stuck)), 0
                for output in CIRCUIT_OUTPUTS[:5]:
                    detected |= correct[output] ^ faulty[output]
                for i in range(32):
                    self.assertEqual(bool(actual[i] & (1 << (2*gate_index+stuck))), bool(detected & (1 << i)))
        self.assertNotEqual(circuit_coverage(), actual)
        # For each fault, even selecting every input that fails to detect it
        # cannot meet the activation requirements. Monotonicity then proves
        # equivalence for all suites, without enumerating 2**32 subsets.
        activation = circuit_coverage()
        for fault in range(30):
            covered = 0
            for i, mask in enumerate(actual):
                if not mask & (1 << fault):
                    covered |= activation[i]
            self.assertNotEqual(covered, (1 << 30)-1)
        expected = {(15, i, 27) for i in (17, 19, 21, 23)}
        self.assertEqual(minimum_circuit_suites(), expected)
        self.assertEqual(minimum_circuit_suites(True), expected)
        instance = {'elements': [{'ident': f't{i}', 'elements': [
            {'ident': name} for name, value in circuit_signals(i).items() if value
        ]} for i in (15, 17, 27)]}
        for kind in ('circuit-activation', 'circuit-observable'):
            self.assertEqual(project(kind, instance, []), (15, 17, 27))
        symbolic = {'elements': [dict(e, ident='trials', uid=f'trial{i}')
                                 for i, e in enumerate(instance['elements'])]}
        self.assertEqual(project('circuit-symbolic', symbolic, []), (15, 17, 27))
        duplicated = copy.deepcopy(symbolic)
        duplicated['elements'][1]['elements'] = duplicated['elements'][0]['elements']
        with self.assertRaisesRegex(ValueError, 'repeats an input'):
            project('circuit-symbolic', duplicated, [])
        wrong_gate = copy.deepcopy(instance)
        wrong_gate['elements'][0]['elements'] = [e for e in wrong_gate['elements'][0]['elements'] if e['ident'] != 'q']
        with self.assertRaisesRegex(ValueError, 'gate value is wrong'):
            project('circuit-activation', wrong_gate, [])
        missing_test = copy.deepcopy(instance)
        missing_test['elements'].pop()
        with self.assertRaisesRegex(ValueError, 'misses a coverage obligation'):
            project('circuit-observable', missing_test, [])

    def test_balanced_groups_reject_conflicts_and_repeated_people(self):
        data = json.loads((ROOT / 'balanced-groups/instance.json').read_text())
        groups, edges = data['book_witness'], data['conflicts']
        canonical = validate_balanced_groups(groups, edges)
        self.assertEqual(validate_balanced_groups(list(reversed(groups)), edges), canonical)
        repeated = copy.deepcopy(groups)
        repeated[0][0] = repeated[1][0]
        with self.assertRaisesRegex(ValueError, 'missing or repeated'):
            validate_balanced_groups(repeated, edges)
        incompatible = copy.deepcopy(groups)
        incompatible[1][1], incompatible[2][1] = incompatible[2][1], incompatible[1][1]
        with self.assertRaisesRegex(ValueError, 'Incompatible people'):
            validate_balanced_groups(incompatible, edges)
        people = [{'ident': f'p{i}', 'uid': f'person{i}', 'elements': [
            {'ident': f'p{i}__avoids', 'value': f'person{b}'} for a, b in edges if a == i
        ]} for i in range(16)]
        instances = [{'ident': 'groups', 'uid': f'group{i}', 'elements': [
            {'ident': 'members', 'value': f'person{p}'} for p in group
        ]} for i, group in enumerate(groups)]
        instance = {'elements': people + instances}
        self.assertEqual(project('balanced-groups', instance, []), ())
        missing_edge = copy.deepcopy(instance)
        missing_edge['elements'][0]['elements'].pop()
        with self.assertRaisesRegex(ValueError, 'Incompatible-person references changed'):
            project('balanced-groups', missing_edge, [])
        duplicated_member = copy.deepcopy(instance)
        duplicated_member['elements'][-1]['elements'][0]['value'] = 'person0'
        with self.assertRaisesRegex(ValueError, 'missing or repeated'):
            project('balanced-groups', duplicated_member, [])

    def test_register_minimum_and_decoder_reject_conflicts(self):
        data = json.loads((ROOT / 'register-allocation/instance.json').read_text())
        self.assertEqual(register_minimum(data['live_sets']), 10)
        validate_register_assignment(REGISTER_WITNESS, 10, data['live_sets'])
        for index, value in ((0, 4), (4, REGISTER_WITNESS[6])):
            bad = list(REGISTER_WITNESS)
            bad[index] = value
            with self.assertRaises(ValueError):
                validate_register_assignment(bad, 10, data['live_sets'])

        instance = {'elements': [
            {'ident': name, 'uid': f'reg{i}'} for i, name in enumerate(data['registers'][:10])
        ] + [
            {'ident': f'v{i}', 'uid': f'var{i}', 'elements': [
                {'ident': 'reg', 'value': f'reg{register}'}]}
            for i, register in enumerate(REGISTER_WITNESS, 1)
        ] + [
            {'ident': f'p{i}', 'elements': [
                {'ident': f'p{i}__vars', 'value': f'var{v}'} for v in live]}
            for i, live in enumerate(data['live_sets'])
        ] + [{'ident': 'registerCount', 'value': 10}]}
        self.assertEqual(project('registers', instance, []), 10)
        bad_target = copy.deepcopy(instance)
        bad_target['elements'][14]['elements'][0]['value'] = f'reg{REGISTER_WITNESS[6]}'
        with self.assertRaisesRegex(ValueError, 'Simultaneous variables share'):
            project('registers', bad_target, [])
        bad_live = copy.deepcopy(instance)
        bad_live['elements'][26]['elements'].pop()
        with self.assertRaisesRegex(ValueError, 'Live set changed'):
            project('registers', bad_live, [])
        unavailable = copy.deepcopy(instance)
        unavailable['elements'][14]['elements'][0]['value'] = 'reg10'
        with self.assertRaisesRegex(ValueError, 'unavailable register'):
            project('registers', unavailable, [])

    def test_jump_layout_and_source_distinction(self):
        optimum = (2, 2, 2, 5, 5)
        self.assertEqual(jump_layout(optimum),
                         ((0, 66, 149, 163, 218), (83, 69, -97, -218, -134)))
        self.assertEqual(jump_solutions(source=True), {optimum})
        # Each of the first three jumps can independently use the longer form;
        # the two backward jumps cannot use the short form in any layout.
        self.assertEqual(jump_solutions(),
                         {prefix + (5, 5) for prefix in product((2, 5), repeat=3)})
        self.assertEqual({s for s in jump_solutions() if sum(s) == 16}, {optimum})

    def test_jump_decoder_checks_next_instruction_and_reference_targets(self):
        def jump(size, start, destination):
            return {'ident': 'jump', 'elements':
                    [{'ident': name, 'value': value} for name, value in
                     zip(('size', 'start', 'destination', 'offset'),
                         (size, start, destination, destination-start-size))]
                    + ([{'ident': 'short'}] if size == 2 else [])}

        for offset in (-128, 127):
            probe = jump(2, 200, 202+offset)
            probe['ident'] = 'probe'
            self.assertEqual(project('jumps-boundary', {'elements': [probe]}, []), offset)
        for offset in (-129, 128):
            probe = jump(2, 200, 202+offset)
            probe['ident'] = 'probe'
            with self.assertRaisesRegex(ValueError, 'Short jump is out of range'):
                project('jumps-boundary', {'elements': [probe]}, [])

        sizes = (2, 2, 2, 5, 5)
        starts = (0, 66, 149, 163, 218)
        instance = {'elements': [
            {'ident': f'b{i+1}', 'uid': f'block{i}', 'elements': [
                {'ident': 'body', 'value': body}, {'ident': 'start', 'value': starts[i]},
                {'ident': 'target', 'value': f'block{target}'},
                jump(size, starts[i]+body, starts[target])
            ]} for i, (body, target, size) in enumerate(zip(JUMP_BODIES, JUMP_TARGETS, sizes))
        ] + [{'ident': 'totalSize', 'value': 16}]}
        self.assertEqual(project('jumps-relative', instance, []), sizes)
        wrong_offset = copy.deepcopy(instance)
        wrong_offset['elements'][2]['elements'][3]['elements'][3]['value'] = -95
        with self.assertRaisesRegex(ValueError, 'relative to the next instruction'):
            project('jumps-relative', wrong_offset, [])
        wrong_target = copy.deepcopy(instance)
        wrong_target['elements'][2]['elements'][2]['value'] = 'block0'
        with self.assertRaisesRegex(ValueError, 'Block layout or destination changed'):
            project('jumps-relative', wrong_target, [])

    def test_expression_dynamic_program_against_small_exhaustive_search(self):
        for size in range(1, 6):
            labels = tuple(range(1, size+1))
            shapes = expression_shapes(labels)
            catalan = comb(2*(size-1), size-1)//size
            self.assertEqual(len(set(shapes)), catalan)
            actual = Counter()
            for shape in shapes:
                self.assertEqual(shape_leaves(shape), labels)
                for operations in product('+-*', repeat=size-1):
                    def text(node):
                        if type(node) is int:
                            return str(node)
                        split = max(shape_leaves(node[0]))
                        return '(' + text(node[0]) + operations[split-1] + text(node[1]) + ')'
                    # Generated only from small integer literals and these three
                    # operators: Python independently evaluates the arithmetic.
                    actual[eval(text(shape), {'__builtins__': {}})] += 1
            self.assertEqual(expression_counts(labels), actual)
            self.assertEqual(sum(actual.values()), catalan * 3**(size-1))
            for target in actual:
                answers = expression_solutions(target, labels)
                self.assertEqual(len(answers), actual[target])
                self.assertTrue(all(expression_leaves(t) == labels and expression_value(t) == target for t in answers))
        counts = expression_counts()
        self.assertEqual(sum(counts.values()), 9382230)
        self.assertEqual({t: counts[t] for t in (0, 1234, 5430, 5432)}, {0: 110653, 1234: 61, 5430: 10, 5432: 4})
        for first in range(1, 10):
            for last in range(first, 10):
                values = expression_counts(tuple(range(first, last+1)))
                self.assertLessEqual(max(map(abs, values)), 544320)

    def test_operator_aliasing_and_safe_expression_parser(self):
        profile = parse_operator_profile('(1 op0 (2 op0 3))')
        self.assertIsNone(operator_bindings(('-', 1, ('+', 2, 3)), profile))
        self.assertEqual(operator_bindings(('-', 1, ('-', 2, 3)), profile), {0: '-'})
        for tree in expression_solutions(5432):
            self.assertEqual(parse_arithmetic_expression(expression_text(tree)), tree)
            self.assertEqual(expression_value(tree), 5432)
        for text in ('f(1)', '1 / 2', 'True', '1 ** 2'):
            with self.assertRaises(ValueError):
                parse_arithmetic_expression(text)
        with self.assertRaises(ValueError):
            parse_operator_profile('(1 op0 2) extra')

    def test_expression_decoders_reject_wrong_arithmetic_and_structure(self):
        for tree in expression_solutions(5432):
            nodes, choices = [], {}

            def visit(t):
                if type(t) is int:
                    ident = f'l{t}'
                    attrs = [{'ident': n, 'value': t} for n in ('first', 'last', 'value')]
                else:
                    op, left, right = t
                    l, r = visit(left), visit(right)
                    leaves = expression_leaves(t)
                    split = max(expression_leaves(left))
                    ident = f'b{split}'
                    name = {'+': 'plus', '-': 'minus', '*': 'times'}[op]
                    choices[split] = name
                    attrs = [{'ident': 'first', 'value': min(leaves)}, {'ident': 'last', 'value': max(leaves)},
                             {'ident': 'value', 'value': expression_value(t)}, {'ident': 'split', 'value': split},
                             {'ident': 'left', 'value': l}, {'ident': 'right', 'value': r},
                             {'ident': 'operation', 'elements': [{'ident': name}]}]
                nodes.append({'ident': ident, 'uid': ident, 'elements': attrs})
                return ident

            root = visit(tree)
            instance = {'elements': nodes + [{'ident': 'expression', 'value': root}]}
            self.assertEqual(project('missing-operators-5432', instance, []), tree)
            b2 = next(n for n in instance['elements'] if n['ident'] == 'b2')
            bad = copy.deepcopy(instance)
            node = next(n for n in bad['elements'] if n['ident'] == 'b2')
            next(a for a in node['elements'] if a['ident'] == 'value')['value'] += 1
            with self.assertRaisesRegex(ValueError, 'arithmetic'):
                project('missing-operators-5432', bad, [])
            next(a for a in b2['elements'] if a['ident'] == 'left')['value'] = 'b2'
            with self.assertRaisesRegex(ValueError, 'cyclic'):
                project('missing-operators-5432', instance, [])
            fixed = {'elements': [{'ident': f'gap{i}', 'elements': [{'ident': choices[i]}]} for i in range(1, 9)]}
            self.assertEqual(project_expression(fixed, expression_shape(tree), 5432), tree)
            fixed['elements'][1]['elements'][0]['ident'] = 'plus'
            with self.assertRaisesRegex(ValueError, 'misses its target'):
                project_expression(fixed, expression_shape(tree), 5432)

    def test_keypad_degeneracies_rotations_and_divisibility(self):
        def instance(row):
            top, left, bottom, right, *numbers = row
            elements = []
            for name, r, c in (('lt', top, left), ('rt', top, right), ('br', bottom, right), ('bl', bottom, left)):
                elements.append({'ident': name, 'elements': [
                    {'ident': 'row', 'value': r}, {'ident': 'col', 'value': c},
                    {'ident': 'digit', 'value': 7-3*r+c}]})
            elements += [{'ident': 'n'+str(i+1), 'value': n} for i, n in enumerate(numbers)]
            return {'elements': elements}

        source, strict = keypad_rectangles(), keypad_rectangles(True)
        self.assertEqual((len(source), len(strict)), (36, 9))
        self.assertTrue(strict < source)
        for row in source:
            witness = instance(row)
            self.assertEqual(project('keypad-source', witness, []), row)
            compact = {'elements': copy.deepcopy(witness['elements'][:4])}
            self.assertEqual(project('keypad-compact', compact, []), row)
            self.assertTrue(all(n % 11 == 0 for n in row[4:]))
            if row in strict:
                self.assertEqual(project('keypad-strict', witness, []), row)
            else:
                with self.assertRaisesRegex(ValueError, 'Invalid keypad rectangle'):
                    project('keypad-strict', witness, [])
            witness['elements'][4]['value'] += 11
            with self.assertRaisesRegex(ValueError, 'rotation'):
                project('keypad-source', witness, [])
        sample = next(row for row in strict if row[:4] == (1, 0, 2, 1))
        self.assertEqual(sample[4:], (4521, 5214, 2145, 1452))
        self.assertTrue(all(n % 111 != 0 and n % 1111 != 0 for n in sample[4:]))

    def test_multiple_choice_presence_and_sentence_consistency(self):
        self.assertEqual(multiple_choice_answers(), {(False, False, False, False, True, False)})
        for choices in product((False, True), repeat=6):
            witness = {'elements': [{'ident': 'answers', 'elements': [
                {'ident': name} for name, present in zip('abcdef', choices) if present]}]}
            if choices in multiple_choice_answers():
                self.assertEqual(project('multiple-choice', witness, []), choices)
            else:
                with self.assertRaisesRegex(ValueError, 'contradict the sentences'):
                    project('multiple-choice', witness, [])

    def test_dorm_partitions_against_exhaustive_seatings(self):
        # Exhaust all labeled seatings, independently of the triple-partition DP.
        for interests, omitted in (((3, 3, 1, 4, 4, 0), 0), ((1, 2, 3, 0, 1, 2, 3), 1)):
            scores = {}
            for seating in permutations(range(len(interests)), 6):
                rooms = tuple(sorted(tuple(sorted(seating[i:i+3])) for i in (0, 3)))
                scores[rooms] = sum(sum(bool(interests[a] & (1 << h)) and bool(interests[b] & (1 << h))
                                        for h in range(3))
                                    for room in rooms for a, b in combinations(room, 2))
            optimum = max(scores.values())
            self.assertEqual(optimal_dorm_partitions(interests, omitted),
                             (optimum, {rooms for rooms, score in scores.items() if score == optimum}))
        # A shared hobby counts once for each pair, even when all three share it.
        self.assertEqual(dorm_score((1, 1, 1), ((0, 1, 2),)), 3)

    def test_dorm_decoder_preserves_population_and_lookup(self):
        direct = json.loads((ROOT / 'dorm/instance.json').read_text())['interests']
        effective = [direct[int(f'{i:04b}'[::-1], 2)] for i in range(16)]

        def instance(interests, rooms):
            elements = [{'ident': f'i{i}', 'uid': f'i{i}'} for i in range(8)]
            for i, mask in enumerate(interests):
                attributes = [{'ident': 'rank', 'value': i}]
                attributes += [{'ident': 'likes', 'value': f'i{h}'} for h in range(8) if mask & (1 << h)]
                elements.append({'ident': f's{i}', 'uid': f's{i}', 'elements': attributes})
            for i, room in enumerate(rooms):
                attributes = [{'ident': seat, 'value': f's{s}'} for seat, s in zip(('first', 'second', 'third'), room)]
                attributes.append({'ident': 'score', 'value': dorm_score(interests, (room,))})
                elements.append({'ident': f'r{i}', 'elements': attributes})
            elements.append({'ident': 'totalScore', 'value': dorm_score(interests, rooms)})
            return {'elements': elements}

        for kind, masks, omitted, count in (('prose', direct[:-1], 0, 11), ('dummy', direct, 1, 14),
                                            ('source', effective, 1, 14)):
            score, solutions = optimal_dorm_partitions(tuple(masks), omitted)
            self.assertEqual((score, len(solutions)), (16, count))
            for rooms in solutions:
                self.assertEqual(project('dorm-' + kind, instance(masks, rooms), []), rooms)
            rooms = min(solutions)
            duplicate = (rooms[0], (rooms[0][0], *rooms[1][1:]), *rooms[2:])
            with self.assertRaisesRegex(ValueError, 'assigned twice'):
                project('dorm-' + kind, instance(masks, duplicate), [])
        published = tuple(sorted(tuple(sorted(r)) for r in ((7, 8, 1), (12, 5, 11), (3, 4, 14), (0, 6, 9), (13, 2, 10))))
        self.assertEqual((dorm_score(direct, published), dorm_score(effective, published)), (9, 16))
        with self.assertRaisesRegex(ValueError, 'preferences changed'):
            project('dorm-source', instance(direct, published), [])

    def test_vessel_dimensions_and_overflow_rejection(self):
        feasible = {(r, h) for r in range(1, 60) for h in range(1, 3501) if 10000 <= 3*r*r*h <= 10500}
        self.assertEqual(vessel_dimensions(), feasible)
        self.assertEqual(len(feasible), 271)
        for kind, bases, minimum, optima in (('can', 2, 2574, {(11, 28), (13, 20)}),
                                            ('jar', 1, 2025, {(15, 15)})):
            self.assertEqual(min(vessel_surface(d, bases) for d in feasible), minimum)
            self.assertEqual({d for d in feasible if vessel_surface(d, bases) == minimum}, optima)
            for r, h in feasible | {(10, 471)}:
                values = (r, h, r*r, 3*r*r, 6*r, 3*r*r*h, 6*r*h, vessel_surface((r, h), bases))
                names = ('radius', 'height', 'radiusSquared', 'baseArea', 'circumference', 'volume', 'wallArea', 'surface')
                witness = {'elements': [{'ident': n, 'value': v} for n, v in zip(names, values)]}
                if (r, h) in feasible:
                    self.assertEqual(project('vessel-' + kind, witness, []), (r, h))
                else:
                    # Modular multiplication can fake a volume in the interval.
                    witness['elements'][5]['value'] %= 65536
                    self.assertTrue(10000 <= witness['elements'][5]['value'] <= 10500)
                    with self.assertRaisesRegex(ValueError, 'overflowed'):
                        project('vessel-' + kind, witness, [])

    def test_numeric_smt_parser_preserves_empty_argument_lists(self):
        source = '; comment\n(declare-fun radius () (_ BitVec 16))\n(assert (= radius (_ bv15 16)))'
        forms = smt_expressions(source)
        self.assertEqual(forms[0][2], [])
        self.assertEqual(smt_expressions('\n'.join(map(render_smt, forms))), forms)
        for invalid in ('(assert true', '(assert true))'):
            with self.assertRaises(ValueError):
                smt_expressions(invalid)

    def test_vm_search_against_exhaustive_placements(self):
        for servers, vms in (
                (((3, 4), (4, 3), (2, 2)), ((2, 2), (2, 2), (1, 1))),
                (((1, 5), (5, 1)), ((2, 2),)),
                (((4, 4), (4, 4)), ((2, 3), (2, 3), (1, 1))),
                (((1, 1),), ())):
            feasible = set()
            for count in range(len(servers)+1):
                for picked in combinations(range(len(servers)), count):
                    if any(all(sum(vm[d] for vm, host in zip(vms, placement) if host == i) <= servers[i][d]
                               for i in picked for d in range(2))
                           for placement in product(picked, repeat=len(vms))):
                        feasible.add(picked)
            self.assertEqual(feasible_vm_selections(servers, vms), feasible)
        data = json.loads((ROOT / 'vm-packing/instance.json').read_text())
        servers, vms = (tuple(map(tuple, data[key])) for key in ('servers', 'vms'))
        front = pareto_vm_selections(servers, feasible_vm_selections(servers, vms))
        self.assertEqual({vm_objectives(servers, p) for p in front}, {(5, 88, 27000), (6, 88, 25800)})

    def test_vm_decoder_checks_both_resources(self):
        data = json.loads((ROOT / 'vm-packing/instance.json').read_text())
        placement = (4, 7, 3, 3, 9, 3, 3, 4, 7, 6, 9)

        def instance(hosts):
            selected = sorted(set(hosts))
            elements = []
            for i in selected:
                capacity = data['servers'][i]
                load = [sum(vm[d] for vm, host in zip(data['vms'], hosts) if host == i) for d in range(2)]
                elements.append({'ident': f'srv{i}', 'uid': f's{i}', 'elements': [
                    {'ident': name, 'value': value}
                    for name, value in zip(('ram', 'storage', 'usedRam', 'usedStorage'), [*capacity, *load])]})
            for i, (demand, host) in enumerate(zip(data['vms'], hosts)):
                elements.append({'ident': f'vm{i}', 'uid': f'v{i}', 'elements': [
                    {'ident': 'ram', 'value': demand[0]}, {'ident': 'storage', 'value': demand[1]},
                    {'ident': 'host', 'value': f's{host}'}]})
            elements.extend({'ident': name, 'value': sum(data['servers'][i][d] for i in selected)}
                            for d, name in enumerate(('totalRam', 'totalStorage')))
            return {'elements': elements}

        self.assertEqual(project('vm-packing', instance(placement), []), (3, 4, 6, 7, 9))
        for index, host in ((1, 4), (4, 6)):
            bad = list(placement)
            bad[index] = host
            with self.assertRaisesRegex(ValueError, 'Server overloaded'):
                project('vm-packing', instance(bad), [])

    def test_minimum_cover_against_three_requirement_systems(self):
        # Every family of three nonempty requirements over four candidate tests.
        possible = [frozenset(c) for n in range(1, 5) for c in combinations(range(4), n)]
        for clauses in combinations(possible, 3):
            expected = min(n for n in range(5) if any(
                all(set(picked) & clause for clause in clauses) for picked in combinations(range(4), n)))
            actual = minimum_cover(clauses)
            self.assertEqual(len(actual), expected)
            self.assertTrue(all(actual & clause for clause in clauses))
        self.assertEqual(minimum_cover([]), frozenset())
        with self.assertRaises(ValueError):
            minimum_cover([set()])

    def test_coverage_grouping_preserves_both_variants(self):
        # Tests 1 and 2 have equal lines but different table entries; 3 and 4
        # agree on both. Grouping by lines alone is invalid for the second variant.
        tests = {1: (7, (10, 20)), 2: (8, (10, 20)), 3: (7, (20, 30)), 4: (7, (20, 30))}
        data = group_coverage(tests)
        for include_entries, groups in ((False, 2), (True, 3)):
            candidates = coverage_candidates(data, include_entries)
            self.assertEqual(len(candidates), groups)
            self.assertEqual(sorted(t for members, _ in candidates for t in members), list(tests))
            for members, covered in candidates:
                for test in members:
                    entry, lines = tests[test]
                    expected = {('line', line) for line in lines}
                    if include_entries:
                        expected.add(('entry', entry))
                    self.assertEqual(covered, expected)
            chosen = minimum_cover(coverage_clauses(candidates).values())
            self.assertEqual(len(chosen), 2)

    def test_recorded_coverage_and_missing_requirement_rejection(self):
        expected = {'source-lines': (301, 11), 'source-lines-and-entries': (602, 301),
                    'full-lines': (889, 64), 'full-lines-and-entries': (1190, 312)}
        for name, (filename, entries) in COVERAGE_VARIANTS.items():
            data = json.loads((ROOT / 'test-suite' / filename).read_text())
            candidates = coverage_candidates(data, entries)
            self.assertEqual(sorted(t for tests, _ in candidates for t in tests), list(range(1, 12533)))
            clauses = coverage_clauses(candidates)
            chosen = minimum_cover(clauses.values())
            self.assertEqual((len(clauses), len(chosen)), expected[name])
            instance = {'elements': [{'ident': f'c{i}', 'elements': []} for i in sorted(chosen)]}
            self.assertEqual(project('test-suite-' + name, instance, []), (len(chosen),))
            instance['elements'].pop()
            with self.assertRaisesRegex(ValueError, 'omit a coverage requirement'):
                project('test-suite-' + name, instance, [])

    def test_coverage_columns_and_generated_models(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'coverage.tar.xz'
            text = b'        1:   86:code\n        2:  375:code\n        3: 1001:code\n    #####: 1002:unexecuted\n'
            with tarfile.open(path, 'w:xz') as archive:
                info = tarfile.TarInfo('gcovs/1.7')
                info.size = len(text)
                archive.addfile(info, io.BytesIO(text))
            full, source = read_coverage_archive(path)
            self.assertEqual(full, {1: (7, (86, 375, 1001))})
            self.assertEqual(source, {1: (7, (375,))})
        spec = importlib.util.spec_from_file_location('coverage_generate', ROOT / 'test-suite/generate.py')
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        for name, (filename, entries) in COVERAGE_VARIANTS.items():
            data = json.loads((ROOT / 'test-suite' / filename).read_text())
            for hierarchy in (False, True):
                stem = name + ('-hierarchy' if hierarchy else '')
                self.assertEqual((ROOT / 'test-suite' / (stem + '.cfr')).read_text(),
                                 generator.render(data, entries, hierarchy))

    def test_polite_objectives_differ_and_decoder_checks_inventory(self):
        transactions = polite_transactions()
        penalty = min(map(polite_penalty, transactions))
        notes = min(map(sum, transactions))
        self.assertEqual((penalty, notes), (20, 25))
        self.assertEqual(sum(polite_penalty(t) == penalty for t in transactions), 14)
        best_count = {t for t in transactions if sum(t) == notes}
        self.assertEqual(best_count, {(0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 3, 20)})
        self.assertTrue(all(polite_penalty(t) > penalty for t in best_count))
        transaction = next(iter(best_count))
        elements = []
        for i, value in enumerate(NOTE_VALUES):
            c, w = transaction[i], transaction[i+7]
            names = ('denomination', 'cashAvailable', 'walletAvailable', 'penalty', 'cashCount',
                     'walletCount', 'cashValue', 'walletValue', 'cashPenalty', 'count')
            values = (value, REGISTER_NOTES[i], WALLET_NOTES[i], REGISTER_PENALTIES[i], c, w,
                      value*c, value*w, REGISTER_PENALTIES[i]*c, c+w)
            elements.append({'ident': f'n{value}', 'elements': [
                {'ident': name, 'value': number} for name, number in zip(names, values)]})
        elements.extend({'ident': name, 'value': value} for name, value in zip(
            ('change', 'payment', 'cashierPenalty', 'banknoteCount'), (15, 2150, 30, 25)))
        self.assertEqual(project('polite-customer', {'elements': elements}, []), transaction)
        next(child for child in elements[1]['elements'] if child['ident'] == 'cashCount')['value'] = 1
        with self.assertRaisesRegex(ValueError, 'Unavailable banknotes'):
            project('polite-customer', {'elements': elements}, [])

    def test_weighing_mirrors_and_bachet_coverage(self):
        for weights, maximum in (((1, 3, 9), 13), ((1, 3, 9, 27), 40)):
            solutions = weighing_solutions(weights)
            self.assertEqual({s[-1] for s in solutions}, set(range(1, maximum + 1)))
            self.assertEqual(len(solutions), 2 * maximum)
            for solution in solutions:
                mirror = tuple(0 if p == 0 else 3-p for p in solution[:-2]) + (3-solution[-2], solution[-1])
                self.assertIn(mirror, solutions)
        # Three weights give at most (3^3-1)/2 distinct positive differences.
        self.assertLess((3**3 - 1) // 2, 40)
        self.assertEqual(bachet_weight_sets(), {(1, 3, 9, 27)})

    def test_weight_synthesis_requires_every_target(self):
        masses = (1, 3, 9, 27)
        elements = [{'ident': f'w{i}', 'uid': f'w{i}',
                     'elements': [{'ident': 'mass', 'value': mass}]} for i, mass in enumerate(masses)]
        for solution in sorted(weighing_solutions(masses)):
            if solution[-2] != 1:
                continue
            attributes = [{'ident': 'objectMass', 'value': solution[-1]}]
            attributes.extend({'ident': 'left' if side == 1 else 'right', 'value': f'w{i}'}
                              for i, side in enumerate(solution[:-2]) if side)
            elements.append({'ident': 'trial', 'uid': f't{solution[-1]}', 'elements': attributes})
        self.assertEqual(project('weighing-synthesis', {'elements': elements}, []), masses)
        corrupt = copy.deepcopy(elements)
        corrupt[-1] = copy.deepcopy(corrupt[-2])
        corrupt[-1]['uid'] = 'replacement'
        with self.assertRaisesRegex(ValueError, 'Coverage omits'):
            project('weighing-synthesis', {'elements': corrupt}, [])
        wrong = copy.deepcopy(elements)
        wrong[0]['elements'][0]['value'] = 2
        with self.assertRaises(ValueError):
            project('weighing-synthesis', {'elements': wrong}, [])
        spec = importlib.util.spec_from_file_location('weighing_generate', ROOT / 'weighing/generate-sums.py')
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        self.assertEqual((ROOT / 'weighing/signed-sums.cfr').read_text(), generator.render())

    def test_run_limited_counts_and_decoder(self):
        # Count compositions of n into run lengths 1, 2, or 3, with either first letter.
        counts = [1]
        for n in range(1, 11):
            counts.append(sum(counts[max(0, n-3):n]))
            self.assertEqual(len(run_limited_words(n)), 2 * counts[n])
        self.assertEqual(len(run_limited_words()), 548)
        bits = (True, False, True, False, True, False, False, True, True, True)
        instance = {'elements': [
            {'ident': f'p{i}', 'uid': f'p{i}', 'elements':
             ([{'ident': 'a', 'elements': []}] if bit else []) +
             ([{'ident': 'successor', 'value': f'p{i+1}'}] if i < 9 else [])}
            for i, bit in enumerate(bits)]}
        self.assertEqual(project('run-limited', instance, []), bits)
        instance['elements'][8]['elements'][-1]['value'] = 'p8'
        with self.assertRaisesRegex(ValueError, 'successor changed'):
            project('run-limited', instance, [])

    def test_recurrence_bounds_and_source_digit_difference(self):
        self.assertEqual(recurrence_solutions(), {
            (7, 1, 1, 8, 16, 144, 3456), (2, 1, 2, 6, 18, 144, 3456)})
        # Independently eliminate x5 with x6, then recover x2 and x1 from x4,x3.
        recovered = set()
        for x4 in range(1, 145):
            for x3 in range(1, 145):
                if 144 % (x4+x3) or x4 % x3:
                    continue
                x5 = 144 // (x4+x3)
                if x5 % x4:
                    continue
                x2 = x5 // x4 - x3
                x1 = x4 // x3 - x2
                if min(x1, x2) >= 0:
                    recovered.add((x1, x2, x3, x4, x5, 144, 144*(x5+x4)))
        self.assertEqual(recovered, recurrence_solutions())
        stated, printed_smt = reversed_digit_numbers(), reversed_digit_numbers(True)
        self.assertEqual(len(stated), 40)
        self.assertEqual(len(printed_smt), 40)
        self.assertEqual(len(stated & printed_smt), 20)
        self.assertIn((2, 1, 2), stated - printed_smt)
        self.assertIn((4, 1, 4), printed_smt - stated)

    def test_fruit_variants_have_equal_counts_but_different_assignments(self):
        prose, smt = fruit_assignments('prose'), fruit_assignments('smt')
        self.assertEqual(len(prose), 3)
        self.assertEqual(len(smt), 3)
        self.assertEqual(prose - smt, {(3, 0, 2, 1)})
        self.assertEqual(smt - prose, {(3, 0, 1, 2)})

    def test_nonogram_oracle_against_every_small_bitmap(self):
        for width in range(1, 7):
            groups = {}
            for pattern in range(1 << width):
                clue = run_lengths((pattern >> i) & 1 for i in range(width))
                groups.setdefault(clue, set()).add(pattern)
            for clue, patterns in groups.items():
                self.assertEqual(line_patterns(width, clue), patterns)
        puzzles = {}
        for board in product(range(8), repeat=2):
            rows = tuple(run_lengths((row >> c) & 1 for c in range(3)) for row in board)
            cols = tuple(run_lengths((row >> c) & 1 for row in board) for c in range(3))
            puzzles.setdefault((rows, cols), set()).add(board)
        for (rows, cols), boards in puzzles.items():
            self.assertEqual(nonogram_solutions(rows, cols), boards)
        self.assertEqual(nonogram_solutions(((3,),), ((1,), (), (1,))), set())

    def test_nonogram_model_matches_clues_and_rejects_corrupted_image(self):
        data = json.loads((ROOT / 'nonogram/instance.json').read_text())
        boards = nonogram_solutions(data['rows'], data['cols'])
        self.assertEqual(len(boards), 1)
        board = next(iter(boards))
        validate_nonogram(board, data['rows'], data['cols'])
        corrupt = (board[0] ^ 1, *board[1:])
        with self.assertRaises(ValueError):
            validate_nonogram(corrupt, data['rows'], data['cols'])
        spec = importlib.util.spec_from_file_location('nonogram_generate', ROOT / 'nonogram/generate.py')
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        self.assertEqual((ROOT / 'nonogram/book.cfr').read_text(), generator.render(data))
        self.assertEqual((ROOT / 'nonogram/quantified.cfr').read_text(), generator.render(data, quantified=True))

    def test_finite_dfa_handles_shared_suffixes_and_rejects_cycles(self):
        graph = {'statecount': 3, 'start': 0, 'end': [1, 2], 'edges': [
            {'src': 0, 'dst': 1, 'symbol': 'a'}, {'src': 0, 'dst': 1, 'symbol': 'b'},
            {'src': 1, 'dst': 2, 'symbol': 'c'}]}
        self.assertEqual(finite_dfa_language(graph), {'a', 'b', 'ac', 'bc'})
        graph['edges'].append({'src': 2, 'dst': 0, 'symbol': 'x'})
        with self.assertRaisesRegex(ValueError, 'Cyclic DFA'):
            finite_dfa_language(graph)

    def test_regex_decoder_checks_features_as_well_as_the_word(self):
        american = {'elements': [{'ident': 'word', 'value': 'color'}]}
        self.assertEqual(project('regex-color', american, []), 'color')
        mismatched = copy.deepcopy(american)
        mismatched['elements'].append({'ident': 'british'})
        with self.assertRaises(ValueError):
            project('regex-color', mismatched, [])
        illegal = {'elements': [{'ident': 'word', 'value': 'colouur'}]}
        with self.assertRaises(ValueError):
            project('regex-color', illegal, [])
        self.assertEqual({key: len(words) for key, words in finite_regex_languages().items()},
                         {'color': 2, 'bsd': 3, 'steven': 8, 'colors': 18})

    def test_boolean_quantifier_order_and_identities(self):
        prefixes = ('AAA', 'AAE', 'AEA', 'AEE', 'EAA', 'EAE', 'EEA', 'EEE')
        self.assertEqual([quantified_boolean(q) for q in prefixes],
                         [False, False, False, True, False, False, True, True])
        self.assertEqual(boolean_identity_values(), {'a': False, 'b': True, 'c': True})
        self.assertEqual([len(winning_boolean_strategies(q)) for q in prefixes],
                         [0, 0, 0, 2, 0, 0, 1, 3])
        for case, holds in boolean_identity_values().items():
            self.assertEqual(not boolean_identity_counterexamples(case), holds)
        self.assertEqual(boolean_identity_counterexamples('a'),
                         {(x, y, True) for x, y in product((False, True), repeat=2)})

    def test_universal_presence_decoder_rejects_duplicated_choices(self):
        def node(variable, present, children=()):
            return {'ident': variable + 'Choice', 'elements':
                    ([{'ident': variable, 'elements': []}] if present else []) + list(children)}
        left = node('x', False, [node('y', True, [node('z', False)])])
        right = node('x', True, [node('y', True, [node('z', True)])])
        self.assertIn(project('quantifier-tree-AEE', {'elements': [left, right]}, []),
                      winning_boolean_strategies('AEE'))
        with self.assertRaisesRegex(ValueError, 'Universal choice omits'):
            project('quantifier-tree-AEE', {'elements': [right, right]}, [])

    def test_pour_path_and_temporal_decoder(self):
        paths = shortest_pour_paths()
        self.assertEqual(len(paths), 1)
        path = next(iter(paths))
        self.assertEqual(len(path) - 1, 7)
        validate_pour_path(path)
        with self.assertRaisesRegex(ValueError, 'Not a maximal physical pour'):
            validate_pour_path(((8, 0, 0), (4, 4, 0)))
        trace = {'states': [{'elements': [{'ident': 'problem', 'uid': 'p', 'elements': [
            {'ident': name, 'uid': name, 'value': value, 'elements': []}
            for name, value in zip('abc', state)]}]} for state in path], 'loop': 7}
        self.assertEqual(project('pour-temporal', trace, []), path)
        broken_loop = copy.deepcopy(trace)
        broken_loop['loop'] = 2
        with self.assertRaisesRegex(ValueError, 'terminal loop'):
            project('pour-temporal', broken_loop, [])
        replaced = copy.deepcopy(trace)
        replaced['states'][3]['elements'][0]['uid'] = 'replacement'
        with self.assertRaisesRegex(ValueError, 'identities changed'):
            project('pour-temporal', replaced, [])

    def test_cap_is_allowed_only_for_an_explicit_witness_workload(self):
        output = '{"elements": []}\nGenerated 1 optimal instance(s)\n'
        with patch('verify.run_cli', return_value=output):
            with self.assertRaisesRegex(ValueError, 'Enumeration cap reached'):
                invoke(None, 'choco', None, 1, 1, None)
            self.assertEqual(invoke(None, 'choco', None, 1, 1, None, complete=False),
                             [{'elements': []}])

    def test_truth_table_and_leading_zero_semantics(self):
        self.assertEqual(fred_verdicts(), {(True, False, True)})
        answers = alphametic_solutions()
        self.assertEqual(len(answers), 25)
        self.assertEqual({a for a in answers if a[2] and a[6]}, {(7, 5, 1, 6, 0, 8, 9, 2)})
        self.assertEqual(min(map(assignment_cost, assignment_solutions())), 950)
        self.assertEqual(assignment_cost((0, 1, 2)), 1100)  # Repeated cost 250 counts twice.

    def test_clique_reference_against_exhaustive_subsets(self):
        # Exhaust every graph on four vertices; compare to a separate powerset oracle.
        pairs = list(combinations(range(1, 5), 2))
        for mask in range(1 << len(pairs)):
            edges = {pair for i, pair in enumerate(pairs) if mask & (1 << i)}
            cliques = {subset for n in range(5) for subset in combinations(range(1, 5), n)
                       if all(edge in edges for edge in combinations(subset, 2))}
            size = max(map(len, cliques))
            self.assertEqual(maximum_cliques(4, edges), {c for c in cliques if len(c) == size})

    def test_backup_reference_against_exhaustive_placements(self):
        for capacities, sizes in (((3, 3, 4), (2, 2, 2)), ((3, 3, 4), (4, 4)),
                                  ((1, 3, 3), (3, 3)), ((3, 3, 3), (2, 2, 2, 2))):
            feasible = set()
            for placement in product(range(len(capacities)), repeat=len(sizes)):
                if all(sum(size for size, disk in zip(sizes, placement) if disk == i) <= cap
                       for i, cap in enumerate(capacities)):
                    feasible.add(tuple(sorted({0} | set(placement))))
            minimum = min(map(len, feasible), default=0)
            self.assertEqual(minimum_backup_selections(capacities, sizes, 0),
                             {p for p in feasible if len(p) == minimum})

    def test_exact_real_witness_rejects_rounding(self):
        instance = {'elements': [
            {'ident': 'x', 'value': {'type': 'real', 'exact': '1'}},
            {'ident': 'y', 'value': {'type': 'real', 'exact': '1/3'}}]}
        self.assertEqual(project('reciprocals', instance, []), (Fraction(1), Fraction(1, 3)))
        rounded = copy.deepcopy(instance)
        rounded['elements'][1]['value']['exact'] = '0.3333333333'
        with self.assertRaises(ValueError):
            project('reciprocals', rounded, [])

    def test_equations_and_workshop(self):
        self.assertEqual(menu_orders(), {(7, 0, 0, 0, 0, 0), (1, 0, 0, 2, 0, 1)})
        plans = workshop_plans()
        self.assertEqual(min(map(sum, plans)), 275)
        self.assertEqual({p for p in plans if sum(p) == 275}, {(250, 25, 0, 0)})
        self.assertEqual(animal_weights(), {(17, 7, 3), (32785, 32775, 32771)})

    def test_queens_symmetries_and_conflicts(self):
        boards = queen_boards()
        self.assertEqual(len(boards), 92)
        self.assertEqual(len({queen_orbit(board) for board in boards}), 12)
        bad = {'elements': [
            {'ident': f'q{r}', 'elements': [{'ident': 'row', 'value': r},
                                          {'ident': 'column', 'value': r}]}
            for r in range(8)]}
        with self.assertRaises(ValueError):
            project('queens', bad, [])

    def test_scheduling_lower_bound(self):
        self.assertEqual(committee_schedules(2), set())
        self.assertEqual(committee_schedules(), {
            (0, 1, 2, 0, 1, 2), (0, 2, 1, 0, 2, 1),
            (1, 0, 2, 1, 0, 2), (1, 2, 0, 1, 2, 0),
            (2, 0, 1, 2, 0, 1), (2, 1, 0, 2, 1, 0)})

    def test_small_complete_references(self):
        self.assertEqual(subset_solutions(), {(-3, -2, 5)})
        feasible = purchases()
        self.assertEqual(len(feasible), 10)
        self.assertEqual({p for p in feasible if p[0] + 3 * p[1] + 5 * p[2] == 13}, {(0, 1, 2)})
        self.assertFalse(any(p[0] + 3 * p[1] + 5 * p[2] > 13 for p in feasible))

    def test_sudoku_reference_and_rejection(self):
        givens = json.loads((ROOT / 'sudoku/instance.json').read_text())['rows']
        answers = sudoku_solutions(givens)
        self.assertEqual(len(answers), 1)
        board = answers[0]
        validate_sudoku(board, givens)
        corrupt = list(board)
        corrupt[0] = corrupt[1]
        with self.assertRaises(ValueError):
            validate_sudoku(corrupt, givens)
        with self.assertRaises(ValueError):
            validate_sudoku(tuple((n % 9) + 1 for n in board), givens)
        conflicting = list(givens)
        conflicting[0] = '55' + conflicting[0][2:]
        self.assertEqual(sudoku_solutions(conflicting), [])
        self.assertEqual(len(sudoku_solutions(['.' * 9] * 9)), 2)

    def test_purchase_decoder_checks_derived_values(self):
        instance = {'elements': [{'ident': name, 'value': value} for name, value in
                                zip(('singles', 'triples', 'quintuples', 'cost', 'total'), (0, 1, 2, 8, 13))]}
        self.assertEqual(project('popsicles', instance, []), (0, 1, 2))
        corrupt = copy.deepcopy(instance)
        corrupt['elements'][-1]['value'] = 14
        with self.assertRaises(ValueError):
            project('popsicles', corrupt, [])

    def test_traceability_links(self):
        check_catalog()


if __name__ == '__main__':
    unittest.main()
