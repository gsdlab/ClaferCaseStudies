"""The book's Euler–Parker step: choose disjoint transversals by feature presence."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.problems.latin_mates import transversals


def generated(data):
    files = {}
    for case in 'abcd':
        square = data['cases'][case]['original']
        n = len(square)
        candidates = transversals(square)
        options = [f'//# OPTIONS --minint=0 --maxint={n}',
                   '// Choose exactly one transversal for each eventual mate symbol.',
                   '// Child presence selects a candidate; no Boolean enum is needed.',
                   f'{n}..{n} cover']
        for i, (_, columns) in enumerate(candidates):
            options += ['  // Columns, in row order: '+' '.join(map(str, columns)), f'  t{i}']
        files[f'{case}-options.cfr'] = '\n'.join(options)+'\n'
        constraints = [f'//# OPTIONS --import={case}-options.cfr',
                       f'// SSBE 12.3: exact cover of the original Knuth ({case}) square.',
                       '// All transversals are enumerated before this selection problem.']
        for r in range(n):
            for c in range(n):
                terms = [f'cover.t{i}' for i, (_, cols) in enumerate(candidates) if cols[r] == c]
                constraints += [f'// Cell ({r}, {c}).', '[ one ('+' ++ '.join(terms)+') ]']
        files[f'{case}.cfr'] = '\n'.join(constraints)+'\n'
    return files


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    data = json.loads((root.parent/'knuth-mates/instances.json').read_text())
    for name, text in generated(data).items():
        (root/name).write_text(text)
