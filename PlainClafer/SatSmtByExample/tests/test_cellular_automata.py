"""Unit and malformed-evidence tests for Chapter 21 (Cellular Automata)."""
import copy
import importlib.util
import unittest

from harness.common import STUDY_ROOT
from harness.problems import cellular_automata as ca


class CellularAutomataTest(unittest.TestCase):
    def test_generated_models_match_checked_in_files(self):
        spec = importlib.util.spec_from_file_location('ca_generate', STUDY_ROOT / 'cellular-automata/generate.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for name, expected in mod.models().items():
            path = STUDY_ROOT / 'cellular-automata' / name
            self.assertTrue(path.is_file(), f'Missing generated model {name}')
            self.assertEqual(path.read_text(), expected, f'Model {name} drifted from generate.py')

    def test_gol_small_exhaustive_oracles(self):
        preds = ca.gol_reverse_small(ca.DIAMOND)
        self.assertEqual(len(preds), 6)
        still3 = ca.gol_still_small(3, 3)
        self.assertEqual(len(still3), 12)
        self.assertEqual(len({ca.d4_canonical(g) for g in still3}), 5)
        still4 = ca.gol_still_small(4, 4)
        self.assertEqual(len(still4), 83)
        self.assertEqual(max(ca.gol_live_count(g) for g in still4), 8)
        self.assertEqual(sum(ca.gol_live_count(g) == 8 for g in still4), 3)

    def test_1d_ca_bit_reversal_discrepancy_and_printed_witnesses(self):
        self.assertEqual(ca.bitrev8(90), 90)
        self.assertEqual(ca.bitrev8(110), 118)
        self.assertEqual(ca.bitrev8(30), 120)
        self.assertEqual(ca.bitrev8(128), 1)
        self.assertEqual(len(ca.ca1d_solutions(90, 3, 15, 0)), 63)
        self.assertEqual(len(ca.ca1d_solutions(118, 3, 15, 0)), 1248)
        self.assertEqual(len(ca.ca1d_solutions(110, 3, 15, 0)), 0)
        self.assertEqual(len(ca.ca1d_solutions(120, 3, 15, 1)), 15)
        self.assertEqual(len(ca.ca1d_solutions(30, 3, 15, 1)), 5)
        for key, wrule, steps, sh in (
            ('rule90-p3', 90, 3, 0),
            ('rule110-source-p3', 118, 3, 0),
            ('rule30-source-shift1', 120, 3, 1),
        ):
            masks = tuple(ca.parse_row_1d(r) for r in ca.PRINTED_1D[key])
            self.assertIn(masks, ca.ca1d_solutions(wrule, steps, 15, sh))

    def test_decoders_reject_corrupted_static_and_temporal_evidence(self):
        pred = next(iter(ca.gol_reverse_small(ca.DIAMOND)))
        target = ca.parse_grid(ca.DIAMOND)
        def grid_elems(g):
            return [
                {'ident': f'r_{r}', 'uid': f'row{r}', 'elements': [
                    {'ident': f'c_{c}', 'elements': []} for c in range(len(g[0])) if g[r][c]
                ]} for r in range(len(g))
            ]
        trace = {
            'loop': 1,
            'states': [
                {'elements': [{'ident': 'phase', 'elements': [{'ident': 'start', 'elements': []}]}] + grid_elems(pred)},
                {'elements': [{'ident': 'phase', 'elements': [{'ident': 'goal', 'elements': []}]}] + grid_elems(target)},
            ],
        }
        self.assertEqual(ca.decode_gol_temporal(trace, ca.DIAMOND), pred)
        bad_loop = copy.deepcopy(trace)
        bad_loop['loop'] = 0
        with self.assertRaisesRegex(ValueError, 'absorbing temporal trace'):
            ca.decode_gol_temporal(bad_loop, ca.DIAMOND)
        bad_uid = copy.deepcopy(trace)
        bad_uid['states'][1]['elements'][1]['uid'] = 'other_row'
        with self.assertRaisesRegex(ValueError, 'row identities changed'):
            ca.decode_gol_temporal(bad_uid, ca.DIAMOND)

        # Temporal 1D CA decoder rejects wrong loop or bad transition
        p90 = tuple(ca.parse_row_1d(r) for r in ca.PRINTED_1D['rule90-p3'])
        t90 = {
            'loop': 0,
            'states': [
                {'elements': [
                    {'ident': 'tick', 'elements': [{'ident': f't{t}', 'elements': []}]},
                    {'ident': 'tape', 'uid': 'tape0', 'elements': [
                        {'ident': f'c_{i}', 'elements': []} for i in range(15) if (p90[t] >> i) & 1
                    ]},
                ]} for t in range(3)
            ],
        }
        self.assertEqual(ca.decode_ca1d_temporal(t90, 3, 15, 90), p90)
        bad_t = copy.deepcopy(t90)
        bad_t['states'][1]['elements'][1]['elements'].pop()
        with self.assertRaisesRegex(ValueError, 'transition violated'):
            ca.decode_ca1d_temporal(bad_t, 3, 15, 90)


if __name__ == '__main__':
    unittest.main()
