"""Independent integer shifts and strict decoding for the complete 64-bit source instance."""
from pathlib import Path
from harness.common import named, require

MAGIC = 0x79C52DD0991ABF60


def windows(value):
    require(type(value) is int and 0 <= value < 1 << 64, 'Expected an unsigned 64-bit word')
    return tuple((value >> i) & 63 for i in range(64))


def validate_word(value):
    chunks = windows(value)
    require(value < 1 << 63, 'The native source requires a zero sign bit')
    require(set(chunks) == set(range(64)), 'The 64 zero-padded windows must be distinct')
    # Each isolated bit must recover its own position through the source lookup.
    table = {chunk: i for i, chunk in enumerate(chunks)}
    require(all(table[(value // (1 << i)) & 63] == i for i in range(64)),
            'The generated lookup table does not recover every single-bit position')
    return value


def decode(instance, source=True):
    nodes = named(instance['elements'])
    require(set(nodes) == {f'p{i}' for i in range(64)}, 'Expected all 64 bit positions')
    require(len({node['uid'] for node in nodes.values()}) == 64, 'Position identities must be distinct')
    value, actual = 0, []
    for i in range(64):
        node = nodes[f'p{i}']
        require('value' not in node, 'A position contains its fields, not a reference')
        fields = named(node.get('elements', []))
        required = {'window'} | ({'successor'} if i < 63 else set())
        require(required <= fields.keys() <= required | {'bit'}, 'Position fields changed')
        if 'bit' in fields:
            require('value' not in fields['bit'] and not fields['bit'].get('elements'),
                    'A bit must use plain feature presence')
            value |= 1 << i
        window = fields['window']
        require(type(window.get('value')) is int and 0 <= window['value'] <= 63
                and not window.get('elements'), 'Invalid six-bit window')
        actual.append(window['value'])
        if i < 63:
            link = fields['successor']
            require(link.get('value') == nodes[f'p{i+1}']['uid'] and not link.get('elements'),
                    'The fixed successor chain changed')
    require(tuple(actual) == windows(value), 'Window values differ from independent integer shifts')
    if source:
        validate_word(value)
    return value


def fixed_word(value):
    windows(value)
    return '[ '+' && '.join(('' if value & (1 << i) else 'no ')+f'p{i}.bit'
                             for i in range(64))+' ]\n'


def check_case(encoding, root, temporary, run):
    case = encoding['de_bruijn_case']
    require(case in ('weighted', 'recursive', 'weighted-witness', 'recursive-witness', 'equivalence'),
            'Unknown de Bruijn workload')
    model = root/encoding['model']

    def fixed(base, value, label):
        path = Path(temporary)/(encoding['id']+'-'+label+'.cfr')
        path.write_text(f'//# OPTIONS --import="{base.as_posix()}"\n'+fixed_word(value))
        return run(path, label, 2, True)

    if case == 'equivalence':
        base = root/'de-bruijn/recursive-base.cfr'
        # Check consistency and boundary padding before asking for a proof.
        for value in (0, 1 << 63, (1 << 64)-1, MAGIC):
            rows = fixed(base, value, str(value))
            require(len(rows) == 1 and decode(rows[0], source=False) == value,
                    'Each fixed word must have one complete window assignment')
        require(not run(model, 'proof', 2, True), 'Window definitions have a counterexample')
        return
    witness = case.endswith('-witness')
    rows = run(model, 'witness' if witness else 'synthesis', 2 if witness else 1, witness)
    require(len(rows) == 1, 'A valid de Bruijn instance is required')
    value = decode(rows[0])
    if witness:
        require(value == MAGIC, 'The published word changed')
    else:
        for invalid in (0, 1 << 63):
            require(not fixed(model, invalid, 'reject-'+str(invalid)),
                    'Invalid zero or high-sign-bit word was accepted')
