"""Generate Clafer models for SSBE §22.8 (Job-Shop Scheduling: fixed makespan & Chad Brewbaker MaxSMT)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

JOBS_3X3 = [
    [(0, 3), (1, 2), (2, 2)],
    [(0, 2), (2, 1), (1, 4)],
    [(1, 4), (2, 3)],
]

JOBS_10X10_SAS = [
    [(2, 44), (3,  5), (5, 58), (4, 97), (0,  9), (7, 84), (8, 77), (9, 96), (1, 58), (6, 89)],
    [(4, 15), (7, 31), (1, 87), (8, 57), (0, 77), (3, 85), (2, 81), (5, 39), (9, 73), (6, 21)],
    [(9, 82), (6, 22), (4, 10), (3, 70), (1, 49), (0, 40), (8, 34), (2, 48), (7, 80), (5, 71)],
    [(1, 91), (2, 17), (7, 62), (5, 75), (8, 47), (4, 11), (3,  7), (6, 72), (9, 35), (0, 55)],
    [(6, 71), (1, 90), (3, 75), (0, 64), (2, 94), (8, 15), (4, 12), (7, 67), (9, 20), (5, 50)],
    [(7, 70), (5, 93), (8, 77), (2, 29), (4, 58), (6, 93), (3, 68), (1, 57), (9,  7), (0, 52)],
    [(6, 87), (1, 63), (4, 26), (5,  6), (2, 82), (3, 27), (7, 56), (8, 48), (9, 36), (0, 95)],
    [(0, 36), (5, 15), (8, 41), (9, 78), (3, 76), (6, 84), (4, 30), (7, 76), (2, 36), (1,  8)],
    [(5, 88), (2, 81), (3, 13), (6, 82), (4, 54), (7, 13), (8, 29), (9, 40), (1, 78), (0, 75)],
    [(9, 88), (4, 54), (6, 64), (7, 32), (0, 52), (2,  6), (8, 54), (5, 82), (3,  6), (1, 26)],
]


def _render_jobshop(
    title: str,
    jobs: list[list[tuple[int, int]]],
    max_time: int,
    fixed_makespan: int | None,
    old_overlap: bool,
    optimize: bool,
) -> str:
    lines = [
        f"//# OPTIONS --minint=0 --maxint={max_time}",
        f"// {title}",
        "Schedule",
        "  makespan -> integer",
    ]
    if fixed_makespan is not None:
        lines.append(f"  [ makespan = {fixed_makespan} ]")
    else:
        lines.append(f"  [ makespan >= 1 && makespan <= {max_time} ]")

    by_machine: dict[int, list[tuple[str, int]]] = {}
    for j, tasks in enumerate(jobs):
        for s, (m, d) in enumerate(tasks):
            tname = f"j{j}_s{s}"
            lines.append(f"  {tname} -> integer")
            by_machine.setdefault(m, []).append((tname, d))

    # Precedence & bounds
    for j, tasks in enumerate(jobs):
        for s, (m, d) in enumerate(tasks):
            tname = f"j{j}_s{s}"
            lines.append(f"  [ {tname} >= 0 && {tname} <= makespan && {tname} + {d} <= makespan ]")
            if s > 0:
                prev_name = f"j{j}_s{s-1}"
                prev_d = tasks[s - 1][1]
                lines.append(f"  [ {tname} >= {prev_name} + {prev_d} ]")

    # Machine non-overlap
    for m, mtasks in sorted(by_machine.items()):
        for a in range(len(mtasks)):
            for b in range(a + 1, len(mtasks)):
                n1, d1 = mtasks[a]
                n2, d2 = mtasks[b]
                if old_overlap:
                    # Verbatim 4-clause non-overlap from other/job_shop/job.py
                    lines.append(
                        f"  [ ({n2} >= {n1} + {d1} || {n2} < {n1}) && ({n2} + {d2} > {n1} + {d1} || {n2} + {d2} <= {n1})"
                        f" && ({n1} >= {n2} + {d2} || {n1} < {n2}) && ({n1} + {d1} > {n2} + {d2} || {n1} + {d1} <= {n2}) ]"
                    )
                else:
                    # Clean 2-clause non-overlap from Chad Brewbaker's job_fix.py
                    lines.append(f"  [ {n2} >= {n1} + {d1} || {n1} >= {n2} + {d2} ]")

    if optimize:
        lines.append("<< minimize Schedule.makespan >>")
    return "\n".join(lines) + "\n"


def _render_jobshop_idiomatic(
    title: str,
    jobs: list[list[tuple[int, int]]],
    max_time: int,
    fixed_makespan: int | None,
    optimize: bool,
) -> str:
    """Idiomatic OO Clafer model: abstract Machine/Op + single quantified non-overlap."""
    n_machines = 1 + max(m for tasks in jobs for m, _ in tasks)
    lines = [
        f"//# OPTIONS --minint=0 --maxint={max_time}",
        f"// {title}",
        "abstract Machine",
        *[f"m{m} : Machine" for m in range(n_machines)],
        "Schedule",
        f"  makespan -> integer = {fixed_makespan}" if fixed_makespan is not None else "  makespan -> integer",
    ]
    if fixed_makespan is None:
        lines.append(f"    [ this >= 1 && this <= {max_time} ]")
    lines += [
        "abstract Op",
        "  machine -> Machine",
        "  start -> integer",
        "  duration -> integer",
        "  [ start >= 0 && start + duration <= Schedule.makespan ]",
    ]
    for j, tasks in enumerate(jobs):
        lines.append(f"Job{j}")
        for s, (m, d) in enumerate(tasks):
            lines.append(f"  s{s} : Op")
            if s == 0:
                lines.append(f"    [ machine = m{m} && duration = {d} ]")
            else:
                lines.append(f"    [ machine = m{m} && duration = {d} && start >= s{s-1}.start + s{s-1}.duration ]")
    lines.append(
        "[ all disj a; b : Op | a.machine = b.machine => "
        "(a.start >= b.start + b.duration || b.start >= a.start + a.duration) ]"
    )
    if optimize:
        lines.append("<< minimize Schedule.makespan >>")
    return "\n".join(lines) + "\n"


def models() -> dict[str, str]:
    out: dict[str, str] = {}

    # 1. §22.8.1 3x3 Google OR-Tools job-shop with job.py's 4-clause overlap
    out["jobshop-3x3-m11.cfr"] = _render_jobshop(
        "SSBE 22.8.1 (job.py): 3x3 job-shop with 4-clause non-overlap at makespan = 11 (SAT).",
        JOBS_3X3, max_time=20, fixed_makespan=11, old_overlap=True, optimize=False,
    )
    out["jobshop-3x3-m10-unsat.cfr"] = _render_jobshop(
        "SSBE 22.8.1 (job.py): 3x3 job-shop at makespan = 10 is UNSAT (proving 11 optimal).",
        JOBS_3X3, max_time=20, fixed_makespan=10, old_overlap=True, optimize=False,
    )
    # Exact equivalence proof: job.py 4-clause overlap <=> job_fix.py 2-clause overlap (for positive durations)
    out["overlap-equiv-consistency.cfr"] = (
        "//# OPTIONS --minint=0 --maxint=20\n"
        "// SSBE 22.8: consistency witness for job.py vs job_fix.py non-overlap equivalence.\n"
        "Check\n"
        "  b1 -> integer\n  e1 -> integer\n  b2 -> integer\n  e2 -> integer\n"
        "  [ b1 = 0 && e1 = 3 && b2 = 3 && e2 = 5 ]\n"
        "  [ (b2 >= e1 || b2 < b1) && (e2 > e1 || e2 <= b1) && (b1 >= e2 || b1 < b2) && (e1 > e2 || e1 <= b2) ]\n"
        "  [ b2 >= e1 || b1 >= e2 ]\n"
    )
    out["overlap-equiv-unsat.cfr"] = (
        "//# OPTIONS --minint=0 --maxint=20\n"
        "// SSBE 22.8: prove job.py 4-clause overlap <=> job_fix.py 2-clause overlap for positive durations (UNSAT).\n"
        "Check\n"
        "  b1 -> integer\n  e1 -> integer\n  b2 -> integer\n  e2 -> integer\n"
        "  [ e1 > b1 && e2 > b2 ]\n"
        "  [ !(((b2 >= e1 || b2 < b1) && (e2 > e1 || e2 <= b1) && (b1 >= e2 || b1 < b2) && (e1 > e2 || e1 <= b2)) <=> (b2 >= e1 || b1 >= e2)) ]\n"
    )

    # 2. §22.8.2 Chad Brewbaker's MaxSMT optimization on 3x3 job-shop -> optimal makespan = 11
    out["jobshop-3x3-opt.cfr"] = _render_jobshop(
        "SSBE 22.8.2 (job_fix.py): Chad Brewbaker MaxSMT optimization on 3x3 job-shop (opt makespan = 11).",
        JOBS_3X3, max_time=20, fixed_makespan=None, old_overlap=False, optimize=True,
    )

    # 3. §22.8.1 / §22.8.2 Full 10x10 (100 tasks) SAS benchmark at makespan <= 842
    out["jobshop-10x10-m842.cfr"] = _render_jobshop(
        "SSBE 22.8 (job_fix.py / SAS 10x10): full 100-task job-shop feasibility at makespan = 842.",
        JOBS_10X10_SAS, max_time=850, fixed_makespan=842, old_overlap=False, optimize=False,
    )

    # 4. Side-by-side idiomatic Clafer OO encodings (Machine/Op + single quantified non-overlap)
    out["idiomatic-3x3-opt.cfr"] = _render_jobshop_idiomatic(
        "SSBE 22.8.2 idiomatic Clafer: abstract Machine/Op + single quantified non-overlap (3x3 MaxSMT).",
        JOBS_3X3, max_time=20, fixed_makespan=None, optimize=True,
    )
    out["idiomatic-10x10-m842.cfr"] = _render_jobshop_idiomatic(
        "SSBE 22.8 idiomatic Clafer: 100-task SAS 10x10 with zero manual pairwise non-overlap clauses.",
        JOBS_10X10_SAS, max_time=850, fixed_makespan=842, optimize=False,
    )
    return out


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 22 §22.8 job-shop Clafer files.")


if __name__ == "__main__":
    main()
