"""Unit and malformed-evidence tests for Chapter 7 (Balanced Gray Code)."""
import copy
import importlib.util
import unittest

from harness.common import STUDY_ROOT
from harness.problems import gray_code as gc


class GrayCodeTest(unittest.TestCase):
    def test_generated_models_match_checked_in_files(self):
        spec = importlib.util.spec_from_file_location('gray_generate', STUDY_ROOT / 'gray-code/generate.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for name, expected in mod.models().items():
            path = STUDY_ROOT / 'gray-code' / name
            self.assertTrue(path.is_file(), f'Missing generated model {name}')
            self.assertEqual(path.read_text(), expected, f'Model {name} drifted from generate.py')

    def test_3bit_complete_and_published_tables(self):
        codes = gc.gray_3_starting_zero()
        self.assertEqual(len(codes), 12)
        for seq in codes:
            _, counts = gc.validate_gray_code(seq, 3, changes_max=4, fix_zero=True)
            self.assertEqual(sum(counts), 8)
            self.assertEqual(sorted(counts), [2, 2, 4])
        self.assertEqual(gc.validate_gray_code(gc.PRINTED_4, 4, changes_max=4)[1], (4, 4, 4, 4))
        self.assertEqual(gc.validate_gray_code(gc.PUBLISHED_5, 5, changes_max=8)[1], (8, 2, 8, 6, 8))
        self.assertEqual(gc.validate_gray_code(gc.PUBLISHED_6, 6, changes_max=12)[1], (10, 12, 10, 10, 12, 10))

    def test_decoders_reject_non_gray_and_unbalanced_evidence(self):
        reflected_4 = tuple(i ^ (i >> 1) for i in range(16))
        _, counts = gc.validate_gray_code(reflected_4, 4, changes_max=None)
        self.assertEqual(counts, (8, 4, 2, 2))
        with self.assertRaisesRegex(ValueError, 'exceeds 4'):
            gc.validate_gray_code(reflected_4, 4, changes_max=4)

        dup = (0, 1, 3, 2, 6, 4, 12, 13, 15, 7, 5, 1, 9, 8, 10, 11)
        with self.assertRaisesRegex(ValueError, 'distinct'):
            gc.validate_gray_code(dup, 4, 4)

        z_idx = gc.PRINTED_4.index(0)
        seq_t = gc.PRINTED_4[z_idx:] + gc.PRINTED_4[:z_idx]

        # Static decoder with and without val
        elems_val, elems_bit = [], []
        for i, w in enumerate(seq_t):
            diff = seq_t[i] ^ seq_t[(i + 1) % 16]
            bits = [{'ident': f'b_{b}', 'elements': []} for b in range(4) if (w >> b) & 1]
            chs = [{'ident': f'ch_{b}', 'elements': []} for b in range(4) if (diff >> b) & 1]
            elems_val.append({'ident': f'r_{i}', 'elements': [{'ident': 'val', 'value': w}, *bits, *chs]})
            elems_bit.append({'ident': f'r_{i}', 'elements': [*bits, *chs]})
        inst_val = {'elements': elems_val}
        inst_bit = {'elements': elems_bit}
        self.assertEqual(gc.decode_static(inst_val, 4, 4, True, has_val=True), (seq_t, (4, 4, 4, 4)))
        self.assertEqual(gc.decode_static(inst_bit, 4, 4, True, has_val=False), (seq_t, (4, 4, 4, 4)))
        bad_val = copy.deepcopy(inst_val)
        bad_val['elements'][0]['elements'][0]['value'] = 1
        with self.assertRaisesRegex(ValueError, 'disagrees with val'):
            gc.decode_static(bad_val, 4, 4, True, has_val=True)

        # Temporal decoders (both FSM and let-integer counters)
        for kind in ('fsm', 'let'):
            running = [0, 0, 0, 0]
            states = []
            for t, w in enumerate(seq_t):
                diff = seq_t[t] ^ seq_t[(t + 1) % 16]
                reg_elems = []
                reg_elems.extend({'ident': f'b_{b}', 'elements': []} for b in range(4) if (w >> b) & 1)
                reg_elems.extend({'ident': f'ch_{b}', 'elements': []} for b in range(4) if (diff >> b) & 1)
                for b in range(4):
                    if kind == 'fsm':
                        reg_elems.append({'ident': f'c_{b}', 'elements': [{'ident': f'k{running[b]}', 'elements': []}]})
                    else:
                        reg_elems.append({'ident': f'c_{b}', 'value': running[b]})
                for b in range(4):
                    if (diff >> b) & 1:
                        running[b] += 1
                states.append({'elements': [
                    {'ident': 'tick', 'elements': [{'ident': f't{t}', 'elements': []}]},
                    {'ident': 'reg', 'uid': 'reg0', 'elements': reg_elems},
                ]})
            trace = {'loop': 0, 'states': states}
            self.assertEqual(gc.decode_temporal(trace, 4, 4, counter_kind=kind, fix_zero=True), (seq_t, (4, 4, 4, 4)))
            bad_t = copy.deepcopy(trace)
            if kind == 'fsm':
                bad_t['states'][5]['elements'][1]['elements'][-1]['elements'][0]['ident'] = 'k4'
            else:
                bad_t['states'][5]['elements'][1]['elements'][-1]['value'] = 99
            with self.assertRaisesRegex(ValueError, 'counter'):
                gc.decode_temporal(bad_t, 4, 4, counter_kind=kind, fix_zero=True)


if __name__ == '__main__':
    unittest.main()
