"""Integrity tests for shared PlainClafer/SatSmtByExample/lib modules."""
from __future__ import annotations

import re
import unittest

from harness.common import STUDY_ROOT

LIB_DIR = STUDY_ROOT / "lib"
ABSTRACT_RE = re.compile(r"^abstract\s+([A-Za-z_][A-Za-z0-9_]*)", re.MULTILINE)
IMPORT_RE = re.compile(r"--import=([^\s\"']+)")


class TestSharedLibrary(unittest.TestCase):
    def test_lib_modules_omit_keep_unused_and_are_well_formed(self):
        modules = sorted(LIB_DIR.glob("*.cfr"))
        self.assertEqual([m.name for m in modules], ["bits.cfr", "domains.cfr", "graph.cfr"])
        for mod in modules:
            text = mod.read_text()
            first_line = text.splitlines()[0] if text else ""
            self.assertNotIn("--keep-unused", first_line,
                             f"{mod.name} must not set --keep-unused (it leaks to importing models)")
            self.assertNotIn(" -k", first_line,
                             f"{mod.name} must not set -k (it leaks to importing models)")

    def test_boolean_and_graph_modules_have_no_integer_types(self):
        for name in ("bits.cfr", "graph.cfr"):
            text = (LIB_DIR / name).read_text()
            self.assertNotIn("-> integer", text, f"{name} should stay free of integer domains")
            self.assertNotIn("-> int", text, f"{name} should stay free of integer domains")

    def test_every_exported_abstract_clafer_is_used_in_case_study(self):
        importers: dict[str, list[str]] = {}
        for cfr in sorted(STUDY_ROOT.rglob("*.cfr")):
            if LIB_DIR in cfr.parents:
                continue
            text = cfr.read_text()
            first_line = text.splitlines()[0] if text else ""
            if not first_line.startswith("//# OPTIONS "):
                continue
            for rel_imp in IMPORT_RE.findall(first_line):
                target = (cfr.parent / rel_imp).resolve()
                if target.parent == LIB_DIR.resolve():
                    self.assertTrue(target.is_file(), f"Broken lib import {rel_imp} in {cfr}")
                    importers.setdefault(target.name, []).append(text)

        for mod in sorted(LIB_DIR.glob("*.cfr")):
            mod_text = mod.read_text()
            exports = ABSTRACT_RE.findall(mod_text)
            self.assertGreater(len(exports), 0, f"{mod.name} exports no abstract clafers")
            texts = importers.get(mod.name, [])
            self.assertGreater(len(texts), 0, f"{mod.name} is not imported by any model")
            combined = "\n".join(texts)
            # An exported abstract clafer is used if directly referenced by an importer
            # OR transitively referenced inside another used abstract clafer in the same lib file.
            bodies: dict[str, str] = {}
            matches = list(ABSTRACT_RE.finditer(mod_text))
            for idx, m in enumerate(matches):
                start = m.end()
                end = matches[idx + 1].start() if idx + 1 < len(matches) else len(mod_text)
                bodies[m.group(1)] = mod_text[start:end]
            used = {name for name in exports if re.search(rf"\b{re.escape(name)}\b", combined)}
            changed = True
            while changed:
                changed = False
                for u in list(used):
                    for dep in exports:
                        if dep not in used and re.search(rf"\b{re.escape(dep)}\b", bodies[u]):
                            used.add(dep)
                            changed = True
            for name in exports:
                self.assertIn(
                    name,
                    used,
                    f"Exported clafer {name} in {mod.name} is not used by any importing model",
                )


if __name__ == "__main__":
    unittest.main()
