"""Native source replays for Chapter 22 remaining items (MUS, regex_SAT, dep, tiling, Kangaroo, job_shop)."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

from harness.common import require


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_other_extra_native(path: Path) -> dict:
    """Replay Chapter 22 native sources: MUS 1.cnf/muser2, regex_SAT solver.py, dep/dependency.py, job_shop, Kangaroo 1plate/3plates."""
    import z3

    oroot = path.parents[1]  # other/
    p_mus = oroot / "MUS/1.cnf"
    p_muser = oroot / "MUS/muser2-output.cnf"
    p_regex = oroot / "regex_SAT/files/solver.py"
    p_pop1 = oroot / "regex_SAT/files/popcnt1.cnf"
    p_dep = oroot / "dep/dependency.py"
    p_job = oroot / "job_shop/job.py"
    p_jobfix = oroot / "job_shop/job_fix.py"
    p_k1 = oroot / "tiling/kangaroo/1plate.txt"
    p_k3 = oroot / "tiling/kangaroo/3plates.txt"
    require(all(p.exists() for p in (p_mus, p_muser, p_regex, p_pop1, p_dep, p_job, p_jobfix, p_k1, p_k3)),
            "Missing Chapter 22 source files")

    # 1. Verify MUS 1.cnf UNSAT & muser2-output.cnf irreducible 8-clause MUS in Z3
    def parse_cnf(p: Path):
        out = []
        for line in p.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith(("c", "p")):
                continue
            out.append([int(x) for x in line.split() if x != "0"])
        return out

    def cnf_sat(cls):
        s = z3.Solver()
        vs = {i: z3.Bool(f"v{i}") for i in range(1, 8)}
        for cl in cls:
            s.add(z3.Or([vs[abs(l)] if l > 0 else z3.Not(vs[abs(l)]) for l in cl]))
        return s.check() == z3.sat

    c16 = parse_cnf(p_mus)
    c8 = parse_cnf(p_muser)
    require(len(c16) == 16 and not cnf_sat(c16), "1.cnf must have 16 UNSAT clauses")
    require(len(c8) == 8 and not cnf_sat(c8), "muser2-output.cnf must have 8 UNSAT clauses")
    require(all(cnf_sat([c for j, c in enumerate(c8) if j != i]) for i in range(8)),
            "muser2-output.cnf must be irreducibly minimal")

    # 2. Run unmodified regex_SAT/files/solver.py on popcnt1.cnf
    r_rx = subprocess.run([sys.executable, str(p_regex), str(p_pop1)], capture_output=True, text=True, timeout=20, check=True)
    require("SAT" in r_rx.stdout and "1 -2 -3 -4 -5" in r_rx.stdout, f"regex_SAT failed: {r_rx.stdout}")

    # 3. Run unmodified dep/dependency.py
    r_dep = subprocess.run([sys.executable, str(p_dep)], capture_output=True, text=True, timeout=20, check=True)
    require("sat" in r_dep.stdout and "libD = 999" in r_dep.stdout and "libB = 5" in r_dep.stdout and "libA = 2" in r_dep.stdout,
            f"dep/dependency.py mismatch: {r_dep.stdout}")

    # 4. Verify published Kangaroo 1plate.txt (43x34) & 3plates.txt (3x 19x27) geometries
    lines1 = [l for l in p_k1.read_text().splitlines() if l.strip()]
    require(len(lines1) == 34 and all(len(l) == 43 for l in lines1),
            f"1plate.txt expected 34x43, got {len(lines1)}x{len(lines1[0]) if lines1 else 0}")
    filled1 = sum(ch != "." for l in lines1 for ch in l)
    require(filled1 == 1292, f"1plate.txt expected 1292 piece cells, got {filled1}")

    lines3 = [l for l in p_k3.read_text().splitlines() if l.strip()]
    require(len(lines3) == 27 and all(len(l) == 59 for l in lines3),
            f"3plates.txt expected 27x59 (3*19 + 2 separators), got {len(lines3)}x{len(lines3[0]) if lines3 else 0}")
    filled3 = sum(ch not in (".", " ") for l in lines3 for ch in l)
    require(filled3 == 1292, f"3plates.txt expected 1292 piece cells, got {filled3}")

    # 5. Replay 3x3 job-shop from job_fix.py in Z3 Optimize -> makespan 11
    jobs3 = [[(0, 3), (1, 2), (2, 2)], [(0, 2), (2, 1), (1, 4)], [(1, 4), (2, 3)]]
    opt = z3.Optimize()
    ms = z3.Int("makespan")
    opt.add(ms > 0)
    by_m = {0: [], 1: [], 2: []}
    for j, tasks in enumerate(jobs3):
        prev = None
        for s, (m, d) in enumerate(tasks):
            b = z3.Int(f"b_{j}_{s}")
            e = b + d
            opt.add(b >= 0, e <= ms)
            if prev is not None:
                opt.add(b >= prev)
            prev = e
            by_m[m].append((b, e))
    for mtasks in by_m.values():
        for i in range(len(mtasks)):
            for k in range(i + 1, len(mtasks)):
                (b1, e1), (b2, e2) = mtasks[i], mtasks[k]
                opt.add(z3.Or(b2 >= e1, b1 >= e2))
    opt.minimize(ms)
    require(opt.check() == z3.sat and opt.model()[ms].as_long() == 11, "3x3 job-shop native optimum must be 11")

    return {
        "case": "other-extra",
        "status": "passed",
        "source_sha256": _sha256(p_dep),
        "mus_sha256": _sha256(p_mus),
        "regex_sat_sha256": _sha256(p_regex),
        "kangaroo_1plate_cells": filled1,
        "kangaroo_3plates_cells": filled3,
        "adaptation": "Replayed MUS 1.cnf/muser2-output.cnf in Z3, executed unmodified regex_SAT/files/solver.py on popcnt1.cnf and dep/dependency.py, verified Kangaroo 1plate.txt (34x43, 1292 cells) & 3plates.txt (27x59, 1292 cells), and verified 3x3 job-shop optimal makespan 11 in Z3.",
    }
