"""Generate shared-character crossword models from the published dictionary."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from harness.problems.reference_problems import crossword_slots


def alternatives(terms):
    """Balance large disjunctions without altering dictionary membership."""
    if not terms:
        return '(0 = 1)'
    if len(terms) == 1:
        return terms[0]
    split = len(terms)//2
    return '('+alternatives(terms[:split])+' || '+alternatives(terms[split:])+')'


def model(data, pattern):
    words = data['words']
    slots = crossword_slots(pattern)
    if len(words) != len(set(words)) or not all(words):
        raise ValueError('Distinct strings require the source dictionary to have unique nonempty words')
    covered = {cell for _, cells in slots for cell in cells}
    if covered != {(r, c) for r, row in enumerate(pattern) for c, mark in enumerate(row) if mark == '*'}:
        raise ValueError('Review isolated cells: the native source leaves their character integers unconstrained')
    lengths = sorted({len(cells) for _, cells in slots})
    used_words = [word for word in words if len(word) in lengths]
    alphabet = sorted(set(''.join(used_words)))
    lines = [f'//# OPTIONS --minint=0 --maxint={len(slots)}',
             '// SSBE 8.17: shared character cells connect horizontal and vertical words.',
             '// Dictionary values are unique, so distinct text is equivalent to distinct source indices.',
             'abstract Cell -> string',
             '  [ '+alternatives(['this = '+json.dumps(c) for c in alphabet])+' ]',
             'abstract Entry', '  text -> string']
    for length in lengths:
        choices = [word for word in words if len(word) == length]
        lines += [f'abstract Length{length} : Entry',
                  '  [ '+alternatives(['text = '+json.dumps(word) for word in choices])+' ]']
    for r, row in enumerate(pattern):
        for c, cell in enumerate(row):
            if cell == '*':
                lines += [f'c{r}_{c} : Cell']
    for name, cells in slots:
        lines += [f'{name} : Length{len(cells)}',
                  '  [ text = '+' + '.join(f'c{r}_{c}' for r, c in cells)+' ]']
    lines += ['[ all disj a; b : Entry | a.text != b.text ]']
    return '\n'.join(lines)+'\n'


def ascii_model(data, pattern):
    """An integer-table encoding with a local word index for each length."""
    words, slots = data['words'], crossword_slots(pattern)
    if len(words) != len(set(words)) or not all(words):
        raise ValueError('Expected the source dictionary of unique nonempty words')
    if {cell for _, cells in slots for cell in cells} != {
            (r, c) for r, row in enumerate(pattern) for c, mark in enumerate(row) if mark == '*'}:
        raise ValueError('Review isolated cells before constraining their character codes')
    lengths = sorted({len(cells) for _, cells in slots})
    dictionaries = {length: [word for word in words if len(word) == length] for length in lengths}
    alphabet = set(''.join(word for choices in dictionaries.values() for word in choices))
    maximum = max(len(slots), *(len(choices) for choices in dictionaries.values()), *(ord(c) for c in alphabet))
    lines = [f'//# OPTIONS --minint=0 --maxint={maximum}',
             '// SSBE 8.17: character codes and per-length dictionary indices.',
             '// Every open cell belongs to an entry. Tables therefore determine its exact character.',
             'abstract Cell -> integer', f'  [ this >= {min(map(ord, alphabet))} && this <= {max(map(ord, alphabet))} ]',
             'abstract Entry', '  index -> integer']
    for length, choices in dictionaries.items():
        lines += [f'abstract Length{length} : Entry']
        lines += [f'  l{i} : Cell' for i in range(length)]
        lines += ['  [ '+alternatives([
            '('+' && '.join([f'index = {index}', *(f'l{i} = {ord(letter)}' for i, letter in enumerate(word))])+')'
            for index, word in enumerate(choices)])+' ]']
        # Words of different lengths cannot coincide; local indices are comparable only within a length.
        lines += [f'[ #Length{length}.index.dref = #Length{length} ]']
    for r, row in enumerate(pattern):
        lines += [f'c{r}_{c} : Cell' for c, cell in enumerate(row) if cell == '*']
    for name, cells in slots:
        lines += [f'{name} : Length{len(cells)}']
        lines += [f'  [ l{i}.dref = c{r}_{c}.dref ]' for i, (r, c) in enumerate(cells)]
    return '\n'.join(lines)+'\n'


def witness_model(filename, rows, ascii_codes=False):
    lines = [f'//# OPTIONS --import={filename}', '// Validate the published fill against every generic constraint.']
    for r, row in enumerate(rows):
        for c, letter in enumerate(row):
            if letter != ' ':
                lines += [f'[ c{r}_{c} = {ord(letter) if ascii_codes else json.dumps(letter)} ]']
    return '\n'.join(lines)+'\n'


if __name__ == '__main__':
    data = json.loads((ROOT/'instance.json').read_text())
    for key, case in data['cases'].items():
        (ROOT/(key+'.cfr')).write_text(model(data, case['pattern']))
        (ROOT/(key+'-ascii.cfr')).write_text(ascii_model(data, case['pattern']))
        if 'witness' in case:
            (ROOT/(key+'-witness.cfr')).write_text(witness_model(key+'.cfr', case['witness']))
            (ROOT/(key+'-ascii-witness.cfr')).write_text(witness_model(key+'-ascii.cfr', case['witness'], True))
