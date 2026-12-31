"""Generate the supplied boards with presence, integer, and comparator encodings."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OFFSETS = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))


def model(rows, encoding):
    height, width = len(rows), len(rows[0])
    lines = ['//# OPTIONS --minint=0 --maxint=8',
             '// Hidden cells remain free; there is no supplied total mine count.']
    if encoding == 'integers':
        lines += ['abstract Cell -> integer', '  [ this >= 0 && this <= 1 ]']
    lines += ['abstract Row']
    lines += [f'  c{c}'+(' : Cell' if encoding == 'integers' else ' ?') for c in range(width)]
    lines += [f'r{r} : Row' for r in range(height)]
    if encoding == 'network':
        lines += ['outside 0 // The source uses an empty one-cell border.']
    for r, row in enumerate(rows):
        for c, mark in enumerate(row):
            if mark == '?':
                continue
            cell = f'r{r}.c{c}'
            lines += [f'[ {cell} = 0 ]' if encoding == 'integers' else f'[ no {cell} ]']
            neighbours = [(r+dr, c+dc) for dr, dc in OFFSETS if 0 <= r+dr < height and 0 <= c+dc < width]
            names = [f'r{a}.c{b}' for a, b in neighbours]
            if encoding == 'presence':
                total = '#('+' ++ '.join(names)+')' if names else '0'
                lines += [f'[ {total} = {mark} ]']
            elif encoding == 'integers':
                lines += ['[ '+(' + '.join(names) if names else '0')+f' = {mark} ]']
            else:
                lines += [f'n{r}_{c}']
                wires = [f'r{r+dr}.c{c+dc}' if 0 <= r+dr < height and 0 <= c+dc < width else 'outside'
                         for dr, dc in OFFSETS]
                number = 0
                for length in range(7, 0, -1):
                    for j in range(length):
                        name = f'q{number}'
                        a, b = wires[j:j+2]
                        # Comparator constraints belong to the network, so paths
                        # to preceding comparator outputs share the same context.
                        lines += [f'  {name}', '    high ?', '    low ?',
                                  f'  [ {name}.high <=> ({a} || {b}) ]',
                                  f'  [ {name}.low <=> ({a} && {b}) ]']
                        wires[j:j+2] = [name+'.high', name+'.low']
                        number += 1
                count = int(mark)
                if count < 8:
                    lines += [f'  [ no {wires[count]} ]']
                if count:
                    lines += [f'  [ {wires[count-1]} ]']
    return '\n'.join(lines)+'\n'


def generated(data):
    result = {}
    for name, case in data['cases'].items():
        for encoding in ('presence', 'integers'):
            result[f'{name}-{encoding}.cfr'] = model(case['rows'], encoding)
    # The source's sorting-network program supplies only the initial board.
    result['board1-network.cfr'] = model(data['cases']['board1']['rows'], 'network')
    return result


if __name__ == '__main__':
    for name, text in generated(json.loads((ROOT/'instances.json').read_text())).items():
        (ROOT/name).write_text(text)
