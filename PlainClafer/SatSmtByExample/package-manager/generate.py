"""Generate Clafer models for SSBE §22.5 (Package manager in Z3 and SAT/PicoSAT)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def models() -> dict[str, str]:
    out: dict[str, str] = {}

    # -------------------------------------------------------------------------
    # §22.5.1 Simple package manager using Z3 (other/dep/dependency.py)
    # -------------------------------------------------------------------------
    # Encoding A: Faithful 999-sentinel translation of dependency.py
    z3_base = (
        "//# OPTIONS --minint=0 --maxint=1000\n"
        "// SSBE 22.5.1 (other/dep/dependency.py): faithful 999-sentinel package manager.\n"
        "Install\n"
        "  libA -> integer\n"
        "  libB -> integer\n"
        "  libC -> integer\n"
        "  libD -> integer\n"
        "  programA -> integer\n"
        "  programB -> integer\n"
        "  [ (libA >= 1 && libA <= 5) || libA = 999 ]\n"
        "  [ libB = 1 || libB = 4 || libB = 5 || libB = 999 ]\n"
        "  [ libC = 10 || libC = 11 || libC = 14 || libC = 999 ]\n"
        "  [ (libD >= 1 && libD <= 10) || libD = 999 ]\n"
        "  [ programA = 1 || programA = 2 ]\n"
        "  [ programB = 7 || programB = 8 ]\n"
        "  // libC dependencies on libA\n"
        "  [ libC = 10 => (libA >= 1 && libA <= 3) ]\n"
        "  [ libC = 11 => (libA >= 3) ]\n"
        "  [ libC = 14 => (libA >= 5) ]\n"
        "  // programA dependencies\n"
        "  [ programA = 1 => (libA = 2 && (libB = 4 || libB = 5) && libC = 10) ]\n"
        "  [ programA = 2 => (libA = 3 && libB = 5 && libC = 11) ]\n"
        "  // programB dependencies\n"
        "  [ programB = 7 => (libA >= 2 && libC >= 10) ]\n"
        "  [ programB = 8 => (libA >= 6 && libC >= 11) ]\n"
    )
    out["z3-source-base.cfr"] = z3_base
    out["z3-source-p1-p7-opt.cfr"] = (
        "//# OPTIONS --import=z3-source-base.cfr\n"
        "[ Install.programA = 1 && Install.programB = 7 ]\n"
        "<< maximize Install.libA + Install.libB + Install.libC + Install.libD >>\n"
    )
    out["z3-source-p2-p7-opt.cfr"] = (
        "//# OPTIONS --import=z3-source-base.cfr\n"
        "[ Install.programA = 2 && Install.programB = 7 ]\n"
        "<< maximize Install.libA + Install.libB + Install.libC + Install.libD >>\n"
    )
    out["z3-source-p1-p8-unsat.cfr"] = (
        "//# OPTIONS --import=z3-source-base.cfr\n"
        "[ Install.programA = 1 && Install.programB = 8 ]\n"
    )
    # Wait: Notice an AWESOME subtlety in dependency.py!
    # Look at lines 555-556 & 577-579 of dependency.py:
    # `libC == 11 => libA >= 3` and `programB == 8 => (libA >= 6 && libC >= 11)`!
    # Because `999 >= 6` and `999 >= 11`, `libA = 999` (NOT INSTALLED!) SATISFIES `libA >= 6`!!
    # Check: if someone installed ONLY `programB = 8` (without programA), `libA = 999` would falsely satisfy `libA >= 6`!!
    # Let's include a dedicated model exposing this 999-sentinel bug in dependency.py!
    out["z3-source-sentinel-bug.cfr"] = (
        "//# OPTIONS --import=z3-source-base.cfr\n"
        "// Discrepancy in dependency.py: sentinel 999 ('not installed') satisfies >= 6 and >= 11!\n"
        "// Requesting programA=2, programB=8 fails ONLY because programA=2 pins libA=3,\n"
        "// whereas programB=8 alone is spuriously SAT with libA=999 (uninstalled)!\n"
        "[ Install.programB = 8 && Install.libA = 999 && Install.libC = 999 ]\n"
    )
    # Wait: programA is mandatory (1 or 2) in dependency.py so programA=1 or 2 always pins libA=2 or 3.
    # Let's build a clean standalone sentinel-bug check where programA is optional, showing programB=8 accepts libA=999!
    out["z3-source-sentinel-bug.cfr"] = (
        "//# OPTIONS --minint=0 --maxint=1000\n"
        "// SSBE 22.5.1 sentinel subtlety: in dependency.py, 'not installed' = 999 satisfies `>= 6`.\n"
        "// With programB = 8 alone (without programA pinning libA), libA = 999 spuriously satisfies\n"
        "// `libA >= 6 && libC >= 11` even though libA only has versions 1..5!\n"
        "Install\n"
        "  libA -> integer\n"
        "  libC -> integer\n"
        "  programB -> integer\n"
        "  [ (libA >= 1 && libA <= 5) || libA = 999 ]\n"
        "  [ libC = 10 || libC = 11 || libC = 14 || libC = 999 ]\n"
        "  [ programB = 8 ]\n"
        "  [ programB = 8 => (libA >= 6 && libC >= 11) ]\n"
        "  [ libA = 999 && libC = 999 ]\n"
    )

    # Encoding B: Idiomatic Clafer Feature Model (NO 999 sentinel! Encapsulated optional packages)
    fm_base = (
        "//# OPTIONS --minint=0 --maxint=40\n"
        "// SSBE 22.5.1 idiomatic Clafer feature model: optional packages eliminate the 999-sentinel bug.\n"
        "// Dependencies live inside each optional package so absent packages never require `some self` guards.\n"
        "abstract Package\n"
        "  ver -> integer\n"
        "abstract InstalledLib : Package\n"
        "abstract Program : Package\n"
        "System\n"
        "  libA : InstalledLib ?\n"
        "    [ ver >= 1 && ver <= 5 ]\n"
        "  libB : InstalledLib ?\n"
        "    [ ver = 1 || ver = 4 || ver = 5 ]\n"
        "  libC : InstalledLib ?\n"
        "    [ ver = 10 || ver = 11 || ver = 14 ]\n"
        "    [ ver = 10 => (some libA && libA.ver >= 1 && libA.ver <= 3) ]\n"
        "    [ ver = 11 => (some libA && libA.ver >= 3) ]\n"
        "    [ ver = 14 => (some libA && libA.ver >= 5) ]\n"
        "  libD : InstalledLib ?\n"
        "    [ ver >= 1 && ver <= 10 ]\n"
        "  programA : Program ?\n"
        "    [ ver = 1 || ver = 2 ]\n"
        "    [ ver = 1 => (some libA && libA.ver = 2 && some libB && (libB.ver = 4 || libB.ver = 5) && some libC && libC.ver = 10) ]\n"
        "    [ ver = 2 => (some libA && libA.ver = 3 && some libB && libB.ver = 5 && some libC && libC.ver = 11) ]\n"
        "  programB : Program ?\n"
        "    [ ver = 7 || ver = 8 ]\n"
        "    [ ver = 7 => (some libA && libA.ver >= 2 && some libC && libC.ver >= 10) ]\n"
        "    [ ver = 8 => (some libA && libA.ver >= 6 && some libC && libC.ver >= 11) ]\n"
    )
    out["fm-base.cfr"] = fm_base
    # Encoding C: Pure feature model (ZERO integers, ZERO 999 sentinels — mux version hierarchies!)
    out["fm-xor-base.cfr"] = (
        "// SSBE 22.5.1 pure Clafer feature model: mux version features, zero integers, zero sentinels.\n"
        "System\n"
        "  mux libA\n"
        "    v1\n    v2\n    v3\n    v4\n    v5\n"
        "  mux libB\n"
        "    v1\n    v4\n    v5\n"
        "  mux libC\n"
        "    v10\n"
        "      [ libA.v1 || libA.v2 || libA.v3 ]\n"
        "    v11\n"
        "      [ libA.v3 || libA.v4 || libA.v5 ]\n"
        "    v14\n"
        "      [ libA.v5 ]\n"
        "  mux libD\n"
        "    v1\n    v2\n    v3\n    v4\n    v5\n    v6\n    v7\n    v8\n    v9\n    v10\n"
        "  mux programA\n"
        "    v1\n"
        "      [ libA.v2 && (libB.v4 || libB.v5) && libC.v10 ]\n"
        "    v2\n"
        "      [ libA.v3 && libB.v5 && libC.v11 ]\n"
        "  mux programB\n"
        "    v7\n"
        "      [ (libA.v2 || libA.v3 || libA.v4 || libA.v5) && (libC.v10 || libC.v11 || libC.v14) ]\n"
        "    v8\n"
        "      // libA has no version >= 6\n"
        "      [ 1 = 0 ]\n"
    )
    out["fm-xor-p1-p7.cfr"] = (
        "//# OPTIONS --import=fm-xor-base.cfr\n"
        "[ System.programA.v1 && System.programB.v7 ]\n"
        "[ no System.libD.v1 && no System.libD.v2 && no System.libD.v3 && no System.libD.v4 && no System.libD.v5 ]\n"
        "[ no System.libD.v6 && no System.libD.v7 && no System.libD.v8 && no System.libD.v9 && no System.libD.v10 ]\n"
    )
    out["fm-xor-p8-alone-unsat.cfr"] = (
        "//# OPTIONS --import=fm-xor-base.cfr\n"
        "[ no System.programA.v1 && no System.programA.v2 && System.programB.v8 ]\n"
    )
    # Objective: minimize installed libraries, maximize sum of versions (or test both feasible & optimal)
    out["fm-p1-p7-feasible.cfr"] = (
        "//# OPTIONS --import=fm-base.cfr\n"
        "[ some System.programA && System.programA.ver = 1 ]\n"
        "[ some System.programB && System.programB.ver = 7 ]\n"
        "[ no System.libD ]\n"
    )
    out["fm-p1-p7-opt.cfr"] = (
        "//# OPTIONS --import=fm-base.cfr\n"
        "[ some System.programA && System.programA.ver = 1 ]\n"
        "[ some System.programB && System.programB.ver = 7 ]\n"
        "<< minimize #InstalledLib >>\n"
        "<< maximize sum InstalledLib.ver >>\n"
    )
    out["fm-p1-p8-unsat.cfr"] = (
        "//# OPTIONS --import=fm-base.cfr\n"
        "[ some System.programA && System.programA.ver = 1 ]\n"
        "[ some System.programB && System.programB.ver = 8 ]\n"
    )
    # Crucial win over 999-sentinel: programB=8 ALONE is properly UNSAT because libA has no version >= 6!
    out["fm-p8-alone-unsat.cfr"] = (
        "//# OPTIONS --import=fm-base.cfr\n"
        "[ no System.programA && some System.programB && System.programB.ver = 8 ]\n"
    )

    # -------------------------------------------------------------------------
    # §22.5.2 Toy package manager on top of SAT (other/dep/picosat/files/)
    # Using Clafer's native `mux` groups (= AtMost1 per package!)
    # -------------------------------------------------------------------------
    # 1. test1: 3 independent packages, maximize versions -> (0:2016, 1:2018, 2:2015)
    out["sat-test1-opt.cfr"] = (
        "//# OPTIONS --minint=0 --maxint=2025\n"
        "// SSBE 22.5.2 (dep/picosat/files/test1): mux package selection + version maximization.\n"
        "Repo\n"
        "  mux p0\n    v2001\n    v2003\n    v2010\n    v2011\n    v2016\n"
        "  mux p1\n    v2006\n    v2007\n    v2012\n    v2013\n    v2018\n"
        "  mux p2\n    v2005\n    v2006\n    v2010\n    v2015\n"
        "  // User requests installing packages 0, 1, 2:\n"
        "  [ some p0 && some p1 && some p2 ]\n"
        "  rank -> integer\n"
        "  [ rank = (if p0.v2016 then 4 else if p0.v2011 then 3 else if p0.v2010 then 2 else if p0.v2003 then 1 else 0)\n"
        "         + (if p1.v2018 then 4 else if p1.v2013 then 3 else if p1.v2012 then 2 else if p1.v2007 then 1 else 0)\n"
        "         + (if p2.v2015 then 3 else if p2.v2010 then 2 else if p2.v2006 then 1 else 0) ]\n"
        "<< maximize Repo.rank >>\n"
    )

    # 2. test2: explicit conflict between p1 [2013..2018] and p2 [2010..2015]
    test2_base = (
        "//# OPTIONS --minint=0 --maxint=4\n"
        "// SSBE 22.5.2 (dep/picosat/files/test2): conflict between p1 and p2.\n"
        "abstract DropReq\n"
        "Repo\n"
        "  mux p0\n    v2011\n    v2016\n"
        "  mux p1\n    v2013\n    v2018\n"
        "  mux p2\n    v2010\n    v2015\n"
        "  drop0 : DropReq ?\n"
        "  drop1 : DropReq ?\n"
        "  drop2 : DropReq ?\n"
        "  [ (no drop0) => (p0.v2011 || p0.v2016) ]\n"
        "  [ (no drop1) => (p1.v2013 || p1.v2018) ]\n"
        "  [ (no drop2) => (p2.v2010 || p2.v2015) ]\n"
        "  // conflicts.json: [[1, 2013, 2018], [2, 2010, 2015]]\n"
        "  [ !((p1.v2013 || p1.v2018) && (p2.v2010 || p2.v2015)) ]\n"
    )
    out["sat-test2-base.cfr"] = test2_base
    out["sat-test2-unsat.cfr"] = "//# OPTIONS --import=sat-test2-base.cfr\n[ #DropReq = 0 ]\n"
    out["sat-test2-mus-diag.cfr"] = (
        "//# OPTIONS --import=sat-test2-base.cfr\n"
        "// Dropping 1 requested package must drop p1 or p2 (isolating conflict core {1, 2}).\n"
        "[ #DropReq = 1 ]\n"
    )
    out["sat-test2-keep12-unsat.cfr"] = (
        "//# OPTIONS --import=sat-test2-base.cfr\n"
        "[ no Repo.drop1 && no Repo.drop2 ]\n"
    )

    # 3. test6: transitive version-pinning conflict on p0 (p1:2018 -> p0:2014, p2:2015 -> p0:2011)
    test6_base = (
        "//# OPTIONS --minint=0 --maxint=4\n"
        "// SSBE 22.5.2 (dep/picosat/files/test6): transitive conflict p1->p0:2014 vs p2->p0:2011.\n"
        "abstract DropReq\n"
        "Repo\n"
        "  mux p0\n    v2011\n    v2014\n"
        "  mux p1\n    v2018\n"
        "  mux p2\n    v2015\n"
        "  drop1 : DropReq ?\n"
        "  drop2 : DropReq ?\n"
        "  [ (no drop1) => p1.v2018 ]\n"
        "  [ (no drop2) => p2.v2015 ]\n"
        "  [ p1.v2018 => p0.v2014 ]\n"
        "  [ p2.v2015 => p0.v2011 ]\n"
    )
    out["sat-test6-base.cfr"] = test6_base
    out["sat-test6-unsat.cfr"] = "//# OPTIONS --import=sat-test6-base.cfr\n[ #DropReq = 0 ]\n"
    out["sat-test6-diag.cfr"] = "//# OPTIONS --import=sat-test6-base.cfr\n[ #DropReq = 1 ]\n"

    # 4. test_circ: circular dependency p0:2016 -> p2:2015 -> p1:2018 -> p0:2016 (SAT!)
    out["sat-test-circ.cfr"] = (
        "// SSBE 22.5.2 (dep/picosat/files/test_circ): circular dependency is SAT with unique install.\n"
        "Repo\n"
        "  mux p0\n    v2016\n"
        "  mux p1\n    v2018\n"
        "  mux p2\n    v2015\n"
        "  [ p0.v2016 => p2.v2015 ]\n"
        "  [ p1.v2018 => p0.v2016 ]\n"
        "  [ p2.v2015 => p1.v2018 ]\n"
        "  // User asks to install package 0; SAT pulls in the entire cycle {0, 1, 2}!\n"
        "  [ p0.v2016 ]\n"
    )
    return out


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 22 §22.5 package-manager Clafer files.")


if __name__ == "__main__":
    main()
