"""Retain the native Boolean point equations and compare them with actual C flow."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def comparison(word, operator, value):
    high, low = divmod(value, 256)
    strict = '>' if operator == '>=' else '<'
    return (f'({word}.high.dref {strict} {high} || '
            f'({word}.high.dref = {high} && {word}.low.dref {operator} {low}))')


def literal_model(mutated=False):
    data = json.loads((ROOT/'instance.json').read_text())
    ranges = data['ranges']
    f1_ranges = [list(pair) for pair in ranges]
    if mutated:
        mutation = data['smt_mutation']
        f1_ranges[mutation['index']][0] = mutation['lower']
    lines = ['//# OPTIONS --minint=0 --maxint=255',
             '// SSBE 4.15: literal original SMT point equations; every Bool uses presence.',
             '// In f2, continuation retains the source equation even after return false.']
    for name in ('f1_c', 'f2_c'):
        lines += [name, '  high -> integer', '  low -> integer',
                  '  [ 0 <= high && high <= 255 && 0 <= low && low <= 255 ]']
    for i, (low, high) in enumerate(f1_ranges, 1):
        for name in (f'f1_p{i}_1', f'f1_c{i}', f'f1_p{i}_2', f'f1_p{i}_3'):
            lines.append(name+' ?')
        lines += ['[ f1_p1_1 ]' if i == 1 else f'[ f1_p{i}_1 <=> f1_p{i-1}_3 ]',
                  f'[ f1_c{i} <=> ({comparison("f1_c", ">=", low)} && {comparison("f1_c", "<=", high)}) ]',
                  f'[ f1_p{i}_2 <=> (f1_p{i}_1 && f1_c{i}) ]',
                  f'[ f1_p{i}_3 <=> (f1_p{i}_1 && !f1_p{i}_2) ]']
    lines += ['f1_p16 ?', '[ f1_p16 <=> f1_p15_3 ]', 'f1_returns_false ?',
              '[ f1_returns_false <=> f1_p16 ]', 'f1_returns_true ?',
              '[ f1_returns_true <=> ('+' || '.join(f'f1_p{i}_2' for i in range(1, 16))+') ]']
    for i, (low, high) in enumerate(ranges, 1):
        for name in (f'f2_p{i}_1', f'f2_c{i}_1', f'f2_p{i}_2', f'f2_p{i}_3',
                     f'f2_c{i}_2', f'f2_p{i}_4', f'f2_p{i}_5'):
            lines.append(name+' ?')
        lines += ['[ f2_p1_1 ]' if i == 1 else f'[ f2_p{i}_1 <=> f2_p{i-1}_5 ]',
                  f'[ f2_c{i}_1 <=> {comparison("f2_c", "<", low)} ]',
                  f'[ f2_p{i}_2 <=> (f2_p{i}_1 && f2_c{i}_1) ]',
                  f'[ f2_p{i}_3 <=> (f2_p{i}_1 && !f2_p{i}_2) ]',
                  f'[ f2_c{i}_2 <=> {comparison("f2_c", "<=", high)} ]',
                  f'[ f2_p{i}_4 <=> (f2_p{i}_3 && f2_c{i}_2) ]',
                  f'[ f2_p{i}_5 <=> (f2_p{i}_1 && !f2_p{i}_4) ]']
    lines += ['f2_p16 ?', '[ f2_p16 <=> f2_p15_5 ]', 'f2_returns_false ?',
              '[ f2_returns_false <=> f2_p16 ]', 'f2_returns_true ?',
              '[ f2_returns_true <=> ('+' || '.join(f'f2_p{i}_4' for i in range(1, 16))+') ]',
              '[ f1_c.high.dref = f2_c.high.dref && f1_c.low.dref = f2_c.low.dref ]']
    return '\n'.join(lines)+'\n'


def generated():
    mismatch = '[ (f1_returns_false xor f2_returns_false) || (f1_returns_true xor f2_returns_true) ]\n'
    result = {'smt-base.cfr': literal_model(), 'smt-mutation-base.cfr': literal_model(True),
              'smt-equivalence.cfr': '//# OPTIONS --import=smt-base.cfr\n'+mismatch,
              'smt-mutation.cfr': '//# OPTIONS --import=smt-mutation-base.cfr\n'+mismatch,
              'smt-digits.cfr': '//# OPTIONS --import=smt-base.cfr\n[ f1_returns_true ]\n'}
    lines = ['//# OPTIONS --import=smt-base.cfr --import=c-base.cfr',
             '// The original SMT domain is 16 bits; compare actual C at exactly those inputs.',
             '[ input.byte3 = 0 && input.byte2 = 0 ]',
             '[ input.byte1.dref = f1_c.high.dref && input.byte0.dref = f1_c.low.dref ]', 'flowDiff ?']
    differences = []
    for i in range(1, 16):
        stage = f'stage{i-1}'
        actual = (stage+'.reached', stage+'.returnFalse', f'({stage}.reached && !{stage}.below)',
                  stage+'.returnTrue', stage+'.continued')
        differences += [f'(f2_p{i}_{j} xor {value})' for j, value in enumerate(actual, 1)]
    lines.append('[ flowDiff <=> ('+' || '.join(differences)+') ]')
    result['smt-c-base.cfr'] = '\n'.join(lines)+'\n'
    result['smt-c-output-equivalence.cfr'] = ('//# OPTIONS --import=smt-c-base.cfr\n'
        '[ (original xor f1_returns_true) || ((!original) xor f1_returns_false) ||\n'
        '  (optimized xor f2_returns_true) || (optimizedFalse xor f2_returns_false) ]\n')
    result['smt-c-flow-witness.cfr'] = ('//# OPTIONS --import=smt-c-base.cfr\n'
        '[ f1_c.high = 0 && f1_c.low = 0 && flowDiff ]\n')
    last_lower = json.loads((ROOT/'instance.json').read_text())['ranges'][-1][0]
    result['smt-c-flow-characterization.cfr'] = ('//# OPTIONS --import=smt-c-base.cfr\n'
        f'[ flowDiff xor ({comparison("f1_c", "<", last_lower)} && !original) ]\n')
    return result


if __name__ == '__main__':
    for name, text in generated().items():
        (ROOT/name).write_text(text)
