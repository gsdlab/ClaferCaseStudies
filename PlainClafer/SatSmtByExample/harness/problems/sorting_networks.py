"""Independent operational evaluation and strict decoding of fixed networks."""
import itertools
import json
from functools import lru_cache
from pathlib import Path
from harness.common import STUDY_ROOT as ROOT, named, require


@lru_cache(maxsize=None)
def network_pairs(size, broken=False):
    case = json.loads((ROOT/'sorting-networks/instances.json').read_text())['networks'][str(size)]
    pairs = []
    for layer in case['layers']:
        used = set()
        for pair in layer:
            require(len(pair) == 2 and all(type(i) is int and 0 <= i < size for i in pair)
                    and pair[0] < pair[1] and not used.intersection(pair), 'Invalid comparator layer')
            used.update(pair)
            pairs.append(tuple(pair))
    require(len(pairs) == {4:5, 32:185}[size], 'Published comparator count changed')
    return tuple(pairs[:-1] if broken else pairs)


def evaluate_network(inputs, broken=False):
    """Exchange values in place, retaining each pair after its comparison."""
    values = list(inputs)
    gates = []
    for a, b in network_pairs(len(values), broken):
        if values[a] > values[b]:
            values[a], values[b] = values[b], values[a]
        gates.append((values[a], values[b]))
    return tuple(values), tuple(gates)


def sorting_expected(encoding):
    if encoding['id']=='sorting-presence-32-broken-witness':
        return {tuple(int(i in (0,1,2,4)) for i in range(32))}
    if encoding['id'].endswith('-broken-counterexample'):
        domain = (0,1) if encoding['projection'].startswith('sorting-presence') else range(-2,3)
        return {inputs for inputs in itertools.product(domain, repeat=4)
                if evaluate_network(inputs, broken=True)[0] != tuple(sorted(inputs))}
    if encoding['id'].endswith('-counterexample'):
        return set()
    domain = (0,1) if encoding['projection'].startswith('sorting-presence') else range(-2,3)
    require(encoding['projection'].endswith('-4'), 'Only four-input networks have complete enumeration workloads')
    return set(itertools.product(domain, repeat=4))


def sorting_probes(size, presence, bounded=False):
    """Concrete totality checks, not an exhaustive proof over the input domain."""
    if presence:
        rows = [tuple(int(i < count) for i in range(size)) for count in range(size+1)]
        rows += [tuple(i % 2 for i in range(size)), tuple(int(i == size-1) for i in range(size))]
    elif bounded:
        rows = [(n,)*size for n in range(-2,3)] + [tuple((i%5)-2 for i in range(size))]
    else:
        rows = [tuple(range(size)), tuple(reversed(range(size))), (0,)*size,
                tuple((i%5)-2 for i in range(size)), tuple((-1 if i%2 else 1)*(2**80+i) for i in range(size))]
    return tuple(dict.fromkeys(rows))


def integer_constant(value):
    """Preserve large Z3 probe values despite the frontend's literal limit."""
    require(type(value) is int, 'Expected an integer constant')
    if value < 0:
        return '(0 - '+integer_constant(-value)+')'
    if value < 1000000000:
        return str(value)
    quotient, remainder = divmod(value,1000000000)
    return f'({integer_constant(quotient)} * 1000000000 + {remainder})'


def project_sorting(kind, instance):
    pieces = kind.split('-')
    require(pieces[:1] == ['sorting'] and pieces[1] in ('presence','integers'), 'Unknown sorting projection')
    presence, size, broken = pieces[1] == 'presence', int(pieces[2]), pieces[3:] == ['broken']
    require(len(pieces) == (4 if broken else 3), 'Invalid sorting projection')

    def values(obj, fields):
        require('value' not in obj, 'Sorting container cannot be a reference')
        children = named(obj.get('elements',[]))
        require(set(children) <= set(fields) if presence else set(children) == set(fields),
                'Sorting wire declarations changed')
        for child in children.values():
            require(not child.get('elements'), 'Unexpected sorting wire children')
            require('value' not in child if presence else type(child.get('value')) is int,
                    'Sorting wire type changed')
        return tuple(int(field in children) if presence else children[field]['value'] for field in fields)

    roots = named(instance['elements'])
    pairs = network_pairs(size,broken)
    require(set(roots) == {'inputs','outputs'} | {f'gate{i}' for i in range(len(pairs))},
            'Sorting network structure changed')
    fields = [f'x{i}' for i in range(size)]
    inputs = values(roots['inputs'],fields)
    output, gates = evaluate_network(inputs,broken)
    for number, expected in enumerate(gates):
        require(values(roots[f'gate{number}'],['low','high']) == expected, 'Comparator output changed')
    require(values(roots['outputs'],fields) == output, 'Sorting output wiring changed')
    require(sorted(output) == sorted(inputs), 'Sorting network changed the input multiset')
    require(output != tuple(sorted(inputs)) if broken else output == tuple(sorted(inputs)),
            'Broken network lacks a counterexample' if broken else 'Output is not sorted')
    return inputs
