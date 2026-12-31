"""Generate a Clafer model for every ordered parenthesization, with independent operators."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.problems.reference_problems import expression_shapes, shape_leaves


def model(shape, target):
    labels = shape_leaves(shape)
    if labels != tuple(range(1, len(labels)+1)):
        raise ValueError('Expected consecutive ordered leaves beginning with 1')
    lines = ['//# OPTIONS --minint=-544320 --maxint=544320',
             '// SSBE 8.18: one ordered tree shape, independent operators at its leaf gaps.',
             'abstract xor Operator', '  plus', '  minus', '  times']
    lines += [f'gap{i} : Operator' for i in range(1, len(labels))]
    bindings = []

    def visit(node):
        if type(node) is int:
            return str(node)
        left, right = map(visit, node)
        split = max(shape_leaves(node[0]))
        bindings.append(f'  let v{split} = (if gap{split}.plus then ({left} + {right}) '
                        f'else if gap{split}.minus then ({left} - {right}) else ({left} * {right})) in')
        return f'v{split}'

    result = visit(shape)
    return '\n'.join([*lines, '[', *bindings, f'  {result} = {target}', ']']) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for i, shape in enumerate(expression_shapes()):
        (args.output / f'shape-{i:04d}.cfr').write_text(model(shape, args.target))


if __name__ == '__main__':
    main()
