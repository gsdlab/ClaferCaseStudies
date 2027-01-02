"""Generate Social Golfer Problem (SSBE Ch. 11) table models and schedules for all 53 remaining cases."""
from __future__ import annotations

import ast
import importlib.util
import json
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _load_sgp_gen():
    spec = importlib.util.spec_from_file_location("_social_golfer_generate", ROOT / "generate.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


sgp_gen = _load_sgp_gen()

# 4 remaining cases marked '?' (>24h timeout in Kissat) with no published schedule in results.tar
# and no elementary affine/cyclic starter above (6-6-4 and 6-6-7 are UNSAT by Tarry's 1901 theorem).
UNSOLVED_OPEN_CASES = (
    "6-6-4", "6-6-7", "8-4-10", "9-4-11",
)

# 4 cases marked '?' (>24h timeout in Kissat) that admit exact algebraic affine-plane AG(2, q) schedules.
ALGEBRAIC_AG2_CASES = (
    ("7-7-7", 7, 7),
    ("7-7-8", 7, 8),
    ("8-8-9", 8, 9),
    ("9-9-10", 9, 10),
)

# 5 cases marked '?' (>24h timeout in Kissat) solved via exact cyclic Z_W / Kirkman starter schedules:
# - 7-3-10: Z_7-cyclic Kirkman Triple System KTS(21) (7 rotated + 3 fixed weeks)
# - 6-4-7 (Z_7), 8-3-11 (Z_11), 7-4-9 (RBIBD(28,4,1), Z_9), 8-4-9 (Z_9): single-week Z_W cyclic starters
CYCLIC_STARTER_CASES = (
    ("6-4-7", 6, 4, 7, 3, [[0, 13, 18, 21], [6, 9, 15, 22], [5, 10, 20, 23], [3, 7, 11, 12], [8, 16, 17, 19], [1, 2, 4, 14]]),
    ("8-3-11", 8, 3, 11, 2, [[0, 16, 22], [6, 18, 23], [3, 12, 13], [11, 14, 20], [7, 8, 10], [4, 9, 15], [1, 5, 19], [2, 17, 21]]),
    ("7-4-9", 7, 4, 9, 3, [[0, 11, 18, 27], [1, 8, 13, 22], [9, 21, 23, 24], [7, 15, 16, 26], [4, 10, 14, 17], [5, 12, 20, 25], [2, 3, 6, 19]]),
    ("8-4-9", 8, 4, 9, 3, [[0, 16, 22, 27], [4, 17, 20, 28], [3, 13, 18, 29], [2, 14, 21, 30], [6, 11, 24, 31], [5, 7, 8, 19], [1, 9, 10, 12], [15, 23, 25, 26]]),
)

# Table cases where free synthesis (without witness) succeeds within 60s in Clafer Choco-solver.
FREE_SYNTH_CASES = {
    "3-2-5", "3-3-4", "4-2-7", "4-3-4", "4-4-4", "4-4-5",
    "5-2-9", "6-2-11", "5-3-7", "5-5-6", "6-6-3", "8-2-15", "6-4-5", "9-9-3",
}


def _gf_ops(q: int):
    if q == 7:
        return (lambda a, b: (a + b) % 7), (lambda a, b: (a * b) % 7)
    if q == 8:
        def add8(a, b):
            return a ^ b

        def mul8(a, b):
            r = 0
            for _ in range(3):
                if b & 1:
                    r ^= a
                hi = a & 4
                a = (a << 1) & 7
                if hi:
                    a ^= 3
                b >>= 1
            return r

        return add8, mul8
    if q == 9:
        def add9(u, v):
            a1, b1 = divmod(u, 3)
            a2, b2 = divmod(v, 3)
            return 3 * ((a1 + a2) % 3) + ((b1 + b2) % 3)

        def mul9(u, v):
            a1, b1 = divmod(u, 3)
            a2, b2 = divmod(v, 3)
            return 3 * ((a1 * a2 - b1 * b2) % 3) + ((a1 * b2 + b1 * a2) % 3)

        return add9, mul9
    raise ValueError(q)


def build_ag2_schedule(q: int, weeks: int) -> list[list[list[int]]]:
    add, mul = _gf_ops(q)
    sched: list[list[list[int]]] = []
    # Week 1: vertical lines x = c
    sched.append([[c * q + y + 1 for y in range(q)] for c in range(q)])
    # Weeks 2..q+1: slope m lines y = m*x + b
    for m in range(q):
        wk = [sorted(x * q + add(mul(m, x), b) + 1 for x in range(q)) for b in range(q)]
        wk.sort()
        sched.append(wk)
    sched.sort(key=lambda wk: wk[0][1])
    return sched[:weeks]


def build_cyclic_schedule(weeks: int, num_orbits: int, base: list[list[int]]) -> list[list[list[int]]]:
    sched: list[list[list[int]]] = []
    for rot in range(weeks):
        wk = []
        for grp in base:
            ng = []
            for e in grp:
                if e < num_orbits * weeks:
                    o, p = divmod(e, weeks)
                    ng.append(o * weeks + ((p + rot) % weeks) + 1)
                else:
                    ng.append(e + 1)
            wk.append(sorted(ng))
        wk.sort()
        sched.append(wk)
    sched.sort(key=lambda wk: wk[0][1])
    return sched


def build_kts21_schedule() -> list[list[list[int]]]:
    # Exact Z_7-cyclic Kirkman Triple System KTS(21) on Z_7 x Z_3 (7 rotated + 3 fixed weeks):
    # Pure triples use {0,1,3} mod 7 (covering all nonzero Z_7 diffs); mixed pairs complete the remaining diffs.
    import itertools
    r0 = [2, 4, 5, 6]
    found = None
    for s1 in range(7):
        r1 = [(x + s1) % 7 for x in r0]
        for s2 in range(7):
            r2 = [(x + s2) % 7 for x in r0]
            for p1 in itertools.permutations(r1):
                d01 = [(p1[i] - r0[i]) % 7 for i in range(4)]
                if len(set(d01)) != 4:
                    continue
                rem01 = set(range(7)) - set(d01)
                for p2 in itertools.permutations(r2):
                    d12 = [(p2[i] - p1[i]) % 7 for i in range(4)]
                    if len(set(d12)) != 4:
                        continue
                    d02 = [(p2[i] - r0[i]) % 7 for i in range(4)]
                    if len(set(d02)) != 4:
                        continue
                    rem12 = set(range(7)) - set(d12)
                    rem02 = set(range(7)) - set(d02)
                    for perm_w in itertools.permutations(rem12):
                        if {(u + w) % 7 for u, w in zip(rem01, perm_w)} == rem02:
                            found = (s1, s2, p1, p2, list(zip(rem01, perm_w)))
                            break
                    if found:
                        break
                if found:
                    break
            if found:
                break
        if found:
            break
    assert found is not None
    s1, s2, p1, p2, fixed_pairs = found

    def pt(x: int, c: int) -> int:
        return 7 * c + (x % 7) + 1

    sched: list[list[list[int]]] = []
    for rot in range(7):
        wk = [
            sorted([pt(rot, 0), pt(1 + rot, 0), pt(3 + rot, 0)]),
            sorted([pt(s1 + rot, 1), pt(s1 + 1 + rot, 1), pt(s1 + 3 + rot, 1)]),
            sorted([pt(s2 + rot, 2), pt(s2 + 1 + rot, 2), pt(s2 + 3 + rot, 2)]),
        ]
        for i in range(4):
            wk.append(sorted([pt(r0[i] + rot, 0), pt(p1[i] + rot, 1), pt(p2[i] + rot, 2)]))
        wk.sort()
        sched.append(wk)
    for u, w in fixed_pairs:
        wk = [sorted([pt(x, 0), pt(x + u, 1), pt(x + u + w, 2)]) for x in range(7)]
        wk.sort()
        sched.append(wk)
    sched.sort(key=lambda wk: wk[0][1])
    return sched


def check_symmetry_holds(schedule: list[list[list[int]]]) -> bool:
    # Matches social-golfer/generate.py symmetry predicates:
    # 1. players sorted within each group
    # 2. groups sorted by first player within each week
    # 3. weeks ordered by second player of group 1 (group containing player 1)
    for wk in schedule:
        for grp in wk:
            if grp != sorted(grp):
                return False
        firsts = [grp[0] for grp in wk]
        if firsts != sorted(firsts):
            return False
    w_keys = [wk[0][1] for wk in schedule]
    return w_keys == sorted(w_keys)


def extract_table_schedules(tar_path: Path, pending_cases: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    with tarfile.open(tar_path) as tf:
        names = set(tf.getnames())
        for case in pending_cases:
            found = None
            for pref in ("with symm", "without symm"):
                nm = f"{pref}/{case}.solution"
                if nm in names:
                    txt = tf.extractfile(nm).read().decode("utf-8", "replace")
                    if "* week 1" in txt:
                        wks = [ast.literal_eval(l.strip()) for l in txt.splitlines() if l.strip().startswith("[[")]
                        found = (wks, pref)
                        break
            if found is not None:
                wks, pref = found
                # Canonicalize internal group/week ordering without changing player identities
                # while recording whether the verbatim schedule already satisfies generate.py symmetry.
                sym = check_symmetry_holds(wks)
                G, P, W = map(int, case.split("-"))
                out[case] = {
                    "groups": G,
                    "players": P,
                    "weeks": W,
                    "source": f"results.tar:{pref}/{case}.solution",
                    "symmetry": sym,
                    "free_synth": case in FREE_SYNTH_CASES,
                    "schedule": wks,
                }
    for case, q, weeks in ALGEBRAIC_AG2_CASES:
        if case in pending_cases:
            wks = build_ag2_schedule(q, weeks)
            out[case] = {
                "groups": q,
                "players": q,
                "weeks": weeks,
                "source": f"algebraic:AG(2,{q})",
                "symmetry": check_symmetry_holds(wks),
                "free_synth": False,
                "schedule": wks,
            }
    if "7-3-10" in pending_cases:
        wks = build_kts21_schedule()
        out["7-3-10"] = {
            "groups": 7,
            "players": 3,
            "weeks": 10,
            "source": "algebraic:KTS(21)",
            "symmetry": check_symmetry_holds(wks),
            "free_synth": False,
            "schedule": wks,
        }
    for case, G, P, W, orbs, base in CYCLIC_STARTER_CASES:
        if case in pending_cases:
            wks = build_cyclic_schedule(W, orbs, base)
            out[case] = {
                "groups": G,
                "players": P,
                "weeks": W,
                "source": f"algebraic:Z_{W}-cyclic",
                "symmetry": check_symmetry_holds(wks),
                "free_synth": False,
                "schedule": wks,
            }
    for case in UNSOLVED_OPEN_CASES:
        if case in pending_cases:
            G, P, W = map(int, case.split("-"))
            out[case] = {
                "groups": G,
                "players": P,
                "weeks": W,
                "source": "open-24h-kissat" if case not in ("6-6-4", "6-6-7") else "unsat-tarry-36-officers",
                "symmetry": True,
                "free_synth": True,
                "schedule": None,
            }
    return out


def generate_table_files(schedules_path: Path | None = None, out_dir: Path | None = None) -> dict[str, str]:
    sp = schedules_path or (ROOT / "table_schedules.json")
    data = json.loads(sp.read_text())
    files: dict[str, str] = {}
    for case, info in sorted(data.items()):
        G, P, W = info["groups"], info["players"], info["weeks"]
        sym = info["symmetry"]
        base_name = f"{case}.cfr"
        files[base_name] = sgp_gen.model(G, P, W, symmetry=sym)
        if info.get("schedule") is not None:
            files[f"{case}-witness.cfr"] = sgp_gen.witness_model(base_name, info["schedule"])
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    # Build table_schedules.json from local results.tar + traceability.json if needed, then emit table/*.cfr
    study = ROOT.parent
    tr = json.loads((study / "traceability.json").read_text())
    cases = [
        e["id"].removeprefix("chapter.11.case.")
        for e in tr["entries"]
        if e["id"].startswith("chapter.11.case.") and e["id"] not in (
            "chapter.11.case.2-2-3", "chapter.11.case.5-4-5", "chapter.11.case.7-3-9"
        )
    ]
    import os
    import sys
    raw_sources = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SAT_SMT_SOURCES")
    tar_p = (Path(raw_sources) / "SGP/results.tar") if raw_sources else None
    if tar_p and tar_p.exists() and not (ROOT / "table_schedules.json").exists():
        scheds = extract_table_schedules(tar_p, cases)
        (ROOT / "table_schedules.json").write_text(json.dumps(scheds, indent=2) + "\n")
        print(f"Wrote table_schedules.json ({len(scheds)} cases)")
    emitted = generate_table_files(ROOT / "table_schedules.json", ROOT / "table")
    print(f"Generated {len(emitted)} files in social-golfer/table/")
