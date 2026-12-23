"""Native Z3 replay for Wave 5 (Ch 9.1.1 Europe map coloring MaxSMT and Ch 10.1.1 popsicles.smt)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from harness.common import require


def run_native_replay(native_root: Path) -> dict:
    env = dict(os.environ)
    results: dict[str, dict] = {}

    # 1. Europe map coloring max red = 22, min red = 3
    for tag, fname, exp_red in (("max_red", "2_max_red.py", 22), ("min_red", "2_min_red.py", 3)):
        out = subprocess.check_output([sys.executable, str(native_root / "color/map" / fname)],
                                      env=env, text=True, timeout=30)
        lines = out.splitlines()
        require(lines[0].strip() == "sat", f"Native {fname} failed")
        cols = [int(x) for x in lines[1:46]]
        require(cols.count(0) == exp_red, f"Native {fname} red count {cols.count(0)} != {exp_red}")
        results[f"europe_{tag}"] = {"status": "ok", "red": cols.count(0)}

    # 2. popsicles.smt via Z3 Optimize SMT2 parser
    from z3 import Optimize, sat
    smt_txt = (native_root / "knapsack/1/popsicles.smt").read_text()
    smt_clean = "\n".join(l for l in smt_txt.splitlines() if not l.strip().startswith(("(check-sat", "(get-model")))
    opt = Optimize()
    opt.from_string(smt_clean)
    require(opt.check() == sat, "Native popsicles.smt must be sat")
    m = opt.model()
    vals = {d.name(): m[d].as_long() for d in m.decls()}
    require((vals["box1pop"], vals["box3pop"], vals["box5pop"], vals["cost_total"], vals["pop_total"]) == (0, 1, 2, 8, 13),
            f"Native popsicles.smt mismatch: {vals}")
    results["popsicles_smt"] = {"status": "ok", "values": vals}
    return results


if __name__ == "__main__":
    import json
    import os
    import sys
    raw = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SAT_SMT_SOURCES")
    if not raw:
        raise SystemExit("Usage: python3 wave5_extra_native.py /path/to/current_tree (or set SAT_SMT_SOURCES)")
    print(json.dumps(run_native_replay(Path(raw)), indent=2))
