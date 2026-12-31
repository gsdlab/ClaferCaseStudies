"""Generate the book's labeled circular seating instances."""
from pathlib import Path


def model(couples):
    lines = [f'//# OPTIONS --minint=0 --maxint={couples}',
             f'// SSBE 22.3: {couples} couples; the first seat is occupied by a man.',
             '// Rotations and reflections remain distinct, as in the source.',
             'abstract Couple']
    lines += [f'c{i} : Couple' for i in range(couples)]
    lines += ['', 'abstract Place', '  man -> Couple', '  woman -> Couple', '  following -> Place',
              '  [ woman != man && woman != following.man ]']
    for i in range(couples):
        lines += [f'p{i} : Place', f'  [ following = p{(i+1) % couples} ]']
    lines += ['[ #Place.man.dref = #Couple ]', '[ #Place.woman.dref = #Couple ]']
    return '\n'.join(lines)+'\n'


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    for couples in (2, 3, 4, 5):
        (root/f'{couples}.cfr').write_text(model(couples))
