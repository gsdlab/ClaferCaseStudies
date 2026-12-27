"""Independent oracles, strict decoders, and workload checkers for Phase 3
side-by-side idiomatic vs. solver-tuned Clafer encodings."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from harness.common import STUDY_ROOT, named, require
from harness.problems.reference_problems import (
    feasible_vm_selections,
    minimum_backup_selections,
    two_bit_additions,
    validate_golf_schedule,
)


def _load_mod(rel_path: str, mod_name: str):
    path = STUDY_ROOT / rel_path
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. Idiomatic OO Job-Shop (3x3 opt & 10x10 SAS)
# ---------------------------------------------------------------------------

def decode_idiomatic_jobshop(
    inst: dict, jobs: list[list[tuple[int, int]]]
) -> tuple[int, list[list[int]]]:
    """Strictly decode Schedule.makespan, m0..mM, and Job0..J.s0..sS."""
    roots = named(inst.get("elements", []))
    n_machines = 1 + max(m for tasks in jobs for m, _ in tasks)
    machine_uid_to_idx: dict[str, int] = {}
    for m in range(n_machines):
        key = f"m{m}"
        require(key in roots and isinstance(roots[key].get("uid"), str) and bool(roots[key]["uid"]),
                f"Missing machine {key}")
        machine_uid_to_idx[roots[key]["uid"]] = m
    require(len(machine_uid_to_idx) == n_machines, "Duplicate machine UIDs")

    require("Schedule" in roots, "Missing Schedule root")
    sched = named(roots["Schedule"].get("elements", []))
    require("makespan" in sched and type(sched["makespan"].get("value")) is int, "Missing makespan")
    makespan = sched["makespan"]["value"]

    starts: list[list[int]] = []
    by_machine: dict[int, list[tuple[int, int, str]]] = {}
    for j, tasks in enumerate(jobs):
        jkey = f"Job{j}"
        require(jkey in roots, f"Missing {jkey}")
        ops = named(roots[jkey].get("elements", []))
        require(set(ops) == {f"s{s}" for s in range(len(tasks))}, f"Unexpected ops under {jkey}")
        j_starts: list[int] = []
        for s, (exp_m, exp_d) in enumerate(tasks):
            op = named(ops[f"s{s}"].get("elements", []))
            require(set(op) == {"machine", "start", "duration"}, f"Unexpected fields in {jkey}.s{s}")
            m_uid = op["machine"].get("value")
            st = op["start"].get("value")
            dur = op["duration"].get("value")
            require(m_uid in machine_uid_to_idx and machine_uid_to_idx[m_uid] == exp_m,
                    f"Wrong machine reference in {jkey}.s{s}")
            require(type(dur) is int and dur == exp_d, f"Wrong duration in {jkey}.s{s}")
            require(type(st) is int and 0 <= st and st + dur <= makespan,
                    f"Out-of-bounds start time in {jkey}.s{s}: {st}+{dur} > {makespan}")
            if s > 0:
                prev_st = j_starts[-1]
                prev_d = tasks[s - 1][1]
                require(st >= prev_st + prev_d, f"Precedence violated in {jkey}.s{s}")
            j_starts.append(st)
            by_machine.setdefault(exp_m, []).append((st, st + dur, f"{jkey}.s{s}"))
        starts.append(j_starts)

    for m, intervals in by_machine.items():
        intervals.sort()
        for i in range(len(intervals) - 1):
            require(intervals[i][1] <= intervals[i + 1][0],
                    f"Machine m{m} overlap: {intervals[i]} vs {intervals[i+1]}")
    return makespan, starts


# ---------------------------------------------------------------------------
# 2. Idiomatic 4x4 Domino Tilings (matching & `one (...)`)
# ---------------------------------------------------------------------------

def domino_4x4_tilings() -> set[frozenset[tuple[tuple[int, int], tuple[int, int]]]]:
    """Independent backtracking enumeration of all 36 domino tilings of a 4x4 grid."""
    sols: set[frozenset[tuple[tuple[int, int], tuple[int, int]]]] = set()
    used = [[False] * 4 for _ in range(4)]

    def bt(acc: list[tuple[tuple[int, int], tuple[int, int]]]) -> None:
        first = None
        for r in range(4):
            for c in range(4):
                if not used[r][c]:
                    first = (r, c)
                    break
            if first is not None:
                break
        if first is None:
            sols.add(frozenset(acc))
            return
        r, c = first
        used[r][c] = True
        for nr, nc in ((r, c + 1), (r + 1, c)):
            if 0 <= nr < 4 and 0 <= nc < 4 and not used[nr][nc]:
                used[nr][nc] = True
                acc.append(((r, c), (nr, nc)))
                bt(acc)
                acc.pop()
                used[nr][nc] = False
        used[r][c] = False

    bt([])
    require(len(sols) == 36, f"Expected 36 domino tilings, got {len(sols)}")
    return sols


def decode_domino_matching(inst: dict) -> frozenset[tuple[tuple[int, int], tuple[int, int]]]:
    roots = named(inst.get("elements", []))
    require(set(roots) == {"board"}, "Expected board : DominoGrid<4, 4> root")
    cells = named(roots["board"].get("elements", []))
    expected_cells = {f"c_{r}_{c}" for r in range(4) for c in range(4)}
    require(set(cells) == expected_cells, "Expected all 16 c_{r}_{c} MatchedNode clafers")
    uid_to_rc: dict[str, tuple[int, int]] = {}
    for r in range(4):
        for c in range(4):
            uid = cells[f"c_{r}_{c}"].get("uid")
            require(isinstance(uid, str) and bool(uid), f"Missing UID on c_{r}_{c}")
            uid_to_rc[uid] = (r, c)
    require(len(uid_to_rc) == 16, "Duplicate cell UIDs")

    partner_map: dict[tuple[int, int], tuple[int, int]] = {}
    for r in range(4):
        for c in range(4):
            fields = named(cells[f"c_{r}_{c}"].get("elements", []))
            require(set(fields) == {"partner"}, f"Unexpected fields in c_{r}_{c}")
            p_uid = fields["partner"].get("value")
            require(p_uid in uid_to_rc, f"Invalid partner reference in c_{r}_{c}")
            pr, pc = uid_to_rc[p_uid]
            require(abs(r - pr) + abs(c - pc) == 1, f"Non-adjacent partner {(r,c)} -> {(pr,pc)}")
            partner_map[(r, c)] = (pr, pc)

    edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    for cell, p in partner_map.items():
        require(partner_map[p] == cell, f"Non-reciprocal partner {cell} -> {p}")
        a, b = (cell, p) if cell < p else (p, cell)
        edges.add((a, b))
    require(len(edges) == 8, f"Expected 8 dominoes, got {len(edges)}")
    return frozenset(edges)


def decode_domino_one(inst: dict) -> frozenset[tuple[tuple[int, int], tuple[int, int]]]:
    t_mod = _load_mod("tiling/generate.py", "_idiomatic_tiling_gen")
    pls = t_mod.find_placements(["****"] * 4, t_mod.DOMINO)
    roots = named(inst.get("elements", []))
    require(set(roots) == {"Tiling"}, "Expected Tiling root")
    chosen = named(roots["Tiling"].get("elements", []))
    covered: set[tuple[int, int]] = set()
    edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    for ident, node in chosen.items():
        require(ident.startswith("p") and ident[1:].isdigit(), f"Unexpected placement {ident}")
        require("value" not in node and not node.get("elements"), "Placement must be plain feature")
        idx = int(ident[1:])
        require(0 <= idx < len(pls), f"Out-of-range placement {idx}")
        _, pcells = pls[idx]
        c1, c2 = sorted(pcells)
        require(c1 not in covered and c2 not in covered, f"Overlapping domino {ident}")
        covered.add(c1)
        covered.add(c2)
        edges.add((c1, c2))
    require(len(covered) == 16 and len(edges) == 8, "Board not exactly covered by 8 dominoes")
    return frozenset(edges)


# ---------------------------------------------------------------------------
# 3. Idiomatic VM Packing (`hosted -> VM *`) & Backups (`stored -> File *`)
# ---------------------------------------------------------------------------

def decode_vm_hosted(inst: dict, servers_spec: list[list[int]], vms_spec: list[list[int]]) -> tuple[int, ...]:
    roots = named(inst.get("elements", []))
    vm_uid_to_idx: dict[str, int] = {}
    for i, (ram, stor) in enumerate(vms_spec):
        key = f"vm{i}"
        require(key in roots and isinstance(roots[key].get("uid"), str) and bool(roots[key]["uid"]),
                f"Missing {key}")
        vm_uid_to_idx[roots[key]["uid"]] = i
        vf = named(roots[key].get("elements", []))
        require(vf["ram"]["value"] == ram and vf["storage"]["value"] == stor, f"VM {key} spec changed")

    selected: list[int] = []
    assigned: set[int] = set()
    for i, (cap_ram, cap_stor) in enumerate(servers_spec):
        key = f"srv{i}"
        if key not in roots:
            continue
        selected.append(i)
        elems = roots[key].get("elements", [])
        ram_val = stor_val = None
        hosted_vms: list[int] = []
        for el in elems:
            if el["ident"] == "ram":
                ram_val = el.get("value")
            elif el["ident"] == "storage":
                stor_val = el.get("value")
            elif el["ident"] == "hosted":
                uid = el.get("value")
                require(uid in vm_uid_to_idx, f"Unknown hosted VM uid under {key}")
                hosted_vms.append(vm_uid_to_idx[uid])
            else:
                raise ValueError(f"Unexpected element {el['ident']} under {key}")
        require(ram_val == cap_ram and stor_val == cap_stor, f"Server {key} capacity changed")
        require(len(set(hosted_vms)) == len(hosted_vms), f"Duplicate hosted VM on {key}")
        for v in hosted_vms:
            require(v not in assigned, f"VM {v} hosted on multiple servers")
            assigned.add(v)
        used_ram = sum(vms_spec[v][0] for v in hosted_vms)
        used_stor = sum(vms_spec[v][1] for v in hosted_vms)
        require(used_ram <= cap_ram and used_stor <= cap_stor,
                f"Server {key} overloaded: ram {used_ram}/{cap_ram}, stor {used_stor}/{cap_stor}")

    require(assigned == set(range(len(vms_spec))), f"Not all VMs hosted: {len(assigned)}/{len(vms_spec)}")
    return tuple(selected)


def decode_backup_hosted(inst: dict, storages_spec: list[int], files_spec: list[int]) -> tuple[int, ...]:
    roots = named(inst.get("elements", []))
    file_uid_to_idx: dict[str, int] = {}
    for i, sz in enumerate(files_spec):
        key = f"file{i}"
        require(key in roots and isinstance(roots[key].get("uid"), str) and bool(roots[key]["uid"]),
                f"Missing {key}")
        file_uid_to_idx[roots[key]["uid"]] = i
        ff = named(roots[key].get("elements", []))
        require(ff["size"]["value"] == sz, f"File {key} size changed")

    selected: list[int] = []
    assigned: set[int] = set()
    for i, cap in enumerate(storages_spec):
        key = f"disk{i}"
        if key not in roots:
            continue
        selected.append(i)
        elems = roots[key].get("elements", [])
        cap_val = None
        stored_files: list[int] = []
        for el in elems:
            if el["ident"] == "capacity":
                cap_val = el.get("value")
            elif el["ident"] == "stored":
                uid = el.get("value")
                require(uid in file_uid_to_idx, f"Unknown stored file uid under {key}")
                stored_files.append(file_uid_to_idx[uid])
            else:
                raise ValueError(f"Unexpected element {el['ident']} under {key}")
        require(cap_val == cap, f"Disk {key} capacity changed")
        require(len(set(stored_files)) == len(stored_files), f"Duplicate stored file on {key}")
        for f in stored_files:
            require(f not in assigned, f"File {f} stored on multiple disks")
            assigned.add(f)
        used = sum(files_spec[f] for f in stored_files)
        require(used <= cap, f"Disk {key} overloaded: {used}/{cap}")

    require(0 in selected, "Required disk0 missing")
    require(assigned == set(range(len(files_spec))), f"Not all files stored: {len(assigned)}/{len(files_spec)}")
    return tuple(selected)


# ---------------------------------------------------------------------------
# 4. Social Golfer 5-4-5 Idiomatic (`groups : Group 5`) & Inverse (`w0..w4`)
# ---------------------------------------------------------------------------

def decode_golf_545_idiomatic(inst: dict) -> tuple[tuple[tuple[int, ...], ...], ...]:
    roots = named(inst.get("elements", []))
    uid_to_rank: dict[str, int] = {}
    for p in range(20):
        key = f"p_{p}"
        require(key in roots and isinstance(roots[key].get("uid"), str) and bool(roots[key]["uid"]),
                f"Missing {key}")
        pf = named(roots[key].get("elements", []))
        require(pf["rank"]["value"] == p + 1, f"Wrong rank on {key}")
        uid_to_rank[roots[key]["uid"]] = p + 1

    weeks: list[tuple[tuple[int, ...], ...]] = []
    for w in range(5):
        wkey = f"w_{w}"
        require(wkey in roots, f"Missing {wkey}")
        idx_val = None
        groups: list[tuple[int, ...]] = []
        for el in roots[wkey].get("elements", []):
            if el["ident"] == "index":
                idx_val = el.get("value")
            elif el["ident"] == "groups":
                members = [el_m.get("value") for el_m in el.get("elements", []) if el_m["ident"] == "members"]
                require(len(members) == 4 and all(m in uid_to_rank for m in members),
                        f"Invalid group members in {wkey}")
                ranks = tuple(sorted(uid_to_rank[m] for m in members))
                require(len(set(ranks)) == 4, f"Duplicate golfer inside group in {wkey}")
                groups.append(ranks)
            else:
                raise ValueError(f"Unexpected element {el['ident']} under {wkey}")
        require(idx_val == w and len(groups) == 5, f"Invalid week {wkey}")
        weeks.append(tuple(sorted(groups)))
    sched = tuple(weeks)
    validate_golf_schedule(sched, groups=5, players=4, weeks=5, symmetry=False)
    return sched


def decode_golf_545_inverse(inst: dict) -> tuple[tuple[tuple[int, ...], ...], ...]:
    roots = named(inst.get("elements", []))
    require(set(roots) == {f"p_{i}" for i in range(20)}, "Expected p_0..p_19 Golfer roots")
    week_groups: list[list[list[int]]] = [[[] for _ in range(5)] for _ in range(5)]
    for i in range(20):
        pf = named(roots[f"p_{i}"].get("elements", []))
        require(set(pf) == {f"w_{w}" for w in range(5)}, f"Unexpected week fields on p_{i}")
        for w in range(5):
            g = pf[f"w_{w}"].get("value")
            require(type(g) is int and 0 <= g <= 4, f"Invalid group index {g} for p_{i}.w_{w}")
            week_groups[w][g].append(i + 1)
    sched = tuple(tuple(sorted(tuple(sorted(grp)) for grp in week)) for week in week_groups)
    validate_golf_schedule(sched, groups=5, players=4, weeks=5, symmetry=False)
    return sched


# ---------------------------------------------------------------------------
# 5. Pure Feature-Model Package Manager (`fm-xor-*.cfr`)
# ---------------------------------------------------------------------------

def decode_pkg_fm_xor(inst: dict) -> dict[str, str | None]:
    roots = named(inst.get("elements", []))
    require(set(roots) == {"System"}, "Expected System root")
    sys_el = named(roots["System"].get("elements", []))
    expected_pkgs = {"libA", "libB", "libC", "libD", "programA", "programB"}
    require(set(sys_el) == expected_pkgs, f"Unexpected package groups: {set(sys_el)}")
    out: dict[str, str | None] = {}
    for pkg in sorted(expected_pkgs):
        ver_nodes = sys_el[pkg].get("elements", [])
        require(len(ver_nodes) <= 1, f"mux violated on {pkg}: {len(ver_nodes)} versions")
        if ver_nodes:
            v = ver_nodes[0]
            require("value" not in v and not v.get("elements"), f"Version {v['ident']} must be plain feature")
            out[pkg] = v["ident"]
        else:
            out[pkg] = None
    return out


# ---------------------------------------------------------------------------
# 6. Modular Two-Bit Adder (`two-bit-adder/modular-gates.cfr`)
# ---------------------------------------------------------------------------

def decode_modular_adder(inst: dict) -> tuple[int, int, int]:
    roots = named(inst.get("elements", []))
    require(set(roots) == {"left", "right", "result", "bit0", "bit1"},
            f"Unexpected adder roots: {set(roots)}")

    def word_bits(name: str) -> tuple[int, int]:
        ch = named(roots[name].get("elements", []))
        require(set(ch) <= {"b_0", "b_1"}, f"Unexpected bits in {name}")
        for item in ch.values():
            require("value" not in item and not item.get("elements"), "Bit must be plain feature")
        return int("b_0" in ch), int("b_1" in ch)

    ll, lh = word_bits("left")
    rl, rh = word_bits("right")
    sl, sh = word_bits("result")

    # Also verify internal HalfAdder / FullAdder pin consistency!
    b0 = set(named(roots["bit0"].get("elements", [])))
    require(b0 <= {"a", "b", "sumOut", "carryOut"}, "Unexpected HalfAdder pins")
    require(("a" in b0) == bool(ll) and ("b" in b0) == bool(rl), "bit0 inputs mismatch")
    require(("sumOut" in b0) == bool(ll ^ rl) == bool(sl), "bit0 sumOut mismatch")
    c0 = ll & rl
    require(("carryOut" in b0) == bool(c0), "bit0 carryOut mismatch")

    b1 = set(named(roots["bit1"].get("elements", [])))
    require(b1 <= {"a", "b", "carryIn", "sumOut", "carryOut"}, "Unexpected FullAdder pins")
    require(("a" in b1) == bool(lh) and ("b" in b1) == bool(rh) and ("carryIn" in b1) == bool(c0),
            "bit1 inputs mismatch")
    require(("sumOut" in b1) == bool(lh ^ rh ^ c0) == bool(sh), "bit1 sumOut mismatch")
    require(("carryOut" in b1) == bool((lh & rh) | (c0 & (lh ^ rh))), "bit1 carryOut mismatch")

    left = ll + 2 * lh
    right = rl + 2 * rh
    result = sl + 2 * sh
    require(result == (left + right) % 4, "Two-bit modular addition mismatch")
    return left, right, result


# ---------------------------------------------------------------------------
# Workload Dispatcher
# ---------------------------------------------------------------------------

def check_idiomatic_study_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["idiomatic_case"]
    model = root / encoding["model"]

    if case == "jobshop-3x3-idiomatic":
        js = _load_mod("job-shop/generate.py", "_idiomatic_js_gen")
        rows = run(model, "opt", 1, False)
        require(len(rows) == 1, "Expected optimal 3x3 idiomatic schedule")
        ms, _ = decode_idiomatic_jobshop(rows[0], js.JOBS_3X3)
        require(ms == 11, f"Expected optimal makespan 11, got {ms}")
        # Negative check: makespan 10 must be UNSAT!
        neg = Path(temporary) / "jobshop-3x3-idiomatic-m10.cfr"
        neg.write_text(f'//# OPTIONS --import="{model.as_posix()}"\n[ Schedule.makespan <= 10 ]\n')
        require(not run(neg, "m10-unsat", 2, True), "3x3 idiomatic job-shop should be UNSAT at makespan <= 10")
        return

    if case == "jobshop-10x10-idiomatic":
        js = _load_mod("job-shop/generate.py", "_idiomatic_js_gen")
        rows = run(model, "m842", 1, False)
        require(len(rows) == 1, "Expected valid 10x10 idiomatic schedule at makespan 842")
        ms, _ = decode_idiomatic_jobshop(rows[0], js.JOBS_10X10_SAS)
        require(ms == 842, f"Expected makespan 842, got {ms}")
        return

    if case == "domino-4x4-matching":
        expected = domino_4x4_tilings()
        rows = run(model, "all", 40, True)
        got = {decode_domino_matching(r) for r in rows}
        require(len(rows) == 36 and got == expected,
                f"Expected exact 36 domino tilings, got {len(rows)} rows / {len(got)} unique")
        return

    if case == "domino-4x4-one":
        expected = domino_4x4_tilings()
        rows = run(model, "all", 40, True)
        got = {decode_domino_one(r) for r in rows}
        require(len(rows) == 36 and got == expected,
                f"Expected exact 36 domino tilings, got {len(rows)} rows / {len(got)} unique")
        return

    if case == "vm-packing-hosted":
        data = json.loads((root / "vm-packing/instance.json").read_text())
        servers_spec, vms_spec = data["servers"], data["vms"]
        feasible = feasible_vm_selections(tuple(map(tuple, servers_spec)), tuple(map(tuple, vms_spec)))
        min_servers = min(map(len, feasible))
        rows = run(model, "opt", 1, False)
        require(len(rows) == 1, "Expected optimal hosted VM placement")
        picked = decode_vm_hosted(rows[0], servers_spec, vms_spec)
        require(len(picked) == min_servers and picked in feasible,
                f"Expected minimum {min_servers} servers, got {picked}")
        return

    if case == "backup-hosted":
        data = json.loads((root / "backup/instance.json").read_text())
        storages_spec, files_spec = data["storages"], data["files"]
        opt_sets = minimum_backup_selections(storages_spec, files_spec, data["required_storage"])
        min_disks = len(next(iter(opt_sets)))
        rows = run(model, "opt", 1, False)
        require(len(rows) == 1, "Expected optimal hosted backup placement")
        picked = decode_backup_hosted(rows[0], storages_spec, files_spec)
        require(len(picked) == min_disks and picked in opt_sets,
                f"Expected minimum {min_disks} disks, got {picked}")
        return

    if case == "golf-5-4-5-idiomatic":
        rows = run(model, "witness", 1, False)
        require(len(rows) == 1, "Expected valid 5-4-5 idiomatic golfer schedule")
        decode_golf_545_idiomatic(rows[0])
        return

    if case == "golf-5-4-5-inverse":
        rows = run(model, "witness", 1, False)
        require(len(rows) == 1, "Expected valid 5-4-5 inverse golfer schedule")
        decode_golf_545_inverse(rows[0])
        return

    if case == "pkg-fm-xor":
        pdir = root / "package-manager"
        rows = run(pdir / "fm-xor-p1-p7.cfr", "p1-p7", 10, True)
        got = {tuple(sorted(decode_pkg_fm_xor(r).items())) for r in rows}
        expected = {
            tuple(sorted({"libA": "v2", "libB": b, "libC": "v10", "libD": None,
                          "programA": "v1", "programB": "v7"}.items()))
            for b in ("v4", "v5")
        }
        require(len(rows) == 2 and got == expected, f"Expected exact 2 pure-FM installs, got {got}")
        require(not run(pdir / "fm-xor-p8-alone-unsat.cfr", "p8-unsat", 2, True),
                "programB.v8 alone must be UNSAT in pure feature model")
        return

    if case == "adder-modular-gates":
        rows = run(model, "all", 20, True)
        got = {decode_modular_adder(r) for r in rows}
        expected = two_bit_additions()
        require(len(rows) == 16 and got == expected,
                f"Expected exact 16 modular two-bit adder rows, got {len(rows)}")
        return

    raise ValueError(f"Unknown idiomatic_case: {case}")
