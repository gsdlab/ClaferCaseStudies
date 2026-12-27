"""Unit tests for Chapter 13 (CRC) generators, oracles, and strict decoders."""
from __future__ import annotations

import unittest

from crc.generate import HEAD_BYTES, TAIL_BYTES, build_all
from harness.problems.crc import (
    EXPECTED_CRC16_MODBUS,
    EXPECTED_CRC16_TIED,
    EXPECTED_CRC32_TIED,
    EXPECTED_CRC64_ECMA182,
    EXPECTED_CRC64_ISO_1SAMPLE,
    EXPECTED_CRC64_ISO_2SAMPLE,
    EXPECTED_CRC64_JONES,
    EXPECTED_CRC64_XZ,
    bitrev,
    crc64_ecma,
    crc_param,
    decode_cracker_16_temporal,
    decode_cracker_tied,
    decode_cracker_untied,
    decode_crc64_buffer,
)


def _elem(ident, value=None, elements=()):
    d = {"ident": ident}
    if value is not None:
        d["value"] = value
    if elements:
        d["elements"] = list(elements)
    return d


def _inst(prob_elems):
    return {"elements": [_elem("Problem", elements=prob_elems)]}


class CrcTest(unittest.TestCase):
    def test_generated_models_match_checked_in_files(self):
        files = build_all()
        self.assertEqual(len(files), 26)
        for path, content in files.items():
            self.assertTrue(path.exists(), f"Missing generated file: {path}")
            self.assertEqual(path.read_text(), content, f"Stale generated file: {path}")

    def test_crc64_ecma_published_witnesses(self):
        self.assertEqual(
            crc64_ecma(HEAD_BYTES + b"xnzhtcktymchxy" + TAIL_BYTES),
            0x12345678ABCDEF12,
        )
        v2 = HEAD_BYTES + b"\r\xc6\x98\x14\x05\xd2X\xef\xc2^\r\x01\x1b\xc9" + TAIL_BYTES
        mid = int.from_bytes(v2[16:24], "little")
        self.assertEqual(mid, 0xEF58D2051498C60D)
        self.assertEqual(crc64_ecma(v2), mid)
        self.assertEqual(crc64_ecma(b"undisciplined"), 0x811265A32D6AC13A)
        self.assertEqual(crc64_ecma(b"adnwsskbroggni"), 0)
        self.assertEqual(crc64_ecma(b"8493a5648600c495"), 0)
        self.assertNotEqual(crc64_ecma(b"undisciplinee"), 0x811265A32D6AC13A)

    def test_crc_cracker_reference_sets(self):
        checks = [
            (16, EXPECTED_CRC16_TIED, [b"\x01", b"\x02"], [0xC0C1, 0xC181]),
            (16, EXPECTED_CRC16_MODBUS, [b"\x01", b"\x02"], [0x807E, 0x813E]),
            (32, EXPECTED_CRC32_TIED, [b"\x01", b"\x02"], [0xA505DF1B, 0x3C0C8EA1]),
            (32, EXPECTED_CRC32_TIED, [b"0", b"1"], [0xF4DBDF21, 0x83DCEFB7]),
            (64, EXPECTED_CRC64_JONES, [b"\x01", b"\x02"], [0x7AD870C830358979, 0xF5B0E190606B12F2]),
            (64, EXPECTED_CRC64_XZ, [b"\x01", b"\x02"], [0xAC83EDCD67C06036, 0xEB299724CC279F02]),
            (64, EXPECTED_CRC64_ISO_2SAMPLE, [b"\x01", b"\x02"], [0x01B0000000000000, 0x0360000000000000]),
            (64, EXPECTED_CRC64_ISO_1SAMPLE, [b"\x01"], [0x01B0000000000000]),
            (64, EXPECTED_CRC64_ECMA182, [b"\x01", b"\x02"], [0x42F0E1EBA9EA3693, 0x85E1C3D753D46D26]),
        ]
        for width, expected, samples, targets in checks:
            for poly, init_ones, reflect_in, xor_out, reflect_out in expected:
                for sample, target in zip(samples, targets):
                    self.assertEqual(
                        crc_param(
                            width,
                            poly,
                            sample,
                            init_ones=init_ones,
                            reflect_in=reflect_in,
                            xor_out=xor_out,
                            reflect_out=reflect_out,
                        ),
                        target,
                    )
        self.assertEqual(len(EXPECTED_CRC64_ISO_1SAMPLE), 21)
        self.assertEqual(bitrev(16, 0xA001), 0x8005)

    def test_decoders_reject_corrupted_evidence(self):
        def _bv(width, val):
            return {"type": "bv", "width": width, "hex": f"0x{val:x}", "unsigned": str(val)}

        # Out-of-range lowercase char (0x60)
        bad_lower = _inst([_elem("c_0", value=_bv(8, 0x60))])
        with self.assertRaises(ValueError):
            decode_crc64_buffer(bad_lower, length=1, mode="lower")

        # Out-of-range hex letter ('g' = 0x67)
        bad_hex = _inst([_elem("c_0", value=_bv(8, 0x67))])
        with self.assertRaises(ValueError):
            decode_crc64_buffer(bad_hex, length=1, mode="hex")

        # Wrong polynomial for CRC-16 tied
        bad_poly = _inst([_elem("poly", value=_bv(16, 1)), _elem("reflectIn"), _elem("reflectOut")])
        with self.assertRaises(ValueError):
            decode_cracker_tied(bad_poly, 16, [b"\x01", b"\x02"], [0xC0C1, 0xC181])

        # Wrong polynomial for untied
        bad_untied = _inst([_elem("poly", value=_bv(16, 1)), _elem("reflectIn"), _elem("reflectOut0"), _elem("reflectOut1")])
        with self.assertRaises(ValueError):
            decode_cracker_untied(bad_untied, 16, [b"\x01", b"\x02"], [0xC0C1, 0xC181])

        # Truncated temporal trace
        with self.assertRaises(ValueError):
            decode_cracker_16_temporal({"states": []}, [1, 2], [0xC0C1, 0xC181])


if __name__ == "__main__":
    unittest.main()
