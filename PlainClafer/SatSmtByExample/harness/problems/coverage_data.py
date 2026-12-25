"""Read the book's recorded coverage and group tests with identical obligations."""
from collections import defaultdict
from pathlib import PurePosixPath
import tarfile
import re


COVERAGE_VARIANTS = {
    'source-lines': ('source-instance.json', False),
    'source-lines-and-entries': ('source-instance.json', True),
    'full-lines': ('instance.json', False),
    'full-lines-and-entries': ('instance.json', True),
}


def read_coverage_archive(path):
    tests = {}
    source_tests = {}
    with tarfile.open(path, mode='r|xz') as archive:
        for member in archive:
            if not member.isfile():
                continue
            parts = PurePosixPath(member.name).parts
            if len(parts) != 2 or parts[0] != 'gcovs':
                raise ValueError('Unexpected coverage archive member')
            test, entry = map(int, parts[1].split('.'))
            if test in tests:
                raise ValueError('Repeated test identifier')
            covered = set()
            source_covered = set()
            for text in archive.extractfile(member).read().decode().splitlines():
                # Parse columns independently of the source's regular expression.
                text = text.rstrip()
                if not text:
                    break
                fields = text.split(':', 2)
                if len(fields) == 3 and fields[0].strip().isdigit():
                    if int(fields[0]) <= 0:
                        raise ValueError('Review zero-count coverage semantics')
                    covered.add(int(fields[1]))
                if match := re.search(r'^ *([0-9]+):  ([0-9]+):.*$', text):
                    source_covered.add(int(match[2]))
            tests[test] = (entry, tuple(sorted(covered)))
            source_tests[test] = (entry, tuple(sorted(source_covered)))
    if not tests:
        raise ValueError('No recorded tests')
    return tests, source_tests


def group_coverage(tests):
    profiles = sorted({lines for entry, lines in tests.values()})
    indices = {lines: i for i, lines in enumerate(profiles)}
    groups = defaultdict(list)
    for test, (entry, lines) in sorted(tests.items()):
        groups[indices[lines], entry].append(test)
    return {'profiles': [list(lines) for lines in profiles],
            'groups': [{'profile': profile, 'entry': entry, 'tests': members}
                       for (profile, entry), members in sorted(groups.items())]}


def coverage_candidates(data, include_entries):
    if include_entries:
        return [(tuple(group['tests']),
                 frozenset(('line', line) for line in data['profiles'][group['profile']])
                 | {('entry', group['entry'])}) for group in data['groups']]
    return [(tuple(sorted(test for group in data['groups'] if group['profile'] == i
                          for test in group['tests'])),
             frozenset(('line', line) for line in lines))
            for i, lines in enumerate(data['profiles'])]


def coverage_clauses(candidates):
    coverers = defaultdict(list)
    for i, (_, covered) in enumerate(candidates):
        for requirement in covered:
            coverers[requirement].append(i)
    return {key: tuple(tests) for key, tests in sorted(coverers.items())}
