"""Exact-rational checks for the mathematical floor/ceiling exercises."""
from fractions import Fraction
from math import ceil, floor
from pathlib import Path
from harness.common import named, require


def integer(item):
    require(type(item.get('value')) is int and not item.get('elements'),
            'Expected an integer floor/ceiling field')
    return item['value']


def real(item):
    value = item.get('value')
    require(isinstance(value, dict) and value.get('type') == 'real'
            and isinstance(value.get('exact'), str) and not item.get('elements'),
            'Expected an exact real floor/ceiling field')
    return Fraction(value['exact'])


def rounded(item):
    require('value' not in item, 'Rounded must contain its value and bounds')
    fields = named(item.get('elements', []))
    require(set(fields) == {'value', 'floorValue', 'ceilingValue'},
            'Rounded fields changed')
    value = real(fields['value'])
    require(integer(fields['floorValue']) == floor(value)
            and integer(fields['ceilingValue']) == ceil(value),
            'Floor or ceiling differs from exact rational arithmetic')
    return value


def inequality_holds(letter, x, n):
    return {
        'a': (floor(x) < n) == (x < n),
        'b': (n < ceil(x)) == (n < x),
        'c': (n <= floor(x)) == (n <= x),
        'd': (floor(x) <= n) == (x <= n),
    }[letter]


def additivity_witness(x, y):
    return (floor(x+y) != floor(x)+floor(y)
            and ceil(x+y) != ceil(x)+ceil(y))


def equation_holds(divisor, x):
    return ceil((x-1)/divisor) == floor(x/divisor)


def project_floor(case, instance, query=True, parity=False):
    """Validate every auxiliary field, then return just the independent inputs."""
    fields = named(instance['elements'])
    if case == 'additivity':
        require(set(fields) == {'x', 'y', 'total'}, 'Additivity fields changed')
        x, y, total = (rounded(fields[name]) for name in ('x', 'y', 'total'))
        require(total == x+y, 'Real sum differs')
        require(not query or additivity_witness(x, y), 'Not an additivity witness')
        return x, y
    if case.startswith('equation-'):
        divisor = int(case.rsplit('-', 1)[1])
        require(set(fields) == {'x', 'lowerArgument', 'current'}, 'Equation fields changed')
        x = real(fields['x'])
        require(rounded(fields['lowerArgument']) == (x-1)/divisor
                and rounded(fields['current']) == x/divisor,
                'Equation does not use exact real division')
        require(not query or equation_holds(divisor, x), 'Equation is false')
        return (x,)
    if case.startswith('inequality-'):
        require(set(fields) == {'x', 'n'}, 'Inequality fields changed')
        x, n = rounded(fields['x']), integer(fields['n'])
        require(not query or not inequality_holds(case[-1], x, n),
                'Not an inequality counterexample')
        return x, n
    if case.startswith('halves-'):
        expected = {'n', 'half', 'upperArgument', 'lowerArgument'}
        if parity:
            expected.add('quotient')
            if 'odd' in fields:
                expected.add('odd')
                require('value' not in fields['odd'] and not fields['odd'].get('elements'),
                        'Parity must be a plain optional feature')
        require(set(fields) == expected, 'Halves fields changed')
        n = integer(fields['n'])
        require(not parity or n == 2*integer(fields['quotient'])+int('odd' in fields),
                'Parity decomposition differs')
        require(rounded(fields['half']) == Fraction(n, 2)
                and rounded(fields['upperArgument']) == Fraction(n+1, 2)
                and rounded(fields['lowerArgument']) == Fraction(n-1, 2),
                'Halves do not use exact real division')
        holds = (ceil(Fraction(n, 2)) == floor(Fraction(n+1, 2)) if case[-1] == 'a'
                 else floor(Fraction(n, 2)) == ceil(Fraction(n-1, 2)))
        require(not query or not holds, 'Not a halves counterexample')
        return (n,)
    raise ValueError('Unknown floor/ceiling case: '+case)


def fix_real(reference, value):
    value = Fraction(value)
    # Multiplying the real-valued reference keeps arithmetic exact; a decimal
    # literal division can be evaluated in fixed-point decimal before coercion.
    return f'{reference} * {value.denominator} = {value.numerator}'


