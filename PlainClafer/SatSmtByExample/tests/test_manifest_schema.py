"""Schema, layout, generator import, and status-tool integrity tests."""
import ast
import json
from pathlib import Path
import unittest

from harness.common import STUDY_ROOT
from study_status import summarize, timing_anomalies
from verify import VALID_BACKENDS, VALID_ENCODING_STATUSES, WORKLOAD_CHECKERS, check_catalog


class ManifestSchemaTest(unittest.TestCase):
    def test_catalog_and_schema_invariants(self):
        manifest = check_catalog()
        self.assertGreater(len(manifest['encodings']), 300)
        for row in manifest['encodings']:
            self.assertIn(row['status'], VALID_ENCODING_STATUSES)
            if row['status'] == 'checked':
                self.assertTrue(row.get('checked_baseline'), f"{row['id']} missing checked_baseline")
            else:
                self.assertNotIn('checked_baseline', row, f"non-checked {row['id']} should not set checked_baseline")
            for be, reason in (row.get('blocked') or {}).items():
                for merged_pr in ('pull/161', 'pull/172', 'pull/176', 'pull/177', 'pull/178', 'pull/180', 'pull/181'):
                    self.assertNotIn(merged_pr, reason, f"{row['id']}/{be} cites already-merged {merged_pr}")
            if 'patched_checks' in row:
                self.assertIsInstance(row['patched_checks'], dict)
            if 'checks' in row:
                self.assertTrue(set(row['checks']) <= VALID_BACKENDS)

    def test_top_level_python_layout_stays_clean(self):
        top_py = sorted(p.name for p in STUDY_ROOT.glob('*.py'))
        self.assertEqual(top_py, [
            'check_native.py',
            'study_status.py',
            'test_reference.py',
            'verify.py',
            'verify_expressions.py',
        ])

    def test_workload_dispatch_covers_registered_custom_workloads(self):
        manifest = json.loads((STUDY_ROOT / 'encodings.json').read_text())
        builtin = {'complete-enumeration', 'enumeration', 'complete-traces',
                   'optimal-witness', 'witness', 'assertion',
                   'sorting-probes', 'mine-classification'}
        seen = {e['workload'] for e in manifest['encodings'] if e.get('workload')}
        self.assertEqual(seen - builtin, set(WORKLOAD_CHECKERS))

    def test_all_problem_generators_parse_and_avoid_legacy_root_imports(self):
        legacy = {p.stem for p in (STUDY_ROOT / 'harness/problems').glob('*.py') if p.stem != '__init__'}
        legacy |= {p.stem for p in (STUDY_ROOT / 'harness/native').glob('*.py') if p.stem != '__init__'}
        generators = sorted(STUDY_ROOT.glob('**/generate*.py'))
        self.assertGreaterEqual(len(generators), 25)
        for path in generators:
            tree = ast.parse(path.read_text(), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module, legacy, f'{path} uses unmigrated import {node.module}')
                    self.assertNotEqual(node.module, 'generate', f'{path} uses colliding bare import generate')
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name, legacy, f'{path} uses unmigrated import {alias.name}')
                        self.assertNotEqual(alias.name, 'generate', f'{path} uses colliding bare import generate')

    def test_problem_harnesses_reuse_common_helpers(self):
        for path in sorted((STUDY_ROOT / 'harness' / 'problems').glob('*.py')):
            if path.stem == '__init__':
                continue
            tree = ast.parse(path.read_text(), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    self.assertNotIn(node.name, ('named', 'require'),
                                     f'{path.name} duplicates harness.common.{node.name}')

    def test_study_status_summary_and_timing_anomalies(self):
        summary = summarize()
        self.assertEqual(sum(summary['encoding_statuses'].values()), summary['encodings_total'])
        self.assertEqual(sum(summary['traceability_statuses'].values()), summary['traceability_total'])
        anomalies = timing_anomalies(
            {'checks': [
                {'case': 'lzss-15-synthesis', 'backend': 'choco', 'status': 'passed', 'elapsed_seconds': 2.1},
                {'case': 'lzss-15-synthesis', 'backend': 'z3', 'status': 'timeout', 'elapsed_seconds': 60.0},
            ]},
            [{'case': 'lzss', 'status': 'passed', 'elapsed_seconds': 0.8}],
            slow_threshold=15.0,
        )
        self.assertEqual(len(anomalies), 1)
        self.assertEqual(anomalies[0]['backend'], 'z3')
        self.assertIn('lzss', anomalies[0]['native_fast_reference'])


if __name__ == '__main__':
    unittest.main()
