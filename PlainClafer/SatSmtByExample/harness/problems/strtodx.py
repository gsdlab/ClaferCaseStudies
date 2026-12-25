"""Independent sequential parser, strict Clafer decoder, and strtodx checking workloads."""
from pathlib import Path
from harness.common import named, require

MARKERS = b'EeSsFfDdLl'
PRINTED = b'.0f-79\0'


def parse(raw):
    require(len(raw) == 7 and raw[-1] == 0, 'Expected the original seven-byte driver')

    def digit(c):
        return 48 <= c <= 57

    p = 0
    while raw[p] in (9, 32):
        p += 1
    start = p
    sign = raw[p] if raw[p] in (43, 45) else None
    p += int(sign is not None)
    begin = p
    dot = None
    digits = 0
    while digit(raw[p]) or (raw[p] == 46 and dot is None):
        if raw[p] == 46:
            dot = p
        else:
            digits += 1
        p += 1
    end = p
    fractional = end - dot - 1 if dot is not None else 0
    result = {
        'start': start, 'sign': sign, 'mantissaStart': begin, 'mantissaEnd': end,
        'dot': dot, 'digits': digits, 'fractionalDigits': fractional,
    }
    if not digits:
        result.update(endPosition=0, exponent=None, magnitudeBeforeClamp=None,
                      magnitude=None, invalidRead=None)
        return result
    exponent = None
    value = 0
    negative = False
    if raw[p] in MARKERS:
        p += 1
        first = p
        exp_sign = raw[p] if raw[p] in (43, 45) else None
        negative = exp_sign == 45
        p += int(exp_sign is not None)
        digit_start = p
        states = []
        while digit(raw[p]):
            value = 10 * value + raw[p] - 48
            states.append((p, min(value, 313)))
            p += 1
        exponent = {
            'first': first, 'sign': exp_sign, 'digitStart': digit_start,
            'digitEnd': p, 'expValue': min(value, 313), 'states': states,
        }
    signed = -fractional + (-value if negative else value)
    magnitude = min(abs(signed), 307)
    first_read = next((bit for bit in range(6, 9) if magnitude & (1 << bit)), None)
    capped = min(value, 313)
    before = fractional + capped if negative else abs(capped - fractional)
    require(min(before, 307) == magnitude, 'Saturated parser must preserve the clamped exponent')
    result.update(
        endPosition=p, exponent=exponent, magnitudeBeforeClamp=before,
        magnitude=magnitude, invalidRead=first_read,
    )
    return result


def buffer(text, suffix=b''):
    require(len(text) <= 6 and len(suffix) <= 6 - len(text), 'Fixture exceeds the source buffer')
    return (text + suffix).ljust(7, b'\0')


FIXTURES = {
    'printed': PRINTED,
    'safe63': buffer(b'1e63'),
    'fault6': buffer(b'1e64'),
    'fault7': buffer(b'1e128'),
    'fault8': buffer(b'1e256'),
    'clamped': buffer(b'1e9999'),
    'fraction': buffer(b'.1e64'),
    'negative-exponent': buffer(b'.1e-63'),
    'signed': buffer(b'\t-1L99'),
    'empty': buffer(b' +.e9'),
    'second-dot': buffer(b'1..e99'),
    'no-exponent-digits': buffer(b'1e+xxx'),
    'early-nul': bytes((49, 0, 255, 69, 57, 57, 0)),
    'ignored-suffix': bytes((49, 101, 54, 52, 255, 128, 0)),
}


def binding(raw):
    return '\n'.join(f'[ all b : input.byte | b.position = {i} => b.value = {c} ]'
                     for i, c in enumerate(raw)) + '\n'


def fields(item):
    require('value' not in item, 'Expected a parser object')
    return named(item.get('elements', []))


def integer(item):
    require(type(item.get('value')) is int and not item.get('elements'), 'Expected an integer attribute')
    return item['value']


def sign_flags(parts, sign, neg_name='negative', pos_name='positive'):
    for name, symbol in ((neg_name, 45), (pos_name, 43)):
        require((name in parts) == (sign == symbol), 'Parser sign feature differs')
        if name in parts:
            require(not fields(parts[name]), 'Sign feature must be empty')


