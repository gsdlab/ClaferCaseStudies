"""Literal source point equations, distinct from actual C early-return execution."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from harness.problems.xml_digits import (ranges, specification, named, plain, require, project_xml,
                        optimized_execution, original_result, accepted_inputs, input_probes)


def smt_ranges(mutated=False):
    result = ranges()
    if mutated:
        mutation = specification()['smt_mutation']
        i = mutation['index']
        result[i] = mutation['lower'], result[i][1]
    return result


def literal_flags(value, mutated=False):
    require(type(value) is int and 0 <= value < 65536, 'SMT input must be a complete 16-bit word')
    flags, reached, successes = {}, True, []
    for i, (low, high) in enumerate(smt_ranges(mutated), 1):
        condition = low <= value <= high
        success = reached and condition
        continuation = reached and not success
        flags.update({f'f1_p{i}_1': reached, f'f1_c{i}': condition,
                      f'f1_p{i}_2': success, f'f1_p{i}_3': continuation})
        successes.append(success)
        reached = continuation
    flags.update(f1_p16=reached, f1_returns_false=reached, f1_returns_true=any(successes))
    reached, successes = True, []
    for i, (low, high) in enumerate(ranges(), 1):
        below, at_most = value < low, value <= high
        early_false = reached and below
        second_test = reached and not early_false
        success = second_test and at_most
        # Preserve the source: early_false does not prevent continuation.
        continuation = reached and not success
        flags.update({f'f2_p{i}_1': reached, f'f2_c{i}_1': below,
                      f'f2_p{i}_2': early_false, f'f2_p{i}_3': second_test,
                      f'f2_c{i}_2': at_most, f'f2_p{i}_4': success,
                      f'f2_p{i}_5': continuation})
        successes.append(success)
        reached = continuation
    flags.update(f2_p16=reached, f2_returns_false=reached, f2_returns_true=any(successes))
    return flags


def symbolic_flags(z3, value, mutated=False):
    """Functional bit-vector expressions for independent native totality/uniqueness checks."""
    flags, reached, successes = {}, z3.BoolVal(True), []
    for i, (low, high) in enumerate(smt_ranges(mutated), 1):
        condition = z3.And(z3.UGE(value, low), z3.ULE(value, high))
        success = z3.And(reached, condition)
        continuation = z3.And(reached, z3.Not(success))
        flags.update({f'f1_p{i}_1': reached, f'f1_c{i}': condition,
                      f'f1_p{i}_2': success, f'f1_p{i}_3': continuation})
        successes.append(success)
        reached = continuation
    flags.update(f1_p16=reached, f1_returns_false=reached, f1_returns_true=z3.Or(*successes))
    reached, successes = z3.BoolVal(True), []
    for i, (low, high) in enumerate(ranges(), 1):
        below, at_most = z3.ULT(value, low), z3.ULE(value, high)
        early_false = z3.And(reached, below)
        second_test = z3.And(reached, z3.Not(early_false))
        success = z3.And(second_test, at_most)
        continuation = z3.And(reached, z3.Not(success))
        flags.update({f'f2_p{i}_1': reached, f'f2_c{i}_1': below,
                      f'f2_p{i}_2': early_false, f'f2_p{i}_3': second_test,
                      f'f2_c{i}_2': at_most, f'f2_p{i}_4': success,
                      f'f2_p{i}_5': continuation})
        successes.append(success)
        reached = continuation
    flags.update(f2_p16=reached, f2_returns_false=reached, f2_returns_true=z3.Or(*successes))
    return flags


def flow_differs(value):
    flags = literal_flags(value)
    _, stages = optimized_execution(value)
    for i, stage in enumerate(stages, 1):
        actual = ('reached' in stage, 'returnFalse' in stage,
                  'reached' in stage and 'below' not in stage,
                  'returnTrue' in stage, 'continued' in stage)
        if actual != tuple(flags[f'f2_p{i}_{j}'] for j in range(1, 6)):
            return True
    return False


def decode_input(item):
    require('value' not in item, 'SMT word must contain two bytes')
    fields = named(item.get('elements', []))
    require(set(fields) == {'high', 'low'}, 'SMT input fields changed')
    values = []
    for name in ('high', 'low'):
        value = fields[name].get('value')
        require(type(value) is int and 0 <= value <= 255 and not fields[name].get('elements'),
                'Invalid SMT input byte')
        values.append(value)
    return 256*values[0]+values[1]


def project_smt(instance, mutated=False):
    fields = named(instance['elements'])
    require({'f1_c', 'f2_c'} <= fields.keys(), 'Missing SMT input words')
    value = decode_input(fields['f1_c'])
    require(decode_input(fields['f2_c']) == value, 'Source SMT inputs must agree')
    flags = literal_flags(value, mutated)
    require(set(fields) == {'f1_c', 'f2_c'} | {name for name, truth in flags.items() if truth},
            'Literal SMT point or condition flags differ')
    for name, truth in flags.items():
        if truth:
            plain(fields[name])
    return value


def project_comparison(instance):
    # Both source namespaces are preserved when the two independently checked models are imported.
    fields = named(instance['elements'])
    literal = [item for name, item in fields.items() if name.startswith(('f1_', 'f2_'))]
    actual_c = [item for name, item in fields.items()
                if not name.startswith(('f1_', 'f2_')) and name != 'flowDiff']
    value = project_smt({'elements': literal})
    require(project_xml({'elements': actual_c}) == value, 'C and SMT inputs differ')
    if 'flowDiff' in fields:
        plain(fields['flowDiff'])
    require(('flowDiff' in fields) == flow_differs(value), 'Flow-difference flag differs')
    return value


def check_smt_case(encoding, root, temporary, run):
    case = encoding['xml_smt_case']
    require(case in ('execution', 'digits', 'equivalence', 'mutation-execution', 'mutation',
                     'correspondence', 'flow-witness', 'flow-characterization'), 'Unknown SMT XML workload')
    mutated = case.startswith('mutation')
    combined = case in ('correspondence', 'flow-witness', 'flow-characterization')
    model, base = root/encoding['model'], root/encoding['consistency_model']
    decode = project_comparison if combined else lambda row: project_smt(row, mutated)
    rows = run(base, 'base', 1, False)
    require(len(rows) == 1, 'SMT XML base must have an instance')
    decode(rows[0])
    if case.endswith('execution'):
        def check(value):
            path = Path(temporary)/(encoding['id']+'-'+str(value)+'.cfr')
            path.write_text(f'//# OPTIONS --import="{base.as_posix()}"\n'
                            f'[ f1_c.high.dref = {value//256} && f1_c.low.dref = {value%256} ]\n')
            rows = run(path, str(value), 2, True)
            require(len(rows) == 1 and decode(rows[0]) == value, 'Fixed SMT XML input must have exactly one valid instance')
        pool = ThreadPoolExecutor(max_workers=4)
        try:
            futures = [pool.submit(check, value) for value in input_probes() if value < 65536]
            for future in as_completed(futures):
                future.result()
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
        return
    expected = (accepted_inputs() if case == 'digits' else {3792} if case == 'mutation'
                else {0} if case == 'flow-witness' else set())
    rows = run(model, case, len(expected)+1 if expected else 2, True)
    values = {decode(row) for row in rows}
    require(values == expected and len(rows) == len(expected), 'Complete SMT XML query input set differs')
