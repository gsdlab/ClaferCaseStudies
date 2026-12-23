"""Unit and malformed-evidence tests for strtodx parsing and table-read classification."""
import copy
import unittest

from harness.problems import strtodx


class StrtodxTest(unittest.TestCase):
    def test_saturated_clamping_equivalence_exhaustive(self):
        # Exhaustively prove that saturating raw exponent at 313 preserves
        # min(abs(-fractional +/- raw_exp), 307) for all fractional in 0..6
        # and all 4-digit decimal exponents 0..9999.
        for fractional in range(7):
            for negative in (False, True):
                for raw_exp in range(10000):
                    exact_signed = -fractional + (-raw_exp if negative else raw_exp)
                    exact_mag = min(abs(exact_signed), 307)
                    capped = min(raw_exp, 313)
                    sat_before = fractional + capped if negative else abs(capped - fractional)
                    self.assertEqual(min(sat_before, 307), exact_mag)

    def test_fixtures_and_published_witness(self):
        printed = strtodx.parse(strtodx.PRINTED)
        self.assertEqual(printed['digits'], 1)
        self.assertEqual(printed['fractionalDigits'], 1)
        self.assertEqual(printed['magnitudeBeforeClamp'], 80)
        self.assertEqual(printed['magnitude'], 80)
        self.assertEqual(printed['invalidRead'], 6)
        self.assertEqual(printed['endPosition'], 6)

        self.assertIsNone(strtodx.parse(strtodx.FIXTURES['safe63'])['invalidRead'])
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['fault6'])['invalidRead'], 6)
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['fault7'])['invalidRead'], 7)
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['fault8'])['invalidRead'], 8)
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['clamped'])['magnitude'], 307)
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['clamped'])['invalidRead'], 8)
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['fraction'])['magnitude'], 63)
        self.assertIsNone(strtodx.parse(strtodx.FIXTURES['fraction'])['invalidRead'])
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['negative-exponent'])['magnitude'], 64)
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['negative-exponent'])['invalidRead'], 6)
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['empty'])['endPosition'], 0)
        self.assertIsNone(strtodx.parse(strtodx.FIXTURES['empty'])['invalidRead'])
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['second-dot'])['endPosition'], 2)
        self.assertIsNone(strtodx.parse(strtodx.FIXTURES['second-dot'])['exponent'])
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['no-exponent-digits'])['endPosition'], 3)
        self.assertEqual(strtodx.parse(strtodx.FIXTURES['no-exponent-digits'])['magnitude'], 0)

    def _build_instance(self, raw):
        exp = strtodx.parse(raw)
        elems = [
            {'ident': 'byte', 'uid': f'b{i}', 'elements': [
                {'ident': 'position', 'value': i},
                {'ident': 'value', 'value': c},
            ]} for i, c in enumerate(raw)
        ]
        elems.extend([
            {'ident': 'start', 'value': exp['start']},
            {'ident': 'head', 'value': f'b{exp["start"]}'},
            {'ident': 'mantissaStart', 'value': exp['mantissaStart']},
            {'ident': 'mantissaEnd', 'value': exp['mantissaEnd']},
            {'ident': 'mantissaStop', 'value': f'b{exp["mantissaEnd"]}'},
            {'ident': 'fractionalDigits', 'value': exp['fractionalDigits']},
            {'ident': 'digits', 'value': exp['digits']},
            {'ident': 'endPosition', 'value': exp['endPosition']},
        ])
        if exp['dot'] is not None:
            elems.append({'ident': 'dot', 'value': f'b{exp["dot"]}'})
        if exp['sign'] == 45:
            elems.append({'ident': 'negative', 'elements': []})
        elif exp['sign'] == 43:
            elems.append({'ident': 'positive', 'elements': []})
        if not exp['digits']:
            outcome = [{'ident': 'empty', 'elements': []}]
        else:
            num = [
                {'ident': 'magnitudeBeforeClamp', 'value': exp['magnitudeBeforeClamp']},
                {'ident': 'magnitude', 'value': exp['magnitude']},
            ]
            if exp['invalidRead'] is not None:
                num.append({'ident': 'invalidRead', 'value': exp['invalidRead']})
            if exp['exponent'] is not None:
                e = exp['exponent']
                ee = [
                    {'ident': 'first', 'value': f'b{e["first"]}'},
                    {'ident': 'digitStart', 'value': e['digitStart']},
                    {'ident': 'digitEnd', 'value': e['digitEnd']},
                    {'ident': 'exponentStop', 'value': f'b{e["digitEnd"]}'},
                    {'ident': 'expValue', 'value': e['expValue']},
                ]
                if e['sign'] == 45:
                    ee.append({'ident': 'expNegative', 'elements': []})
                elif e['sign'] == 43:
                    ee.append({'ident': 'expPositive', 'elements': []})
                for p, acc in e['states']:
                    de = [{'ident': 'accumulated', 'value': acc}]
                    if p > e['digitStart']:
                        de.append({'ident': 'predecessor', 'value': f'd{p - 1}'})
                    ee.append({'ident': 'digit', 'uid': f'd{p}', 'value': f'b{p}', 'elements': de})
                num.append({'ident': 'exponent', 'elements': ee})
            outcome = [{'ident': 'number', 'elements': num}]
        elems.append({'ident': 'outcome', 'elements': outcome})
        return {'elements': [{'ident': 'input', 'elements': elems}]}

    def test_decoder_accepts_valid_and_rejects_corrupted_evidence(self):
        for raw in strtodx.FIXTURES.values():
            inst = self._build_instance(raw)
            decoded_raw, decoded_exp = strtodx.decode(inst)
            self.assertEqual(decoded_raw, raw)
            self.assertEqual(decoded_exp, strtodx.parse(raw))

        # Corrupt invalidRead on printed witness (.0f-79 -> must be 6, not 7).
        bad_read = self._build_instance(strtodx.PRINTED)
        outcome = next(x for x in bad_read['elements'][0]['elements'] if x['ident'] == 'outcome')
        num = outcome['elements'][0]['elements']
        next(x for x in num if x['ident'] == 'invalidRead')['value'] = 7
        with self.assertRaisesRegex(ValueError, 'first invalid read'):
            strtodx.decode(bad_read)

        # Corrupt accumulated recurrence inside exponent digit.
        bad_acc = self._build_instance(strtodx.PRINTED)
        outcome = next(x for x in bad_acc['elements'][0]['elements'] if x['ident'] == 'outcome')
        exp_node = next(x for x in outcome['elements'][0]['elements'] if x['ident'] == 'exponent')
        first_digit = next(x for x in exp_node['elements'] if x['ident'] == 'digit')
        next(x for x in first_digit['elements'] if x['ident'] == 'accumulated')['value'] = 8
        with self.assertRaisesRegex(ValueError, 'recurrence'):
            strtodx.decode(bad_acc)

        # Corrupt final NUL byte.
        bad_nul = self._build_instance(strtodx.PRINTED)
        last_byte = [x for x in bad_nul['elements'][0]['elements'] if x['ident'] == 'byte'][6]
        next(x for x in last_byte['elements'] if x['ident'] == 'value')['value'] = 1
        with self.assertRaisesRegex(ValueError, 'seven-byte'):
            strtodx.decode(bad_nul)

        # Corrupt access classifier.
        good_acc = {'elements': [{'ident': 'access', 'elements': [
            {'ident': 'magnitude', 'value': 128}, {'ident': 'invalidRead', 'value': 7},
        ]}]}
        self.assertEqual(strtodx.decode_access(good_acc), (128, 7))
        bad_cls = copy.deepcopy(good_acc)
        bad_cls['elements'][0]['elements'][1]['value'] = 6
        with self.assertRaisesRegex(ValueError, 'First read differs'):
            strtodx.decode_access(bad_cls)


if __name__ == '__main__':
    unittest.main()
