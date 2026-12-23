"""Two full-byte encodings of the book's ordered color classifier."""
from pathlib import Path


def model(kind):
    lines = ['//# OPTIONS --minint=0 --maxint=255',
             '// SSBE 18.2: source recognizes four names, then short hex, then full hex.',
             'abstract Byte -> integer', '  [ 0 <= this && this <= 255 ]']
    if kind == 'nibbles':
        lines += ['  hi -> integer', '  lo -> integer',
                  '  [ 0 <= hi && hi <= 15 && 0 <= lo && lo <= 15 ]',
                  '  [ this.dref = 16 * hi + lo ]']
    lines += ['abstract Color', '  r : Byte', '  g : Byte', '  b : Byte']
    for c in 'rgb':
        expression = f'{c}.hi = {c}.lo' if kind == 'nibbles' else f'{c} % 17 = 0'
        lines += [f'  {c}Repeated ?', f'  [ {c}Repeated <=> ({expression}) ]']
    lines += ['  xor representation', '    black', '    red', '    green', '    blue',
              '    shortHex', '    fullHex', '  code -> integer']
    for name, rgb in (('black', (0,0,0)), ('red', (255,0,0)), ('green', (0,255,0)), ('blue', (0,0,255))):
        condition = ' && '.join(f'{c} = {v}' for c, v in zip('rgb', rgb))
        lines += [f'  [ representation.{name} <=> ({condition}) ]']
    lines += ['  [ representation.shortHex <=> (rRepeated && gRepeated && bRepeated &&',
              '      no (representation.black ++ representation.red ++ representation.green ++ representation.blue)) ]',
              '  [ representation.fullHex <=> (no rRepeated || no gRepeated || no bRepeated) ]',
              '  [ code = (if representation.black then 1 else if representation.red then 2 else',
              '      if representation.green then 3 else if representation.blue then 4 else',
              '      if representation.shortHex then 5 else 6) ]', 'color : Color']
    return '\n'.join(lines)+'\n'


def generated():
    return {kind+'.cfr': model(kind) for kind in ('nibbles', 'divisibility')}


if __name__ == '__main__':
    for name, text in generated().items():
        (Path(__file__).parent/name).write_text(text)
