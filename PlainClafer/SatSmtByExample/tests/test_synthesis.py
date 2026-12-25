"""Unit, oracle-invariant, generator-parity, and malformed-evidence tests for Chapter 15 (Synthesis)."""
import copy
import importlib.util
import unittest

from harness.common import STUDY_ROOT
from harness.problems import synthesis as sy


class SynthesisTest(unittest.TestCase):
    def test_generated_models_match_checked_in_files(self):
        spec = importlib.util.spec_from_file_location('synth_generate', STUDY_ROOT / 'synthesis/generate.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for rel, expected in mod.models().items():
            path = STUDY_ROOT / 'synthesis' / rel
            self.assertTrue(path.is_file(), f'Missing generated model {rel}')
            self.assertEqual(path.read_text(), expected, f'Model {rel} drifted from generate.py')

    def test_logic_decoder_accepts_4nand_xor_and_rejects_corruption(self):
        # Classic 4-NAND XOR: w2=NAND(w0,w1), w3=NAND(w0,w2), w4=NAND(w1,w2), w5=NAND(w3,w4)
        vals = [0b1100, 0b1010, 0b0111, 0b1011, 0b1101, 0b0110]
        ops = [None, None, (0, 1), (0, 2), (1, 2), (3, 4)]
        elems = []
        for i, val in enumerate(vals):
            ch = [{'ident': f't{b}', 'elements': []} for b in range(4) if (val >> b) & 1]
            if ops[i] is not None:
                ch.append({'ident': 'op1', 'value': f'w{ops[i][0]}$1'})
                ch.append({'ident': 'op2', 'value': f'w{ops[i][1]}$1'})
            elems.append({'ident': f'w{i}', 'uid': f'w{i}$1', 'elements': ch})
        inst = {'elements': elems}
        prog = sy.decode_logic(inst, [0b1100, 0b1010], [0b0110], 4, 4, ['NAND'])
        self.assertEqual(len(prog), 4)
        bad = copy.deepcopy(inst)
        bad['elements'][5]['elements'] = [e for e in bad['elements'][5]['elements'] if e['ident'] != 't1']
        with self.assertRaisesRegex(ValueError, 'disagrees'):
            sy.decode_logic(bad, [0b1100, 0b1010], [0b0110], 4, 4, ['NAND'])

    def test_mult_decoder_and_evaluator(self):
        # 123 = (1<<7) - ((1<<2) + 1): r1=shl(r0,2)=4, r2=add(r1,r0)=5, r3=shl(r0,7)=128, r4=sub(r3,r2)=123
        inst = {'elements': [
            {'ident': 'r0', 'uid': 'r0$1', 'elements': [{'ident': 'val', 'value': 1}]},
            {'ident': 'r1', 'uid': 'r1$1', 'elements': [
                {'ident': 'val', 'value': 4}, {'ident': 'op1', 'value': 'r0$1'},
                {'ident': 'kind', 'elements': [{'ident': 'shl', 'elements': [{'ident': 'shift', 'value': 2}]}]},
            ]},
            {'ident': 'r2', 'uid': 'r2$1', 'elements': [
                {'ident': 'val', 'value': 5}, {'ident': 'op1', 'value': 'r1$1'},
                {'ident': 'kind', 'elements': [{'ident': 'add', 'elements': [{'ident': 'op2', 'value': 'r0$1'}]}]},
            ]},
            {'ident': 'r3', 'uid': 'r3$1', 'elements': [
                {'ident': 'val', 'value': 128}, {'ident': 'op1', 'value': 'r0$1'},
                {'ident': 'kind', 'elements': [{'ident': 'shl', 'elements': [{'ident': 'shift', 'value': 7}]}]},
            ]},
            {'ident': 'r4', 'uid': 'r4$1', 'elements': [
                {'ident': 'val', 'value': 123}, {'ident': 'op1', 'value': 'r3$1'},
                {'ident': 'kind', 'elements': [{'ident': 'sub', 'elements': [{'ident': 'op2', 'value': 'r2$1'}]}]},
            ]},
        ]}
        prog = sy.decode_mult(inst, 123, 4)
        self.assertEqual(sy.eval_mult_program(prog, 99), 99 * 123)
        bad = copy.deepcopy(inst)
        bad['elements'][4]['elements'][0]['value'] = 122
        with self.assertRaisesRegex(ValueError, 'disagrees'):
            sy.decode_mult(bad, 123, 4)

    def test_utf8_ashr_vs_lshr(self):
        sols = sy.utf8_expected_solutions()
        self.assertEqual(len(sols), 8)
        for a, b, c in sols:
            inst = {'elements': [
                {'ident': 'a', 'elements': [{'ident': f'b{k}', 'elements': []} for k in range(16, 22) if (a >> k) & 1]},
                {'ident': 'c', 'elements': [{'ident': f'b{k}', 'elements': []} for k in range(8) if (c >> k) & 1]},
                {'ident': 'shift', 'value': b},
            ]}
            self.assertEqual(sy.decode_utf8(inst, signed_ashr=True), (a, b, c))
            with self.assertRaisesRegex(ValueError, 'UTF-8 formula failed'):
                sy.decode_utf8(inst, signed_ashr=False)

    def test_degree_sequence_oracles_and_decoders(self):
        self.assertTrue(sy.havel_hakimi((8, 8, 7, 7, 6, 6, 4, 3, 2, 1, 1, 1)))
        self.assertTrue(sy.havel_hakimi((6, 6, 6, 6, 4, 4, 4, 0)))
        self.assertFalse(sy.havel_hakimi((6, 6, 6, 6, 4, 3, 3, 0)))
        lab_p, iso_p = sy.all_degree_realizations((3, 2, 1, 1, 1, 1, 1))
        self.assertEqual((len(lab_p), len(iso_p)), (40, 2))
        lab_w, iso_w = sy.all_degree_realizations((3, 2, 2, 2, 2, 1, 1, 1))
        self.assertEqual((len(lab_w), len(iso_w)), (591, 12))
        # Malformed asymmetric adjacency must be rejected
        bad_unlab = {'elements': [
            {'ident': 'd2', 'uid': 'v0', 'elements': [{'ident': 'adj', 'value': 'v1'}, {'ident': 'adj', 'value': 'v2'}]},
            {'ident': 'd2', 'uid': 'v1', 'elements': [{'ident': 'adj', 'value': 'v0'}, {'ident': 'adj', 'value': 'v2'}]},
            {'ident': 'd2', 'uid': 'v2', 'elements': [{'ident': 'adj', 'value': 'v0'}, {'ident': 'adj', 'value': 'v0'}]},
        ]}
        with self.assertRaisesRegex(ValueError, 'parallel edge'):
            sy.decode_degree_unlabeled(bad_unlab, (2, 2, 2))


if __name__ == '__main__':
    unittest.main()
