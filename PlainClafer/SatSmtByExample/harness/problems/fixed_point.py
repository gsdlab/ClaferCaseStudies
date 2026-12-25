"""Independent full-word semantics and checks for the Q8.8 examples."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from harness.common import named, require
from harness.native.floor_ceiling_native import word_floor, word_ceiling, word_divide


def equation_accepts(value, divisor):
    return word_ceiling(word_divide((value-256) % 65536, divisor)) == word_floor(word_divide(value, divisor))


def add_accepts(x, y):
    total = (x+y) % 65536
    return (word_floor(total) != (word_floor(x)+word_floor(y)) % 65536
            and word_ceiling(total) != (word_ceiling(x)+word_ceiling(y)) % 65536)


def classifier(value, divisor):
    """Closed input characterization, checked against all 65,536 word values."""
    high, low = divmod(value, 256)
    if divisor == 2:
        return ((high != 128 and high % 2 == 0)
                or (high < 128 and high % 2 == 1 and low <= 1)
                or (high > 128 and high % 2 == 1 and low in (0, 255)))
    require(divisor == 3, 'Unexpected divisor')
    return ((high < 128 and high % 3 == 0)
            or (high < 128 and high % 3 == 1 and low <= 2)
            or (high > 128 and high % 3 == 1)
            or (high > 128 and high % 3 == 0 and low >= 254)
            or (high > 128 and high % 3 == 2 and low == 0))


def classifier_constraint(divisor):
    high, low = 'x.whole.dref', 'x.fraction.dref'
    if divisor == 2:
        return (f'({high} != 128 && {high} % 2 = 0) || '
                f'({high} < 128 && {high} % 2 = 1 && {low} <= 1) || '
                f'({high} > 128 && {high} % 2 = 1 && ({low} = 0 || {low} = 255))')
    require(divisor == 3, 'Unexpected divisor')
    return (f'({high} < 128 && {high} % 3 = 0) || '
            f'({high} < 128 && {high} % 3 = 1 && {low} <= 2) || '
            f'({high} > 128 && {high} % 3 = 1) || '
            f'({high} > 128 && {high} % 3 = 0 && {low} >= 254) || '
            f'({high} > 128 && {high} % 3 = 2 && {low} = 0)')


def division_values(value, divisor):
    """Use full signed integers, independently of the model's bytewise division."""
    high, low = divmod(value, 256)
    signed = value if value < 32768 else value-65536
    magnitude = abs(signed)
    quotient, remainder = divmod(magnitude, divisor)
    mh, ml = divmod(magnitude, 256)
    qh, ql = divmod(quotient, 256)
    return {'inputWhole': high, 'inputFraction': low, 'divisor': divisor,
            'magnitudeWhole': mh, 'magnitudeFraction': ml,
            'quotientWhole': qh, 'quotientFraction': ql, 'remainder': remainder}, signed < 0


def integer(item):
    require(type(item.get('value')) is int and not item.get('elements'), 'Expected fixed-point integer field')
    return item['value']


def presence(item):
    require('value' not in item and not item.get('elements'), 'Expected plain fixed-point feature')


def decode_word(item):
    require('value' not in item, 'Word must contain its byte fields')
    fields = named(item.get('elements', []))
    expected = {'whole', 'fraction', 'ceilingWhole'}
    if 'fractional' in fields:
        expected.add('fractional')
        presence(fields['fractional'])
    require(set(fields) == expected, 'Word fields changed')
    high, low, ceiling = (integer(fields[name]) for name in ('whole', 'fraction', 'ceilingWhole'))
    require(0 <= high <= 255 and 0 <= low <= 255 and 0 <= ceiling <= 255, 'Word byte is out of range')
    value = 256*high+low
    require(('fractional' in fields) == (low != 0), 'Fractional presence differs')
    require(256*ceiling == word_ceiling(value), 'Word ceiling differs')
    return value


def decode_division(item, value, divisor):
    require('value' not in item, 'Division must contain its intermediate fields')
    fields = named(item.get('elements', []))
    expected, negative = division_values(value, divisor)
    keys = set(expected) | {'output'} | ({'negative'} if negative else set())
    require(set(fields) == keys, 'Division fields or sign changed')
    if negative:
        presence(fields['negative'])
    require(all(integer(fields[name]) == number for name, number in expected.items()),
            'Division intermediates differ from signed integer arithmetic')
    output = decode_word(fields['output'])
    require(output == word_divide(value, divisor), 'Signed division result differs')
    return output


