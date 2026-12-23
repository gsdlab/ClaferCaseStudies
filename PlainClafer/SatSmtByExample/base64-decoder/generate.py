"""Successful inputs of the book's exact 32-byte Base64 driver."""
from pathlib import Path


def common():
    lines = ['//# OPTIONS --minint=0 --maxint=255',
             '// A returned length of 16 requires exactly 22 alphabet bytes.',
             '// The source correspondence and ignored-bit proof are in README.md.',
             'abstract Byte -> integer', '  [ 0 <= this && this <= 255 ]',
             'abstract Sextet -> integer', '  [ 0 <= this && this <= 63 ]',
             '  ascii : Byte',
             '  [ ascii = (if this.dref < 26 then this.dref + 65 else',
             '      if this.dref < 52 then this.dref + 71 else',
             '      if this.dref < 62 then this.dref - 4 else',
             '      if this.dref = 62 then 43 else 47) ]',
             'abstract Quad', '  a : Sextet', '  b : Sextet', '  c : Sextet', '  d : Sextet',
             '  first : Byte', '  second : Byte', '  third : Byte',
             '  [ first = 4 * a + b / 16 ]',
             '  [ second = 16 * (b % 16) + c / 4 ]',
             '  [ third = 64 * (c % 4) + d ]', 'abstract Encoded']
    for i in range(5):
        lines += [f'  q{i} : Quad',
                  f'    [ first = {3*i} && second = {3*i+1} && third = {3*i+2} ]']
    lines += ['  lastA : Sextet', '  lastB : Sextet', '  lastOutput : Byte',
              '  [ lastOutput = 4 * lastA + lastB / 16 && lastOutput = 15 ]',
              '  // Any non-alphabet byte stops decoding, including NUL or padding.',
              '  stop : Byte',
              '    [ !(this >= 65 && this <= 90) && !(this >= 97 && this <= 122) &&',
              '      !(this >= 48 && this <= 57) && this != 43 && this != 47 ]',
              '  // The original driver independently fixes input[31] to NUL.',
              '  finalNul : Byte = 0']
    return '\n'.join(lines)+'\n'


def generated():
    return {'common.cfr':common(),
            'named.cfr':'//# OPTIONS --import=common.cfr\ninput : Encoded\n'
                        +'\n'.join(f'  s{i} : Byte' for i in range(8))+'\n',
            'indexed.cfr':'''//# OPTIONS --import=common.cfr
input : Encoded
  // Bag references allow equal byte values at different suffix positions.
  suffix ->> integer 8
    [ 0 <= this && this <= 255 ]
    position -> integer
    [ 0 <= position && position <= 7 ]
  [ all disj a; b : suffix | a.position != b.position ]
'''}


if __name__ == '__main__':
    for name,text in generated().items():
        (Path(__file__).parent/name).write_text(text)