def check_floor_case(encoding, root, temporary, run):
    """run(path, name, cap, complete) uses the ordinary logged CLI invocation."""
    case = encoding['floor_case']
    model = root/encoding['model']
    if case.startswith('source-'):
        require(not run(model, 'guards', 2, True), 'Original guards unexpectedly consistent')
        return

    def query(path, label, expected, fixed=None, body=True):
        instances = run(path, label, 2 if fixed is not None or not expected else 1,
                        fixed is not None or not expected)
        require(bool(instances) == expected, 'Wrong satisfiability for '+label)
        for instance in instances:
            inputs = project_floor(case, instance, body, encoding.get('parity', False))
            require(fixed is None or inputs == fixed, 'Fixed floor/ceiling inputs changed')
        require(fixed is None or not expected or len(instances) == 1,
                'Fixed floor/ceiling inputs must have exactly one execution')

    def constrained(base, label, constraint):
        path = Path(temporary)/(encoding['id']+'-'+label+'.cfr')
        path.write_text(f'//# OPTIONS --import="{base.as_posix()}"\n[ {constraint} ]\n')
        return path

    if case.startswith(('inequality-', 'halves-', 'equation-')):
        base = root/encoding['consistency_model']
        query(base, 'base', True, body=False)
    else:
        base = model
    expected = case in ('additivity', 'equation-2', 'equation-3', 'inequality-d')
    if encoding.get('execution_only', False):
        require(case.startswith('halves-'), 'Execution-only profile requires the half-step model')
    elif encoding.get('parity', False):
        # Together these cases cover all integers; quotient stays unbounded.
        for bit in (0, 1):
            label = 'parity-'+str(bit)
            path = constrained(model, label, 'odd' if bit else 'no odd')
            query(path, label, False)
    else:
        query(model, 'query', expected)

    if case == 'additivity':
        probes = [(Fraction(1, 2), Fraction(1, 2)), (Fraction(-3, 4), Fraction(-1, 4)),
                  (Fraction(31, 8), Fraction(505, 8)), (Fraction(1, 4), Fraction(1, 4)),
                  (Fraction(3, 4), Fraction(3, 4)), (Fraction(0), Fraction(1, 2))]
        for i, (x, y) in enumerate(probes):
            path = constrained(model, f'probe-{i}',
                               fix_real('x.value.dref', x)+' && '+fix_real('y.value.dref', y))
            query(path, f'probe-{i}', additivity_witness(x, y), (x, y))
    elif case.startswith('equation-'):
        divisor = int(case[-1])
        for i, x in enumerate(Fraction(divisor*k)+offset for k in (-2, 0, 2)
                              for offset in (Fraction(-1, 4), Fraction(0), Fraction(1, 2),
                                             Fraction(1), Fraction(5, 4))):
            path = constrained(model, f'probe-{i}', fix_real('x.dref', x))
            query(path, f'probe-{i}', equation_holds(divisor, x), (x,))
        characterization = (f'(lowerArgument.ceilingValue.dref = current.floorValue.dref) <=> '
                            f'({divisor} * current.floorValue.dref <= x.dref && '
                            f'x.dref <= {divisor} * current.floorValue.dref + 1)')
        path = constrained(base, 'characterization', '!('+characterization+')')
        query(path, 'characterization', False)
    elif case.startswith('inequality-'):
        probes = [(Fraction(-5, 4), -1), (Fraction(-1), -1), (Fraction(-3, 4), -1),
                  (Fraction(0), 0), (Fraction(1, 2), 0), (Fraction(1), 0),
                  (Fraction(2000000000001, 2), 1000000000000)]
        for i, (x, n) in enumerate(probes):
            constraint = fix_real('x.value.dref', x)+f' && n = {n}'
            path = constrained(base, f'base-probe-{i}', constraint)
            query(path, f'base-probe-{i}', True, (x, n), body=False)
            path = constrained(model, f'probe-{i}', constraint)
            query(path, f'probe-{i}', not inequality_holds(case[-1], x, n), (x, n))
    elif case.startswith('halves-'):
        for n in (-1000000000001, -2, -1, 0, 1, 2, 1000000000001):
            label = 'base-probe-'+str(n)
            path = constrained(base, label, f'n = {n}')
            query(path, label, True, (n,), body=False)
