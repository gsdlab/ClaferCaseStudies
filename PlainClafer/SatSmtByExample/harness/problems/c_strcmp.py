"""The exact bounded driver of the custom C string comparison example."""
from pathlib import Path
from harness.common import named, require


def expected():
    # Python compares the complete byte strings, independently of C subtraction.
    return {(a,b,(bytes((a,0)) > bytes((b,0)))-(bytes((a,0)) < bytes((b,0))))
            for a in range(97,123) for b in range(97,123)}


def decode(instance):
    fields = named(instance['elements'])
    require(set(fields) == {'left','right','difference','result'}, 'String-comparison structure changed')
    letters = []
    for side in ('left','right'):
        require('value' not in fields[side], 'Input must contain bytes')
        chars = named(fields[side].get('elements', []))
        require(set(chars) == {'letter','terminator'}, 'Input buffer shape changed')
        for label in chars:
            require(type(chars[label].get('value')) is int and not chars[label].get('elements'), 'Expected byte value')
        require(chars['terminator']['value'] == 0 and 97 <= chars['letter']['value'] <= 122,
                'Input violates original driver assumptions')
        letters.append(chars['letter']['value'])
    for label in ('difference','result'):
        require(type(fields[label].get('value')) is int and not fields[label].get('elements'), 'Expected integer result')
    a,b = letters
    require(fields['difference']['value'] == a-b, 'Internal unsigned-byte difference changed')
    result = fields['result']['value']
    require((a,b,result) in expected(), 'Custom comparison result differs')
    return a,b,result


def check_case(encoding, root, temporary, run):
    model = root/encoding['model']
    rows = run(model,'comparisons',677,True)
    require({decode(row) for row in rows} == expected(), 'Complete bounded comparison set differs')
    path = Path(temporary)/(encoding['id']+'-wrong-sign.cfr')
    path.write_text(f'//# OPTIONS --import="{model.as_posix()}"\n'
                    '[ left.letter = 97 && right.letter = 99 && result >= 0 ]\n')
    require(not run(path,'wrong-sign',2,True), 'Wrong comparison sign accepted')
