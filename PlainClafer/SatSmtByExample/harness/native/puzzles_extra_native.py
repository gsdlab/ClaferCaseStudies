"""Native source replay for Chapter 8 puzzles against upstream book scripts."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from harness.common import require
from harness.problems.puzzles_extra import (
    INKALA_UNIQUE,
    KILLER_UNIQUE,
    ZEBRA_UNIQUE,
    verify_sudoku_grid,
)


def run_native_replay(native_root: Path) -> dict:
    pdir = native_root / "puzzles"
    env = dict(os.environ)
    results: dict[str, dict] = {}

    # 1. killer_sudoku.py -> exact KILLER_UNIQUE
    out = subprocess.check_output([sys.executable, str(pdir / "sudoku/killer/killer_sudoku.py")],
                                  env=env, text=True, timeout=30)
    grid = tuple(tuple(int(x) for x in line.split()) for line in out.strip().splitlines())
    verify_sudoku_grid(grid)
    require(grid == KILLER_UNIQUE, "Native killer_sudoku.py grid mismatch")
    results["killer_sudoku"] = {"status": "ok", "rows": len(grid)}

    # 2. zebra.py -> exact ZEBRA_UNIQUE
    out = subprocess.check_output([sys.executable, str(pdir / "zebra/SMT/zebra.py")],
                                  env=env, text=True, timeout=30)
    require(out.splitlines()[0].strip() == "sat", f"Native zebra.py failed: {out}")
    for k, v in ZEBRA_UNIQUE.items():
        name = "Zebra" if k == "ZebraPet" else k
        require(f"{name} = {v}" in out, f"Native zebra.py missing {name}={v}")
    results["zebra_z3"] = {"status": "ok"}

    # 3. solve_pipe_puzzle2.py -> exact 2 solutions
    out = subprocess.check_output([sys.executable, str(pdir / "pipe/solver/solve_pipe_puzzle2.py")],
                                  env=env, text=True, timeout=30)
    require("total results 2" in out, f"Native solve_pipe_puzzle2.py expected 2 solutions: {out[-200:]}")
    results["pipe_8x16"] = {"status": "ok", "solutions": 2}

    # 4. rubik2_z3.py -> exact 4 turns (RCW, DCW/UCW, RCW)
    out = subprocess.check_output([sys.executable, str(pdir / "rubik2/failed_SMT/rubik2_z3.py")],
                                  env=env, text=True, timeout=30)
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    sat_idx = lines.index("sat")
    seq2 = tuple(lines[sat_idx + 1 : sat_idx + 5])
    require(seq2 in {("RCW", "DCW", "UCW", "RCW"), ("RCW", "UCW", "DCW", "RCW")},
            f"Native rubik2_z3.py unexpected sequence: {seq2}")
    results["rubik2_z3"] = {"status": "ok", "sequence": list(seq2)}

    # 5. numberlink.py -> exact 7x7 SAT matching solution.txt
    out = subprocess.check_output([sys.executable, str(pdir / "numberlink/Z3/numberlink.py")],
                                  env=env, text=True, timeout=30)
    require(out.splitlines()[0].strip() == "sat", "Native numberlink.py failed")
    sol_ref = [l.strip() for l in (pdir / "numberlink/Z3/solution.txt").read_text().strip().splitlines() if "|" in l]
    out_dirs = [l.strip() for l in out.splitlines() if "|" in l]
    require(len(sol_ref) == 7 and out_dirs == sol_ref, "Native numberlink.py != solution.txt")
    results["numberlink_7x7"] = {"status": "ok"}

    # 6. rubik3_z3.py -> exact 8 steps
    out = subprocess.check_output([sys.executable, str(pdir / "rubik3/one_face_SMT/rubik3_z3.py")],
                                  env=env, text=True, timeout=45)
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    sat_idx = lines.index("sat")
    seq3 = lines[sat_idx + 1 :]
    require(len(seq3) == 8, f"Native rubik3_z3.py expected 8 steps, got {len(seq3)}: {seq3}")
    results["rubik3_z3"] = {"status": "ok", "steps": len(seq3), "sequence": seq3}

    # 7. sudoku_array.smt literal check via Z3 Python API
    from z3 import Array, BitVecSort, BitVecVal, Or, Select, Solver, sat
    smt_lines = [
        l for l in (pdir / "sudoku/2/sudoku_array.smt").read_text().splitlines()
        if not l.strip().startswith(("(check-sat", "(get-model"))
    ]
    s = Solver()
    s.from_string("\n".join(smt_lines))
    require(s.check() == sat, "Native sudoku_array.smt must be SAT")
    m = s.model()
    arr = m[[d for d in m.decls() if d.name() == "cells"][0]]
    g1 = tuple(tuple(m.eval(Select(arr, BitVecVal((r << 4) | c, 8))).as_long() for c in range(9)) for r in range(9))
    verify_sudoku_grid(g1)
    require(g1 != INKALA_UNIQUE, "Literal sudoku_array.smt (#x84=9) differs from Inkala unique grid")
    s.add(Or([Select(Array("cells", BitVecSort(8), BitVecSort(4)), BitVecVal((r << 4) | c, 8)) != g1[r][c]
              for r in range(9) for c in range(9)]))
    require(s.check() == sat, "Literal sudoku_array.smt (#x84=9) must have >= 2 solutions")
    results["sudoku_array_smt"] = {"status": "ok", "multi_solution_typo_confirmed": True}

    return results


if __name__ == "__main__":
    import json
    import os
    import sys
    raw = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SAT_SMT_SOURCES")
    if not raw:
        raise SystemExit("Usage: python3 puzzles_extra_native.py /path/to/current_tree (or set SAT_SMT_SOURCES)")
    print(json.dumps(run_native_replay(Path(raw)), indent=2))
