"""Generate the circuit's input candidates and two precise coverage variants."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from harness.problems.reference_problems import CIRCUIT_INPUTS, CIRCUIT_OUTPUTS, CIRCUIT_GATES, circuit_coverage


def models():
    lines = ['//# OPTIONS --minint=0 --maxint=32',
             '// SSBE 14.3: every signal is represented by optional-feature presence.',
             'abstract opt Trial']
    lines += ['  '+name for name in (*CIRCUIT_INPUTS, *CIRCUIT_OUTPUTS)]
    operators = {'and': '&&', 'or': '||', 'xor': 'xor'}
    lines += [f'  [ {out} <=> ({a} {operators[op]} {b}) ]' for out, op, a, b in CIRCUIT_GATES]
    trial = '\n'.join(lines[1:]) + '\n'
    for i in range(32):
        flags = ' && '.join(('' if i & (1 << bit) else '!') + name
                           for bit, name in enumerate(CIRCUIT_INPUTS))
        lines += ['', f't{i} : Trial ?', f'  [ {flags} ]']
    candidates = '\n'.join(lines) + '\n'
    lines = ['//# OPTIONS --import=candidates.cfr',
             '// Native requirement: every gate output takes each Boolean value.']
    for name in CIRCUIT_OUTPUTS:
        lines += [f'[ some Trial.{name} ]', f'[ some t : Trial | no t.{name} ]']
    requirements = '\n'.join(lines[2:]) + '\n'
    activation = '\n'.join(lines) + '\n'
    masks = circuit_coverage(True)
    lines = ['//# OPTIONS --import=candidates.cfr',
             '// Observe each single gate-output stuck-at fault at z1..z5.',
             '// A fault fixes the entire node, including all its outgoing branches.']
    for i, gate in enumerate(CIRCUIT_OUTPUTS):
        for stuck in (0, 1):
            choices = [f't{j}' for j, mask in enumerate(masks) if mask & (1 << (2*i+stuck))]
            lines += [f'// {gate} stuck at {stuck}', '[ ' + ' || '.join(choices) + ' ]']
    observable = '\n'.join(lines) + '\n'
    return {'trial.cfr': trial, 'candidates.cfr': candidates, 'activation.cfr': activation, 'observable.cfr': observable,
            **{f'symbolic-{size}.cfr': '//# OPTIONS --minint=0 --maxint=4 --import=trial.cfr\n'
               f'// Choose the input features of {size} interchangeable trial objects.\n'
               f'trials : Trial {size}\n' + requirements for size in (2, 3)},
            **{f'{kind}-optimize.cfr': f'//# OPTIONS --import={kind}.cfr\n<< minimize #Trial >>\n'
               for kind in ('activation', 'observable')},
            **{f'{kind}-three.cfr': f'//# OPTIONS --import={kind}.cfr\n[ #Trial = 3 ]\n'
               for kind in ('activation', 'observable')}}


if __name__ == '__main__':
    for name, content in models().items():
        (ROOT / name).write_text(content)