def decode(instance):
    roots = named(instance['elements'])
    require(set(roots) == {'input'}, 'Parser root changed')
    root = roots['input']
    require('value' not in root, 'Input must be an object')
    elements = root.get('elements', [])
    byte_objects = [x for x in elements if x['ident'] == 'byte']
    parts = named([x for x in elements if x['ident'] != 'byte'])
    positions = {}
    ids = {}
    for item in byte_objects:
        b = fields(item)
        require(set(b) == {'position', 'value'}, 'Byte fields changed')
        p, c = integer(b['position']), integer(b['value'])
        require(0 <= p < 7 and p not in positions and item['uid'] not in ids and 0 <= c < 256,
                'Input byte position, identity or value invalid')
        positions[p] = c
        ids[item['uid']] = p
    require(len(positions) == 7, 'Input must retain all seven bytes')
    raw = bytes(positions[i] for i in range(7))
    expected = parse(raw)
    scalar = {'start', 'mantissaStart', 'mantissaEnd', 'fractionalDigits', 'digits', 'endPosition'}
    expected_fields = scalar | {'head', 'mantissaStop', 'outcome'}
    if expected['dot'] is not None:
        expected_fields.add('dot')
    if expected['sign'] is not None:
        expected_fields.add('negative' if expected['sign'] == 45 else 'positive')
    require(set(parts) == expected_fields, 'Input parser fields changed')
    require(all(integer(parts[k]) == expected[k] for k in scalar), 'Mantissa cursor or count differs')

    def ref(item, position, targets=ids, children=False):
        require(item.get('value') in targets and targets[item['value']] == position,
                'Wrong parser reference')
        if not children:
            require(not item.get('elements'), 'Unexpected reference fields')

    ref(parts['head'], expected['start'])
    ref(parts['mantissaStop'], expected['mantissaEnd'])
    if 'dot' in parts:
        ref(parts['dot'], expected['dot'])
    sign_flags(parts, expected['sign'])
    outcome = fields(parts['outcome'])
    if not expected['digits']:
        require(set(outcome) == {'empty'} and not fields(outcome['empty']),
                'Expected early no-digit return')
        return raw, expected
    require(set(outcome) == {'number'}, 'Expected numeric mantissa')
    number = fields(outcome['number'])
    wanted = {'magnitudeBeforeClamp', 'magnitude'}
    if expected['exponent'] is not None:
        wanted.add('exponent')
    if expected['invalidRead'] is not None:
        wanted.add('invalidRead')
    require(set(number) == wanted, 'Numeric parser fields changed')
    for k in wanted - {'exponent'}:
        require(integer(number[k]) == expected[k], 'Exponent or first invalid read differs')
    exp = expected['exponent']
    if exp is not None:
        e = number['exponent']
        require('value' not in e, 'Exponent must be an object')
        items = e.get('elements', [])
        digits = [x for x in items if x['ident'] == 'digit']
        values = named([x for x in items if x['ident'] != 'digit'])
        wanted = {'first', 'digitStart', 'digitEnd', 'exponentStop', 'expValue'}
        if exp['sign'] is not None:
            wanted.add('expNegative' if exp['sign'] == 45 else 'expPositive')
        require(set(values) == wanted, 'Exponent fields changed')
        sign_flags(values, exp['sign'], 'expNegative', 'expPositive')
        ref(values['first'], exp['first'])
        ref(values['exponentStop'], exp['digitEnd'])
        for k in ('digitStart', 'digitEnd', 'expValue'):
            require(integer(values[k]) == exp[k], 'Exponent digit boundary or value differs')
        digit_ids = {item['uid']: ids.get(item.get('value')) for item in digits}
        require(len(digit_ids) == len(exp['states'])
                and set(digit_ids.values()) == {p for p, _ in exp['states']},
                'Exponent digit references differ')
        partial = dict(exp['states'])
        for item in digits:
            p = digit_ids[item['uid']]
            ref(item, p, children=True)
            v = named(item.get('elements', []))
            require(set(v) == {'accumulated'} | ({'predecessor'} if p > exp['digitStart'] else set()),
                    'Exponent digit fields changed')
            require(integer(v['accumulated']) == partial[p], 'Decimal recurrence differs')
            if 'predecessor' in v:
                ref(v['predecessor'], p - 1, digit_ids)
    return raw, expected


def decode_access(instance):
    roots = named(instance['elements'])
    require(set(roots) == {'access'}, 'Access root changed')
    value = fields(roots['access'])
    m = integer(value['magnitude'])
    require(0 <= m <= 307 and set(value) == {'magnitude'} | ({'invalidRead'} if m >= 64 else set()),
            'Access classifier shape differs')
    fault = integer(value['invalidRead']) if 'invalidRead' in value else None
    require(fault == next((b for b in range(6, 9) if m & (1 << b)), None), 'First read differs')
    return m, fault


def check_case(encoding, root, temporary, run):
    model = root / encoding['model']
    header = f'//# OPTIONS --import="{model.as_posix()}"\n'

    def scenario(label, text, cap=2, complete=True):
        path = Path(temporary) / (encoding['id'] + '-' + label + '.cfr')
        path.write_text(header + text)
        return run(path, label, cap, complete)

    mode = encoding['strtodx_case']
    if mode == 'witnesses':
        for label, raw in FIXTURES.items():
            rows = scenario(label, binding(raw))
            require(len(rows) == 1 and decode(rows[0])[0] == raw,
                    f'Exact source parser witness differs for {label}')
        require(not scenario('wrong-first-read', binding(FIXTURES['printed'])
                             + '[ input.outcome.number.invalidRead = 7 ]\n'),
                'Printed source must first access missing entry six')
        require(not scenario('safe-forced-fault', binding(FIXTURES['safe63'])
                             + '[ some input.outcome.number.invalidRead ]\n'),
                'Safe exponent 63 must not trigger an invalid table read')
    elif mode == 'synthesis':
        rows = run(model, 'synthesis', 1, False)
        require(len(rows) == 1 and decode(rows[0])[1]['invalidRead'] == encoding['strtodx_index'],
                'Missing or invalid source table-read witness')
        require(not scenario('empty-fault', '[ input.outcome.empty ]\n'),
                'Fault model must reject inputs with no mantissa digits')
    else:
        require(mode == 'classification', 'Unknown strtodx workload')
        rows = run(model, 'complete', 309, True)
        actual = {decode_access(row) for row in rows}
        require(len(actual) == 308, 'Power-table classification did not exhaust all 0..307 magnitudes')
        require(not scenario('safe63-fault', '[ access.magnitude = 63 && some access.invalidRead ]\n'),
                'Access classifier must keep magnitude 63 in bounds')
