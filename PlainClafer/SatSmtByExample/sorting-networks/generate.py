"""Render the supplied fixed comparator networks without changing their wiring."""
import json
from pathlib import Path


def model(size, layers, presence, broken=False, local=False):
    fields = [f'x{i}' for i in range(size)]
    declaration = '?' if presence else '-> integer'
    lines = ['// SSBE 4.8: ascending compare-and-swap; repeated inputs are allowed.',
             '// Diagnostic mutation: omit the final comparator.' if broken else
             '// Every input is unconstrained; each comparator defines both outputs.',
             'abstract Wires', *[f'  {name} {declaration}' for name in fields]]
    if not local:
        lines.extend(['abstract Comparator', f'  low {declaration}', f'  high {declaration}'])
    lines.append('inputs : Wires')
    wires = [f'inputs.{name}' for name in fields]
    pairs = [pair for layer in layers for pair in layer]
    if broken:
        pairs = pairs[:-1]
    for number, (first, second) in enumerate(pairs):
        a, b = wires[first], wires[second]
        if local:
            lines.extend([f'gate{number}',f'  low {declaration}',f'  high {declaration}'])
        else:
            lines.append(f'gate{number} : Comparator')
        if presence:
            lines.extend([f'  [ low <=> ({a} && {b}) ]', f'  [ high <=> ({a} || {b}) ]'])
        else:
            # A conditional can select reference instances. Select their
            # targets explicitly, including when both wires share a declaration.
            a, b = a+'.dref', b+'.dref'
            lines.extend([f'  [ low.dref = (if {a} < {b} then {a} else {b}) ]',
                          f'  [ high.dref = (if {a} > {b} then {a} else {b}) ]'])
        wires[first], wires[second] = f'gate{number}.low', f'gate{number}.high'
    lines.append('outputs : Wires')
    op = '<=>' if presence else '='
    lines.extend(f'  [ {field} {op} {wire} ]' for field, wire in zip(fields, wires))
    return '\n'.join(lines)+'\n'


def counterexample(size, presence):
    terms = [(f'(outputs.x{i} && !outputs.x{i+1})' if presence else
              f'(outputs.x{i} > outputs.x{i+1})') for i in range(size-1)]
    return '[ '+' || '.join(terms)+' ]\n'


def bounds(size):
    return ''.join(f'[ inputs.x{i} >= -2 && inputs.x{i} <= 2 ]\n' for i in range(size))


def generated(data):
    files = {}
    for key, case in data['networks'].items():
        size = int(key)
        for encoding in ('presence', 'integers'):
            presence = encoding == 'presence'
            base = f'{encoding}-{size}'
            files[base+'.cfr'] = model(size, case['layers'], presence)
            files[base+'-counterexample.cfr'] = (f'//# OPTIONS --import={base}.cfr\n'
                '// A solution would refute sortedness.\n'+counterexample(size, presence))
            if size == 4:
                mutant = f'{encoding}-4-broken'
                files[mutant+'.cfr'] = model(4, case['layers'], presence, broken=True)
                options = '' if presence else ' --minint=-2 --maxint=2'
                files[mutant+'-counterexample.cfr'] = (f'//# OPTIONS --import={mutant}.cfr{options}\n'
                    '// The omitted comparator must have observable counterexamples.\n'
                    +('' if presence else bounds(4))+counterexample(4, presence))
        files[f'bounded-{size}.cfr'] = (f'//# OPTIONS --import=integers-{size}.cfr --minint=-2 --maxint=2\n'
            '// Explicit bounds give every backend the same input domain.\n'+bounds(size))
        files[f'bounded-{size}-counterexample.cfr'] = (f'//# OPTIONS --import=bounded-{size}.cfr\n'
            +counterexample(size, False))
    files['presence-32-broken.cfr'] = model(32,data['networks']['32']['layers'],True,broken=True)
    files['presence-32-broken-witness.cfr'] = (
        '//# OPTIONS --import=presence-32-broken.cfr\n'
        '// Diagnostic input: omitting the final comparator misplaces a one at output 27.\n'
        '[ '+' && '.join(('' if i in (0,1,2,4) else 'no ')+f'inputs.x{i}' for i in range(32))+' ]\n'
        +counterexample(32,True))
    for encoding in ('presence','integers'):
        presence = encoding == 'presence'
        base = f'{encoding}-32-local'
        files[base+'.cfr'] = model(32,data['networks']['32']['layers'],presence,local=True)
        files[base+'-counterexample.cfr'] = f'//# OPTIONS --import={base}.cfr\n'+counterexample(32,presence)
    files['bounded-32-local.cfr'] = ('//# OPTIONS --import=integers-32-local.cfr --minint=-2 --maxint=2\n'+bounds(32))
    files['bounded-32-local-counterexample.cfr'] = ('//# OPTIONS --import=bounded-32-local.cfr\n'+counterexample(32,False))
    return files


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    for name, text in generated(json.loads((root/'instances.json').read_text())).items():
        (root/name).write_text(text)
