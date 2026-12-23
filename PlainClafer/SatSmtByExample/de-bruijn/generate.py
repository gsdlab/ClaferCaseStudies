"""The source's 64 zero-padded shifts, with two definitions of each six-bit window."""
from pathlib import Path

MAGIC = 0x79C52DD0991ABF60


def weighted(position):
    return ' + '.join(f'{1 << offset} * #({position}'+'.successor'*offset+'.bit)'
                      for offset in range(6))


def fixed_word(value):
    return '[ '+' && '.join(('' if value & (1 << i) else 'no ')+f'p{i}.bit'
                             for i in range(64))+' ]\n'


def generated():
    lines = ['//# OPTIONS --minint=0 --maxint=127',
             '// SSBE 3.16: positions count from the least significant bit.',
             '// A finite successor chain supplies zero padding, not wraparound.',
             'abstract Position', '  bit ?', '  window -> integer',
             '  [ 0 <= window && window <= 63 ]', '  successor -> Position ?']
    for i in range(64):
        lines += [f'p{i} : Position', f'  [ successor = p{i+1} ]' if i < 63 else '  [ no successor ]']
    files = {'structure.cfr': '\n'.join(lines)+'\n'}
    files['weighted-base.cfr'] = ('//# OPTIONS --import=structure.cfr\n'
        '// Count presence at each of the six successive positions.\n'
        '[ all p : Position | p.window.dref = ('+weighted('p')+') ]\n')
    files['recursive-base.cfr'] = ('//# OPTIONS --import=structure.cfr\n'
        '// Drop the successor window\'s highest bit, shift left, and insert this bit.\n'
        '[ all p : Position | (some p.successor => p.window.dref = (#p.bit + 2 * (p.successor.window.dref % 32))) ]\n'
        '[ all p : Position | (no p.successor => p.window.dref = #p.bit) ]\n')
    for kind in ('weighted', 'recursive'):
        files[kind+'.cfr'] = (f'//# OPTIONS --import={kind}-base.cfr\n'
            '// The original arithmetic shift is nonnegative because its sign bit is zero.\n'
            '[ no p63.bit ]\n'
            '// There are 64 windows, so this requires every value 0..63 exactly once.\n'
            '[ #Position.window.dref = 64 ]\n')
        files[kind+'-witness.cfr'] = (f'//# OPTIONS --import={kind}.cfr\n'
            '// The complete word printed in the book: 0x79c52dd0991abf60.\n'+fixed_word(MAGIC))
    files['equivalence.cfr'] = ('//# OPTIONS --import=recursive-base.cfr\n'
        '// A counterexample to the two window definitions, with all 64 input bits free.\n'
        '[ some p : Position | p.window.dref != ('+weighted('p')+') ]\n')
    return files


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    for name, text in generated().items():
        (root/name).write_text(text)
