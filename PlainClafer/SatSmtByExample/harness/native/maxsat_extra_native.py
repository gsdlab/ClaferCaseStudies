"""Native Z3 replays for Chapter 14 remaining (GCD, LCM, Knuth fanout fault testing)."""
from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

from harness.common import require


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_maxsat_extra_native(path: Path) -> dict:
    """Replay §14.4 GCD(14,8), GCD(300,333,900), GCD_BV2.smt, LCM(4,6), and §14.3 fanout fault model in Z3."""
    import z3

    gdir = path.parent  # MaxSxT/GCD_LCM/
    gcd_tex = gdir / "GCD_EN.tex"
    lcm_tex = gdir / "LCM_EN.tex"
    gcd_bv2 = gdir / "GCD_BV2.smt"
    require(all(p.exists() for p in (gcd_tex, lcm_tex, gcd_bv2)), "Missing GCD_LCM sources")

    # 1. GCD(14, 8) = 2
    o1 = z3.Optimize()
    x, y, g = z3.Ints("x y GCD")
    o1.add(x * g == 14, y * g == 8)
    o1.maximize(g)
    require(o1.check() == z3.sat, "GCD(14,8) UNSAT")
    m1 = o1.model()
    require((m1[x].as_long(), m1[y].as_long(), m1[g].as_long()) == (7, 4, 2), f"GCD(14,8) mismatch: {m1}")

    # 2. GCD(300, 333, 900) = 3
    o2 = z3.Optimize()
    x, y, z, g = z3.Ints("x y z GCD")
    o2.add(x * g == 300, y * g == 333, z * g == 900)
    o2.maximize(g)
    require(o2.check() == z3.sat, "GCD(300,333,900) UNSAT")
    m2 = o2.model()
    require((m2[x].as_long(), m2[y].as_long(), m2[z].as_long(), m2[g].as_long()) == (100, 111, 300, 3),
            f"GCD(300,333,900) mismatch: {m2}")

    # 3. GCD_BV2.smt: GCD(861, 3969, 840) = 21
    o3 = z3.Optimize()
    o3.from_string(gcd_bv2.read_text())
    require(o3.check() == z3.sat, "GCD_BV2.smt UNSAT")
    m3 = o3.model()
    vals3 = {d.name(): m3[d].as_long() for d in m3.decls()}
    require(vals3 == {"x": 41, "y": 189, "z": 40, "GCD": 21}, f"GCD_BV2.smt mismatch: {vals3}")

    # 4. LCM(4, 6) = 12
    o4 = z3.Optimize()
    x, y, lcm = z3.Ints("x y LCM")
    o4.add(x * 4 == lcm, y * 6 == lcm, lcm > 0)
    o4.minimize(lcm)
    require(o4.check() == z3.sat, "LCM(4,6) UNSAT")
    m4 = o4.model()
    require((m4[x].as_long(), m4[y].as_long(), m4[lcm].as_long()) == (3, 2, 12), f"LCM(4,6) mismatch: {m4}")

    # 5. Knuth TAOCP 7.2.2.2 fanout fault model on the 3x2 multiplier
    fanout_gen = Path(__file__).resolve().parents[2] / "circuit-tests/fanout_generate.py"
    spec = importlib.util.spec_from_file_location("fanout_generate", fanout_gen)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    detectable, undetectable = mod.fanout_fault_detectors()
    require(undetectable == [("s->q", 1)] and len(detectable) == 99,
            f"Unexpected fanout counts: det={len(detectable)} undet={undetectable}")
    o5 = z3.Optimize()
    tests = [z3.Int(f"t_{i}") for i in range(32)]
    for t in tests:
        o5.add(z3.Or(t == 0, t == 1))
    for det in detectable.values():
        o5.add(z3.Or([tests[v] == 1 for v in det]))
    o5.minimize(z3.Sum(tests))
    require(o5.check() == z3.sat, "Fanout fault cover UNSAT")
    m5 = o5.model()
    chosen = [i for i in range(32) if m5[tests[i]].as_long() == 1]
    require(len(chosen) == 5, f"Expected minimum 5 fanout tests, got {len(chosen)}: {chosen}")

    return {
        "case": "maxsat-extra",
        "status": "passed",
        "source_sha256": _sha256(gcd_tex),
        "lcm_sha256": _sha256(lcm_tex),
        "gcd_bv2_sha256": _sha256(gcd_bv2),
        "fanout_detectable_faults": len(detectable),
        "fanout_undetectable_faults": [f"{w}={v}" for w, v in undetectable],
        "fanout_min_tests": len(chosen),
        "adaptation": "Replayed §14.4.1 GCD(14,8), GCD(300,333,900), GCD_BV2.smt, §14.4.2 LCM(4,6), and §14.3.fanout 50-wire/branch fault model in Z3 Optimize.",
    }
