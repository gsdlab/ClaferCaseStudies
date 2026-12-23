"""Generate exact coverage-profile encodings; optionally import the source archive."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from harness.problems.coverage_data import COVERAGE_VARIANTS, read_coverage_archive, group_coverage, coverage_candidates, coverage_clauses


def balanced(terms, operator):
    if len(terms) == 1:
        return terms[0]
    middle = len(terms) // 2
    return '(' + balanced(terms[:middle], operator) + ' ' + operator + ' ' + balanced(terms[middle:], operator) + ')'


def render(data, include_entries, hierarchy=False):
    candidates = coverage_candidates(data, include_entries)
    clauses = coverage_clauses(candidates)
    lines = ['//# OPTIONS --minint=0 --maxint=1024',
             '// SSBE 14.2: select coverage profiles from every recorded test.',
             '// A selected profile expands to any one of its equivalent original tests.']
    if hierarchy:
        lines.append('abstract Candidate')
    for i, (tests, _) in enumerate(candidates):
        lines += [f'// Representative test {tests[0]}; {len(tests)} equivalent original tests.',
                  f'c{i}' + (' : Candidate ?' if hierarchy else ' ?')]
    # Only merge equal constraints, retaining the source obligation labels.
    by_clause = {}
    for (kind, label), alternatives in clauses.items():
        by_clause.setdefault(alternatives, []).append(f'{kind} {label}')
    for alternatives, labels in by_clause.items():
        terms = [f'c{i}' for i in alternatives]
        expression = ' || '.join(terms) if hierarchy else balanced(terms, '||')
        lines += ['// ' + ', '.join(labels), '[ ' + expression + ' ]']
    if not hierarchy:
        lines.append('selectedCount -> integer = ' + balanced([f'#c{i}' for i in range(len(candidates))], '+'))
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, help='Book gcovs.tar.xz; never extracted to disk')
    args = parser.parse_args()
    if args.archive:
        full, source = read_coverage_archive(args.archive)
        for name, tests in [('instance.json', full), ('source-instance.json', source)]:
            (ROOT / name).write_text(json.dumps(group_coverage(tests), indent=2) + '\n')
    for name, (filename, entries) in COVERAGE_VARIANTS.items():
        data = json.loads((ROOT / filename).read_text())
        for hierarchy in (False, True):
            stem = name + ('-hierarchy' if hierarchy else '')
            objective = '#Candidate' if hierarchy else 'selectedCount'
            (ROOT / (stem + '.cfr')).write_text(render(data, entries, hierarchy))
            (ROOT / (stem + '-optimize.cfr')).write_text(
                f'//# OPTIONS --import={stem}.cfr\n<< minimize {objective} >>\n')


if __name__ == '__main__':
    main()
