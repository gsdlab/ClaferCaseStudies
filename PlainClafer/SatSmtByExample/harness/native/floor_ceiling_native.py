"""Reviewed original Q8.8 programs and separate exact-real reference queries."""
import contextlib
import io
import runpy


def require(condition, message):
    if not condition:
        raise ValueError(message)


def word_floor(value):
    return value & 0xff00


def word_ceiling(value):
    return ((value & 0xff00)+256) % 65536 if value & 255 else value


def word_divide(value, divisor):
    signed = value if value < 32768 else value-65536
    return ((1 if signed >= 0 else -1)*(abs(signed)//divisor)) % 65536


def exact_queries(z3, problem):
    x, y, n = z3.Real('exact_x'), z3.Real('exact_y'), z3.Int('exact_n')
    fl = z3.ToInt
    ce = lambda value: -z3.ToInt(-value)
    if problem == 1:
        queries = {'witness': (z3.And(fl(x+y) != fl(x)+fl(y), ce(x+y) != ce(x)+ce(y)), 'sat')}
    elif problem == 2:
        queries = {}
        for divisor in (2, 3):
            equation = ce((x-1)/divisor) == fl(x/divisor)
            interval = z3.And(divisor*fl(x/divisor) <= x, x <= divisor*fl(x/divisor)+1)
            queries[str(divisor)] = (z3.Xor(equation, interval), 'unsat')
    elif problem == 3:
        queries = {
            'a': (z3.Xor(fl(x) < n, x < n), 'unsat'),
            'b': (z3.Xor(n < ce(x), n < x), 'unsat'),
            'c': (z3.Xor(n <= fl(x), n <= x), 'unsat'),
            'd': (z3.Xor(fl(x) <= n, x <= n), 'sat'),
        }
    else:
        nr = z3.ToReal(n)
        queries = {'a': (ce(nr/2) != fl((nr+1)/2), 'unsat'),
                   'b': (fl(nr/2) != ce((nr-1)/2), 'unsat')}
    results = {}
    for name, (query, expected) in queries.items():
        solver = z3.Solver()
        solver.set(timeout=15000)
        solver.add(query)
        status = str(solver.check())
        if problem == 4 and status == 'unknown':
            result = {'result': 'unsat', 'direct_result': status,
                      'direct_reason': solver.reason_unknown(),
                      'proof': 'Both parity cases n=2*k and n=2*k+1, with unbounded integer k.'}
            for parity in (0, 1):
                split = z3.Solver()
                split.set(timeout=15000)
                split.add(query, n == 2*z3.Int('parity_quotient')+parity)
                require(split.check() == z3.unsat, 'Exact half-step parity proof did not complete')
            results[name] = result
            continue
        require(status == expected, 'Exact-real reference differs: '+name+' ('+status+')')
        result = {'result': status}
        if status == 'sat':
            model = solver.model()
            if problem == 1:
                a, b = (model.eval(v).as_fraction() for v in (x, y))
                from harness.problems.floor_ceiling import additivity_witness
                require(additivity_witness(a, b), 'Invalid native exact-real addition witness')
                result['inputs'] = [str(a), str(b)]
            else:
                a, b = model.eval(x).as_fraction(), model.eval(n).as_long()
                from harness.problems.floor_ceiling import inequality_holds
                require(not inequality_holds('d', a, b), 'Invalid native exact-real counterexample')
                result['inputs'] = [str(a), b]
        results[name] = result
    return results


def check_floor_native(z3, problem, path):
    with contextlib.redirect_stdout(io.StringIO()) as captured:
        ns = runpy.run_path(str(path))
    solver = ns['s']
    output = captured.getvalue().splitlines()[0]
    require(output == ('sat' if problem <= 2 else 'unsat'), 'Original source result differs')
    result = {'original_result': output}
    # Compare the original helpers at signed, unsigned, fractional and wrap boundaries.
    for value in (0, 1, 255, 256, 257, 32512, 32767, 32768, 65280, 65535):
        word = z3.BitVecVal(value, 16)
        require(z3.simplify(ns['floor'](word)).as_long() == word_floor(value)
                and z3.simplify(ns['ceiling'](word)).as_long() == word_ceiling(value),
                'Original fixed-point helper differs')
    if problem == 1:
        model = solver.model()
        x, y = (model.eval(ns[name]).as_long() for name in ('x', 'y'))
        total = (x+y) % 65536
        require(word_floor(total) != (word_floor(x)+word_floor(y)) % 65536
                and word_ceiling(total) != (word_ceiling(x)+word_ceiling(y)) % 65536,
                'Original modular addition witness is invalid')
        result['word_inputs'] = [x, y]
    elif problem == 2:
        active = 's.add(ceiling((x-0x100)/2) == floor(x/2))'
        inactive = '#s.add(ceiling((x-0x100)/3) == floor(x/3))'
        code = path.read_text()
        require(code.count(active) == 1 and code.count(inactive) == 1,
                'Original equation alternatives changed')
        other = {}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(code.replace(active, '#'+active).replace(inactive, inactive[1:]), str(path), 'exec'), other)
        witnesses = {}
        for divisor, namespace in ((2, ns), (3, other)):
            require(namespace['s'].check() == z3.sat, 'Original equation is not SAT')
            x = namespace['s'].model().eval(namespace['x']).as_long()
            require(word_ceiling(word_divide((x-256) % 65536, divisor))
                    == word_floor(word_divide(x, divisor)), 'Original signed-division witness is invalid')
            witnesses[str(divisor)] = x
        result['word_inputs'] = witnesses
    else:
        assertions = list(solver.assertions())
        require(len(assertions) == (4 if problem == 3 else 3), 'Original assertion structure changed')
        guards = z3.Solver()
        guards.add(*assertions[:-1])
        require(guards.check() == z3.unsat, 'Original contradictory guard changed')
        comparisons = assertions[1:-1]
        require(all(term.decl().kind() == z3.Z3_OP_SLT
                    and term.arg(1).as_long() == 32768 and term.arg(0).size() == 16
                    for term in comparisons), 'Expected signed comparison with minimum 16-bit value')
        result.update(base_result='unsat', consequence='Original UNSAT is vacuous: signed 16-bit values cannot be less than 0x8000.')
    result['separate_exact_real_reference'] = exact_queries(z3, problem)
    return result
