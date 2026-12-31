"""Independent execution and strict presence decoding for the supplied C functions."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache
import json
from pathlib import Path
from harness.common import STUDY_ROOT as ROOT, named, require


@lru_cache(maxsize=1)
def specification():
    return json.loads((ROOT/'xml-digits/instance.json').read_text())


def ranges(mutant=False):
    data = specification()
    result = [tuple(pair) for pair in data['ranges']]
    if mutant:
        i = data['c_mutation']['index']
        result[i] = result[i][0], data['c_mutation']['upper']
    return result


def original_result(value, mutant=False):
    for low, high in ranges(mutant):
        if low <= value <= high:
            return True
    return False


def optimized_execution(value):
    reached, stages, result = True, [], False
    for low, high in ranges():
        flags = set()
        if value < low:
            flags.add('below')
        if value <= high:
            flags.add('atMost')
        if reached:
            flags.add('reached')
            if value < low:
                flags.add('returnFalse')
                reached = False
            elif value <= high:
                flags.add('returnTrue')
                result, reached = True, False
            else:
                flags.add('continued')
        stages.append(flags)
    return result, stages


def accepted_inputs(mutant=False):
    return {value for low, high in ranges(mutant) for value in range(low, high+1)}


def plain(item):
    require('value' not in item and not item.get('elements'), 'Expected a plain XML presence feature')


def project_xml(instance):
    fields = named(instance['elements'])
    require('input' in fields and 'value' not in fields['input'], 'Missing XML input container')
    values = named(fields['input'].get('elements', []))
    expected = {f'byte{i}' for i in range(4)} | ({'large'} if 'large' in values else set())
    require(set(values) == expected, 'XML input byte fields changed')
    number = 0
    for i in range(4):
        item = values[f'byte{i}']
        value = item.get('value')
        require(type(value) is int and 0 <= value <= 255 and not item.get('elements'), 'Invalid XML input byte')
        number += value << (8*i)
    if 'large' in values:
        plain(values['large'])
    require(('large' in values) == (number >= 65536), 'XML upper-word indicator differs')
    optimized, stages = optimized_execution(number)
    result_flags = {'original': original_result(number), 'mutation': original_result(number, True),
                    'optimized': optimized, 'optimizedFalse': not optimized}
    expected = {'input'} | {f'stage{i}' for i in range(len(stages))} | {k for k, v in result_flags.items() if v}
    require(set(fields) == expected, 'XML return presence differs')
    for name, present in result_flags.items():
        if present:
            plain(fields[name])
    for i, flags in enumerate(stages):
        stage = fields[f'stage{i}']
        require('value' not in stage, 'Stage must contain its presence fields')
        children = named(stage.get('elements', []))
        require(set(children) == flags, 'XML early-return control flow differs')
        for item in children.values():
            plain(item)
    return number


def input_probes():
    values = {0, 65535, 65536, 65536+48, 0x10ffff, 0x7fffffff, 0x80000000, 0xffffffff}
    for low, high in ranges():
        values.update((low-1, low, low+1, high, high+1))
    return sorted(values)


def check_xml_case(encoding, root, temporary, run):
    model, base = root/encoding['model'], root/encoding['consistency_model']
    case = encoding['xml_case']
    require(case in ('execution', 'digits', 'equivalence', 'mutation'), 'Unknown XML workload')
    instances = run(base, 'base', 1, False)
    require(len(instances) == 1, 'XML base must have a valid execution')
    project_xml(instances[0])
    if case == 'execution':
        def check(value):
            path = Path(temporary)/(encoding['id']+'-'+str(value)+'.cfr')
            constraints = ' && '.join(f'input.byte{i}.dref = {(value >> (8*i)) & 255}' for i in range(4))
            path.write_text(f'//# OPTIONS --import="{base.as_posix()}"\n[ {constraints} ]\n')
            rows = run(path, str(value), 2, True)
            require(len(rows) == 1 and project_xml(rows[0]) == value, 'Fixed XML input must have one correct execution')
        pool = ThreadPoolExecutor(max_workers=4)
        try:
            futures = [pool.submit(check, value) for value in input_probes()]
            for future in as_completed(futures):
                future.result()
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
        return
    expected = (accepted_inputs() if case == 'digits' else
                accepted_inputs() ^ accepted_inputs(True) if case == 'mutation' else set())
    rows = run(model, case, len(expected)+1 if expected else 2, True)
    actual = {project_xml(row) for row in rows}
    require(actual == expected and len(rows) == len(expected), 'Complete XML input set differs')