def project_fixed(case, instance, compact=False, query=True):
    fields = named(instance['elements'])
    if case == 'add':
        expected = {'x', 'y'}
        if not compact:
            expected.add('total')
            if 'carry' in fields:
                expected.add('carry')
                presence(fields['carry'])
        require(set(fields) == expected, 'Addition fields changed')
        x, y = decode_word(fields['x']), decode_word(fields['y'])
        if not compact:
            require(decode_word(fields['total']) == (x+y) % 65536, 'Modular sum differs')
            require(('carry' in fields) == (x % 256+y % 256 >= 256), 'Addition carry differs')
        require(not query or add_accepts(x, y), 'Not an original modular-addition witness')
        return x, y
    divisor = int(case.rsplit('-', 1)[1])
    require(set(fields) == ({'x'} if compact else {'x', 'shifted', 'leftDivision', 'rightDivision'}),
            'Equation fields changed')
    x = decode_word(fields['x'])
    if not compact:
        shifted = decode_word(fields['shifted'])
        require(shifted == (x-256) % 65536, 'Subtracting Q8.8 one did not wrap correctly')
        decode_division(fields['leftDivision'], shifted, divisor)
        decode_division(fields['rightDivision'], x, divisor)
    require(not query or equation_accepts(x, divisor), 'Not an original fixed-point equation witness')
    return (x,)


def probes(case):
    if case == 'add':
        return ((0x03e0, 0x3f20), (0xffff, 1), (0x7fff, 0x8001), (0xff80, 0x0080),
                (0, 0), (0x0100, 0x0080), (0x0040, 0x0040), (0x00c0, 0x00c0),
                (0x8000, 0x8000), (0x00ff, 0), (0xffff, 0xffff))
    return tuple((value,) for value in (0, 1, 255, 256, 257, 258, 259, 511, 512,
                                       32512, 32767, 32768, 32769, 33024, 33025, 33279,
                                       65280, 65281, 65533, 65534, 65535))


def check_fixed_case(encoding, root, temporary, run):
    case, profile = encoding['fixed_case'], encoding['profile']
    model, base = root/encoding['model'], root/encoding['consistency_model']

    def validate(path, label, expected, fixed=None, compact=False, query=True):
        complete = fixed is not None or not expected
        instances = run(path, label, 2 if complete else 1, complete)
        require(bool(instances) == expected, 'Wrong fixed-point satisfiability: '+label)
        for instance in instances:
            values = project_fixed(case, instance, compact, query)
            require(fixed is None or fixed == values, 'Fixed-point inputs changed')
        require(fixed is None or not expected or len(instances) == 1,
                'Fixed inputs must have a unique fixed-point execution')

    if profile != 'compact':
        validate(base, 'base', True, query=False)
    if profile == 'equivalence':
        validate(model, 'equivalence', False)
        return
    validate(model, 'witness', True, compact=profile == 'compact')

    def check_probe(pair):
        index, values = pair
        constraint = ' && '.join(f'{name}.whole.dref = {value//256} && {name}.fraction.dref = {value%256}'
                                 for name, value in zip(('x', 'y'), values))
        if profile == 'source':
            path = Path(temporary)/(encoding['id']+f'-base-{index}.cfr')
            path.write_text(f'//# OPTIONS --import="{base.as_posix()}"\n[ {constraint} ]\n')
            validate(path, f'base-{index}', True, values, query=False)
        path = Path(temporary)/(encoding['id']+f'-probe-{index}.cfr')
        path.write_text(f'//# OPTIONS --import="{model.as_posix()}"\n[ {constraint} ]\n')
        expected = add_accepts(*values) if case == 'add' else equation_accepts(values[0], int(case[-1]))
        validate(path, f'probe-{index}', expected, values, compact=profile == 'compact')

    # A backend's probes are independent; retain the usual per-process limit.
    pool = ThreadPoolExecutor(max_workers=4)
    try:
        futures = [pool.submit(check_probe, pair) for pair in enumerate(probes(case))]
        for future in as_completed(futures):
            future.result()
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
