"""Check every generated expression shape against complete independent assignments."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from harness.problems.reference_problems import expression_shapes, expression_shape, expression_solutions, expression_value
from verify import ROOT, invoke, project_expression, require

spec = importlib.util.spec_from_file_location('generate_expressions', ROOT / 'missing-operators/generate.py')
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jar', type=Path,
                        default=Path(os.environ['CLAFERSG_JAR']) if os.environ.get('CLAFERSG_JAR') else None,
                        help='Path to clafersg JAR (or set CLAFERSG_JAR)')
    parser.add_argument('--targets', default='0,1234,5430,5432')
    parser.add_argument('--backends', default='choco')
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--shapes', default='0:1430', help='Half-open shape-index interval')
    parser.add_argument('--report', type=Path,
                        default=Path(tempfile.gettempdir()) / 'clafer-sat-smt-expression-families.json')
    args = parser.parse_args()
    targets = tuple(map(int, args.targets.split(',')))
    backends = args.backends.split(',')
    require(all(b in ('choco', 'z3') for b in backends), 'Full-size expression arithmetic is not supported by the Alloy scope')
    require(args.jobs > 0 and args.timeout > 0 and args.jar is not None and args.jar.is_file(),
            'Specify --jar /path/to/clafersg.jar (or set CLAFERSG_JAR) with positive --jobs and --timeout')
    version = subprocess.run(['java', '-jar', str(args.jar), '--version'],
                             capture_output=True, text=True, check=True, timeout=15).stdout.strip()
    shapes = expression_shapes()
    first, stop = map(int, args.shapes.split(':'))
    require(0 <= first < stop <= len(shapes), 'Invalid shape interval')
    expected = {}
    for target in targets:
        by_shape = defaultdict(set)
        for tree in expression_solutions(target):
            by_shape[expression_shape(tree)].add(tree)
        expected[target] = by_shape
    artifacts = args.report.parent / (args.report.stem + '-artifacts')
    artifacts.mkdir(parents=True, exist_ok=True)
    cases = []
    for target in targets:
        for index in range(first, stop):
            model = artifacts / f'target-{target}-shape-{index:04d}.cfr'
            model.write_text(generator.model(shapes[index], target))
            cases.extend((target, index, backend, model) for backend in backends)

    def check(case):
        target, index, backend, model = case
        row = {'target': target, 'shape': index, 'backend': backend}
        wanted = expected[target][shapes[index]]
        try:
            instances = invoke(args.jar, backend, model, args.timeout, max(2, len(wanted)+1),
                               artifacts / f'target-{target}-shape-{index:04d}-{backend}.log', [])
            actual = {project_expression(i, shapes[index], target) for i in instances}
            require(actual == wanted, 'Complete expression assignments differ')
            row.update(status='passed', expressions=len(actual))
        except subprocess.TimeoutExpired:
            row.update(status='timeout', detail='No semantic conclusion')
        except (ValueError, KeyError, TypeError, OSError) as exc:
            row.update(status='failed', detail=str(exc))
        return row

    report = {'tool': version, 'targets': targets, 'shape_interval': [first, stop], 'backends': backends,
              'timeout_seconds': args.timeout, 'checks': []}
    last_update = time.monotonic()
    with args.report.with_suffix('.jsonl').open('w') as journal, ThreadPoolExecutor(max_workers=args.jobs) as executor:
        futures = [executor.submit(check, case) for case in cases]
        for future in as_completed(futures):
            row = future.result()
            report['checks'].append(row)
            journal.write(json.dumps(row) + '\n')
            journal.flush()
            now = time.monotonic()
            if row['status'] != 'passed' or now-last_update >= 15:
                failures = sum(r['status'] != 'passed' for r in report['checks'])
                print(f"Checked {len(report['checks'])}/{len(cases)} expression cases; unresolved: {failures}", flush=True)
                last_update = now
    report['checks'].sort(key=lambda r: (r['target'], r['shape'], r['backend']))
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    if any(r['status'] != 'passed' for r in report['checks']):
        raise SystemExit('Some expression cases remain unresolved; inspect the report.')
    print('Selected expression-shape checks passed.', flush=True)


if __name__ == '__main__':
    main()
