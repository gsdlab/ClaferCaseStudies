"""Unit tests for Phase 3 side-by-side idiomatic Clafer encodings and strict decoders."""
from __future__ import annotations

import copy
import importlib.util
import unittest

from harness.common import STUDY_ROOT
from harness.problems.idiomatic_study import (
    decode_backup_hosted,
    decode_domino_matching,
    decode_domino_one,
    decode_golf_545_idiomatic,
    decode_golf_545_inverse,
    decode_idiomatic_jobshop,
    decode_modular_adder,
    decode_pkg_fm_xor,
    decode_vm_hosted,
    domino_4x4_tilings,
)


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, STUDY_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestPhase3Idiomatic(unittest.TestCase):
    def test_domino_oracle_count(self):
        tilings = domino_4x4_tilings()
        self.assertEqual(len(tilings), 36)
        for t in tilings:
            self.assertEqual(len(t), 8)
            cells = {c for e in t for c in e}
            self.assertEqual(len(cells), 16)

    def test_generator_parity_for_updated_families(self):
        for rel, fn in (
            ("crc/generate.py", "build_all"),
            ("package-manager/generate.py", "models"),
            ("job-shop/generate.py", "models"),
            ("tiling/generate.py", "models"),
        ):
            mod = _load(rel, "_test_" + rel.replace("/", "_").replace(".py", ""))
            generated = getattr(mod, fn)()
            for key, expected in generated.items():
                path = key if hasattr(key, "read_text") else (STUDY_ROOT / rel).parent / key
                self.assertEqual(path.read_text(), expected, f"Stale generated file: {path}")

    def test_decoders_accept_valid_and_reject_corrupted(self):
        # 1. Job-Shop idiomatic 3x3
        js = _load("job-shop/generate.py", "_test_js")
        valid_js = {
            "elements": [
                {"ident": "m0", "uid": "m0$1"},
                {"ident": "m1", "uid": "m1$1"},
                {"ident": "m2", "uid": "m2$1"},
                {"ident": "Schedule", "elements": [{"ident": "makespan", "value": 11}]},
                {"ident": "Job0", "elements": [
                    {"ident": "s0", "elements": [{"ident": "machine", "value": "m0$1"}, {"ident": "start", "value": 0}, {"ident": "duration", "value": 3}]},
                    {"ident": "s1", "elements": [{"ident": "machine", "value": "m1$1"}, {"ident": "start", "value": 4}, {"ident": "duration", "value": 2}]},
                    {"ident": "s2", "elements": [{"ident": "machine", "value": "m2$1"}, {"ident": "start", "value": 6}, {"ident": "duration", "value": 2}]},
                ]},
                {"ident": "Job1", "elements": [
                    {"ident": "s0", "elements": [{"ident": "machine", "value": "m0$1"}, {"ident": "start", "value": 3}, {"ident": "duration", "value": 2}]},
                    {"ident": "s1", "elements": [{"ident": "machine", "value": "m2$1"}, {"ident": "start", "value": 5}, {"ident": "duration", "value": 1}]},
                    {"ident": "s2", "elements": [{"ident": "machine", "value": "m1$1"}, {"ident": "start", "value": 6}, {"ident": "duration", "value": 4}]},
                ]},
                {"ident": "Job2", "elements": [
                    {"ident": "s0", "elements": [{"ident": "machine", "value": "m1$1"}, {"ident": "start", "value": 0}, {"ident": "duration", "value": 4}]},
                    {"ident": "s1", "elements": [{"ident": "machine", "value": "m2$1"}, {"ident": "start", "value": 8}, {"ident": "duration", "value": 3}]},
                ]},
            ]
        }
        ms, _ = decode_idiomatic_jobshop(valid_js, js.JOBS_3X3)
        self.assertEqual(ms, 11)
        bad_overlap = copy.deepcopy(valid_js)
        bad_overlap["elements"][5]["elements"][0]["elements"][1]["value"] = 2  # overlaps Job0.s0 [0,3)
        with self.assertRaisesRegex(ValueError, "overlap"):
            decode_idiomatic_jobshop(bad_overlap, js.JOBS_3X3)

        # 2. Domino matching (horizontal pairs inside board : DominoGrid<4, 4>)
        cells = []
        for r in range(4):
            for c in range(4):
                uid = f"c_{r}_{c}$1"
                p_uid = f"c_{r}_{c ^ 1}$1"
                cells.append({"ident": f"c_{r}_{c}", "uid": uid, "elements": [{"ident": "partner", "value": p_uid}]})
        valid_dom = {"elements": [{"ident": "board", "elements": cells}]}
        self.assertIn(decode_domino_matching(valid_dom), domino_4x4_tilings())
        bad_dom = copy.deepcopy(valid_dom)
        bad_dom["elements"][0]["elements"][0]["elements"][0]["value"] = "c_2_2$1"  # diagonal non-neighbor
        with self.assertRaisesRegex(ValueError, "Non-adjacent"):
            decode_domino_matching(bad_dom)

        # 3. Domino `one` rejects overlap
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            decode_domino_one({"elements": [{"ident": "Tiling", "elements": [{"ident": "p0"}, {"ident": "p12"}]}]})

        # 4. VM hosted rejects overload and missing VM
        vm_inst = {
            "elements": [
                {"ident": "vm0", "uid": "vm0$1", "elements": [{"ident": "ram", "value": 4}, {"ident": "storage", "value": 100}]},
                {"ident": "srv0", "elements": [{"ident": "ram", "value": 4}, {"ident": "storage", "value": 200}, {"ident": "hosted", "value": "vm0$1"}]},
            ]
        }
        self.assertEqual(decode_vm_hosted(vm_inst, [[4, 200]], [[4, 100]]), (0,))
        bad_vm = copy.deepcopy(vm_inst)
        bad_vm["elements"][1]["elements"][0]["value"] = 2
        with self.assertRaisesRegex(ValueError, "capacity changed"):
            decode_vm_hosted(bad_vm, [[4, 200]], [[4, 100]])

        # 5. Backup hosted rejects overload
        bk_inst = {
            "elements": [
                {"ident": "file0", "uid": "file0$1", "elements": [{"ident": "size", "value": 50}]},
                {"ident": "disk0", "elements": [{"ident": "capacity", "value": 100}, {"ident": "stored", "value": "file0$1"}]},
            ]
        }
        self.assertEqual(decode_backup_hosted(bk_inst, [100], [50]), (0,))
        with self.assertRaisesRegex(ValueError, "overloaded"):
            decode_backup_hosted(
                {"elements": [
                    {"ident": "file0", "uid": "file0$1", "elements": [{"ident": "size", "value": 120}]},
                    {"ident": "disk0", "elements": [{"ident": "capacity", "value": 100}, {"ident": "stored", "value": "file0$1"}]},
                ]},
                [100],
                [120],
            )

        # 6. Pure FM xor package manager rejects mux violation
        valid_pkg = {"elements": [{"ident": "System", "elements": [
            {"ident": "libA", "elements": [{"ident": "v2"}]},
            {"ident": "libB", "elements": [{"ident": "v4"}]},
            {"ident": "libC", "elements": [{"ident": "v10"}]},
            {"ident": "libD", "elements": []},
            {"ident": "programA", "elements": [{"ident": "v1"}]},
            {"ident": "programB", "elements": [{"ident": "v7"}]},
        ]}]}
        self.assertEqual(decode_pkg_fm_xor(valid_pkg)["libB"], "v4")
        bad_pkg = copy.deepcopy(valid_pkg)
        bad_pkg["elements"][0]["elements"][1]["elements"].append({"ident": "v5"})
        with self.assertRaisesRegex(ValueError, "mux violated"):
            decode_pkg_fm_xor(bad_pkg)

        # 7. Modular two-bit adder (3 + 1 = 0 mod 4, carry out from both stages)
        valid_add = {"elements": [
            {"ident": "left", "elements": [{"ident": "b_0"}, {"ident": "b_1"}]},
            {"ident": "right", "elements": [{"ident": "b_0"}]},
            {"ident": "result", "elements": []},
            {"ident": "bit0", "elements": [{"ident": "a"}, {"ident": "b"}, {"ident": "carryOut"}]},
            {"ident": "bit1", "elements": [{"ident": "a"}, {"ident": "carryIn"}, {"ident": "carryOut"}]},
        ]}
        self.assertEqual(decode_modular_adder(valid_add), (3, 1, 0))
        bad_add = copy.deepcopy(valid_add)
        bad_add["elements"][3]["elements"].append({"ident": "sumOut"})
        with self.assertRaisesRegex(ValueError, "sumOut mismatch"):
            decode_modular_adder(bad_add)

        # 8. Golfer inverse rejects repeated pair
        bad_golf = {"elements": [
            {"ident": f"p{i}", "elements": [{"ident": f"w{w}", "value": i // 4} for w in range(5)]}
            for i in range(20)
        ]}
        with self.assertRaises(ValueError):
            decode_golf_545_inverse(bad_golf)
        with self.assertRaises(ValueError):
            decode_golf_545_idiomatic({"elements": []})


if __name__ == "__main__":
    unittest.main()
