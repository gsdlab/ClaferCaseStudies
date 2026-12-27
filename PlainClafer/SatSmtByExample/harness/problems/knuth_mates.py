"""Check fixed-square mates against transversal exact covers and the published matrices."""
import json
from functools import lru_cache
from pathlib import Path
from harness.problems.latin_squares import require, validate, decode
from harness.problems.latin_mates import mates, normalized, canonical_mate, transform_mate
from harness.problems.orthogonal_latin import validate_pair


@lru_cache(maxsize=None)
def complete_mates(first):
    result = mates(first)
    require(result['complete'], 'Independent mate enumeration was cut off')
    return result['mates']


def validate_fixture(data):
    first = validate(data['original'])
    reduced = validate(data['normalized'], True)
    require(normalized(first) == reduced, 'Driver normalization differs from fixture')
    originals = data['published_mates_original']
    moved = data['published_mates_normalized']
    require(len(originals) == len(moved), 'Published witness counts differ between conventions')
    for original, transformed in zip(originals, moved):
        original = validate_pair(first, original)[1]
        transformed = validate_pair(reduced, transformed, True)[1]
        require(canonical_mate(original) == original, 'Published mate first column is not ascending')
        require(transform_mate(first, original) == transformed, 'Published mate coordinate mapping differs')
        require(transform_mate(first, transformed, reverse=True) == original, 'Mate transformation is not reversible')
    require(len({tuple(map(tuple, m)) for m in originals}) == len(originals), 'Published mates repeat')


def fixed(square):
    return '\n'.join(f'[ r[{r}].c[{c}] = {value} ]' for r, row in enumerate(square)
                     for c, value in enumerate(row))+'\n'


def check_case(encoding, root, temporary, run):
    case, convention = encoding['knuth_case'], encoding['convention']
    data = json.loads((root/'knuth-mates/instances.json').read_text())['cases'][case]
    validate_fixture(data)
    first = validate(data[convention])
    n = len(first)
    workload = encoding['mate_workload']
    expected = None
    if workload == 'complete':
        expected = complete_mates(first)
        published = frozenset(validate(m) for m in data['published_mates_'+convention])
        require(expected == published, 'Exhaustive independent mates differ from published result')
    elif workload == 'published-witnesses':
        expected = {validate(m) for m in data['published_mates_'+convention]}
        require(expected, 'Published witness profile has no witnesses')
    elif workload == 'witness':
        expected = {validate(data['published_mates_'+convention][0])}
    else:
        require(workload == 'synthesis', 'Unknown fixed-square workload')

    # Establish consistency with orthogonality removed before accepting an empty mate set.
    cyclic = tuple(tuple((r+c) % n for c in range(n)) for r in range(n))
    base = root/encoding['consistency_model']
    path = Path(temporary)/(encoding['id']+'-consistency.cfr')
    path.write_text(f'//# OPTIONS --import="{base.as_posix()}"\n'+fixed(cyclic))
    rows = run(path, 'consistency', 2, True)
    require(rows and {decode(row, n, 'integers') for row in rows} == {cyclic},
            'Latin base is not consistent with its known witness')

    if workload == 'published-witnesses':
        rows = []
        for index, mate in enumerate(sorted(expected)):
            path = Path(temporary)/(encoding['id']+f'-witness-{index}.cfr')
            model = root/encoding['model']
            path.write_text(f'//# OPTIONS --import="{model.as_posix()}"\n'+fixed(mate))
            images = run(path, f'witness-{index}', 2, True)
            require(images and {decode(row, n, 'integers') for row in images} == {mate},
                    'A fixed published mate was rejected or changed')
            rows += images
    else:
        cap = len(expected)+1 if expected else 2 if expected is not None else 1
        rows = run(root/encoding['model'], 'mates', cap, expected is not None)
    actual = set()
    for row in rows:
        mate = decode(row, n, 'integers')
        require(canonical_mate(mate) == mate, 'Mate first column is not ascending')
        validate_pair(first, mate)
        actual.add(mate)
    if expected is not None:
        require(actual == expected, 'Complete Clafer mate set differs from independent result')
    else:
        require(actual, 'Mate synthesis requires a validated witness')

    # Relabeling the fixed first square yields a Latin square that is not its mate.
    negative = canonical_mate(first)
    path = Path(temporary)/(encoding['id']+'-repeated.cfr')
    model = root/encoding['unfixed_mate_model']
    path.write_text(f'//# OPTIONS --import="{model.as_posix()}"\n'+fixed(negative))
    require(not run(path, 'repeated', 2, True), 'Repeated ordered pairs were accepted')
