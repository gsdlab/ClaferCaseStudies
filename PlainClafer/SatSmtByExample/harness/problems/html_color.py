"""Independent byte classifier, strict witness decoding and full-domain mismatch checks."""
from pathlib import Path
from harness.common import named, require


PRINTED = ((0,0,0), (255,0,0), (0,255,0), (0,0,255),
           (1,1,1), (0,0,1), (0,1,0), (17,0,0))
NAMES = ('black', 'red', 'green', 'blue', 'shortHex', 'fullHex')
ROUTES = ('black', 'red', 'green', 'blue', 'shortHex', 'rDifferent', 'gDifferent', 'bDifferent')


def classify(rgb):
    require(len(rgb) == 3 and all(type(v) is int and 0 <= v < 256 for v in rgb), 'Expected three bytes')
    for code, color in enumerate(PRINTED[:4], 1):
        if tuple(rgb) == color:
            return code
    return 5 if all(v // 16 == v % 16 for v in rgb) else 6


def route(rgb):
    code = classify(rgb)
    if code < 6:
        return NAMES[code-1]
    return next(c+'Different' for c,v in zip('rgb',rgb) if v//16 != v%16)


def decode(instance, kind):
    fields = named(instance['elements'])
    require(set(fields) == {'color'} and 'value' not in fields['color'], 'Color container changed')
    items = named(fields['color'].get('elements', []))
    flags = {c+'Repeated' for c in 'rgb'}
    require({'r','g','b','code','representation'} <= set(items)
            and set(items) <= {'r','g','b','code','representation'} | flags, 'Color fields changed')
    values = []
    for c in 'rgb':
        item = items[c]
        value = item.get('value')
        require(type(value) is int and 0 <= value < 256, 'Color channel is not a byte')
        values.append(value)
        if kind == 'nibbles':
            parts = named(item.get('elements', []))
            require(set(parts) == {'hi','lo'}, 'Nibble fields changed')
            for label, expected in (('hi', value//16), ('lo', value%16)):
                require(type(parts[label].get('value')) is int and parts[label]['value'] == expected
                        and not parts[label].get('elements'), 'Nibble differs from its byte')
        else:
            require(kind == 'divisibility' and not item.get('elements'), 'Unexpected byte children')
        flag = c+'Repeated'
        require((flag in items) == (value//16 == value%16), 'Repeated-nibble presence differs')
        if flag in items:
            require('value' not in items[flag] and not items[flag].get('elements'), 'Flag must use plain presence')
    rep = items['representation']
    require('value' not in rep, 'Representation must be a choice group')
    choices = named(rep.get('elements', []))
    code = classify(values)
    require(set(choices) == {NAMES[code-1]}, 'Representation violates source priority')
    choice = next(iter(choices.values()))
    require('value' not in choice and not choice.get('elements'), 'Representation must use plain presence')
    require(type(items['code'].get('value')) is int and items['code']['value'] == code
            and not items['code'].get('elements'), 'Return code differs')
    return tuple(values), code


def fixed(rgb):
    return '[ '+' && '.join(f'color.{c} = {v}' for c,v in zip('rgb',rgb))+' ]\n'


def check_case(encoding, root, temporary, run):
    model = root/encoding['model']
    kind, workload = encoding['color_encoding'], encoding['color_case']
    prefix = f'//# OPTIONS --import="{model.as_posix()}"\n'

    def scenario(label, constraint, cap=2, complete=True):
        path = Path(temporary)/(encoding['id']+'-'+label+'.cfr')
        path.write_text(prefix+constraint)
        return run(path,label,cap,complete)

    if workload == 'witnesses':
        for index,rgb in enumerate(PRINTED):
            rows = scenario(str(index),fixed(rgb))
            require(rows and {decode(row,kind) for row in rows} == {(rgb,classify(rgb))},
                    'Published color witness differs')
    elif workload == 'routes':
        for label in ROUTES:
            constraint = ('color.representation.'+label if label in NAMES else
                          {'rDifferent':'no color.rRepeated',
                           'gDifferent':'color.rRepeated && no color.gRepeated',
                           'bDifferent':'color.rRepeated && color.gRepeated && no color.bRepeated'}[label])
            rows = scenario(label,'[ '+constraint+' ]\n',1,False)
            require(len(rows) == 1 and route(decode(rows[0],kind)[0]) == label, 'Route witness differs')
    else:
        require(workload == 'equivalence', 'Unknown color workload')
        # A fixed valid input first establishes nonvacuity of the complete model.
        rows = scenario('consistency',fixed((17,34,51)))
        require(rows and {decode(row,kind) for row in rows} == {((17,34,51),5)}, 'Color base is inconsistent')
        # This closed form is checked against the actual C function on all 2^24 inputs.
        formula = ('if color.r = 0 && color.g = 0 && color.b = 0 then 1 else '
                   'if color.r = 255 && color.g = 0 && color.b = 0 then 2 else '
                   'if color.r = 0 && color.g = 255 && color.b = 0 then 3 else '
                   'if color.r = 0 && color.g = 0 && color.b = 255 then 4 else '
                   'if color.r % 17 = 0 && color.g % 17 = 0 && color.b % 17 = 0 then 5 else 6')
        require(not scenario('mismatch','[ color.code != ('+formula+') ]\n'),
                'Color model has a source-semantics counterexample')
    require(not scenario('priority',fixed((255,0,0))+'[ color.representation.shortHex ]\n'),
            'Named color lost priority over abbreviated hex')
