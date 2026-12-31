"""Translate the supplied comparison ranges and early-return control flow."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def comparison(operator, value):
    high, low = divmod(value, 256)
    require_low = '<' if operator == '<' else '<=' if operator == '<=' else '>='
    byte = f'(input.byte1.dref = {high} && input.byte0.dref {require_low} {low})'
    if operator in ('<', '<='):
        return f'(!input.large && (input.byte1.dref < {high} || {byte}))'
    return f'(input.large || input.byte1.dref > {high} || {byte})'


def in_range(low, high):
    return f'({comparison(">=", low)} && {comparison("<=", high)})'


def generated():
    data = json.loads((ROOT/'instance.json').read_text())
    ranges = data['ranges']
    mutant = [list(pair) for pair in ranges]
    mutant[data['c_mutation']['index']][1] = data['c_mutation']['upper']
    lines = ['//# OPTIONS --minint=0 --maxint=255',
             '// SSBE 4.15: the supplied C functions, with full unsigned 32-bit input.',
             '// Conditions describe their truth; reached/return/continued describe execution.', 'input']
    for byte in range(4):
        lines += [f'  byte{byte} -> integer', f'  [ 0 <= byte{byte} && byte{byte} <= 255 ]']
    lines += ['  large ?', '  [ large <=> (byte2 > 0 || byte3 > 0) ]',
              'original ?', '[ original <=> ('+' || '.join(in_range(*pair) for pair in ranges)+') ]',
              'mutation ?', '[ mutation <=> ('+' || '.join(in_range(*pair) for pair in mutant)+') ]']
    for i, (low, high) in enumerate(ranges):
        lines += [f'stage{i}', '  reached ?', '  below ?', '  atMost ?',
                  '  returnFalse ?', '  returnTrue ?', '  continued ?']
        lines += ['  [ reached ]' if i == 0 else f'  [ reached <=> stage{i-1}.continued ]',
                  f'  [ below <=> {comparison("<", low)} ]',
                  f'  [ atMost <=> {comparison("<=", high)} ]',
                  '  [ returnFalse <=> (reached && below) ]',
                  '  [ returnTrue <=> (reached && !below && atMost) ]',
                  '  [ continued <=> (reached && !below && !atMost) ]']
    lines += ['optimized ?', '[ optimized <=> ('+' || '.join(f'stage{i}.returnTrue' for i in range(len(ranges)))+') ]',
              'optimizedFalse ?', '[ optimizedFalse <=> ('+' || '.join(f'stage{i}.returnFalse' for i in range(len(ranges)))+f' || stage{len(ranges)-1}.continued) ]']
    base = '\n'.join(lines)+'\n'
    return {'c-base.cfr': base,
            'c-digits.cfr': '//# OPTIONS --import=c-base.cfr\n[ original ]\n',
            'c-equivalence.cfr': '//# OPTIONS --import=c-base.cfr\n[ original xor optimized ]\n',
            'c-mutation.cfr': '//# OPTIONS --import=c-base.cfr\n[ mutation xor optimized ]\n'}


if __name__ == '__main__':
    for name, text in generated().items():
        (ROOT/name).write_text(text)
