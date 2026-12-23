"""Independent oracle, strict decoder, and workload checker for Chapter 11 Social Golfer table cases."""
from __future__ import annotations

import json
from pathlib import Path

from harness.common import named, require


def verify_sgp_schedule(schedule: list[list[list[int]]], groups: int, players: int, weeks: int,
                        symmetry: bool) -> None:
    require(len(schedule) == weeks, f"Expected {weeks} weeks, got {len(schedule)}")
    size = groups * players
    expected_players = list(range(1, size + 1))
    seen_pairs: set[tuple[int, int]] = set()
    for w_idx, wk in enumerate(schedule):
        require(len(wk) == groups, f"Week {w_idx+1}: expected {groups} groups, got {len(wk)}")
        flat = [p for g in wk for p in g]
        require(sorted(flat) == expected_players, f"Week {w_idx+1}: not a partition of 1..{size}")
        for g_idx, g in enumerate(wk):
            require(len(g) == players, f"Week {w_idx+1} group {g_idx+1}: expected {players} players")
            if symmetry:
                require(g == sorted(g), f"Week {w_idx+1} group {g_idx+1}: symmetry seat order violated")
            for i in range(players):
                for j in range(i + 1, players):
                    pair = (min(g[i], g[j]), max(g[i], g[j]))
                    require(pair not in seen_pairs, f"Duplicate pair {pair} in week {w_idx+1}")
                    seen_pairs.add(pair)
        if symmetry:
            firsts = [g[0] for g in wk]
            require(firsts == sorted(firsts), f"Week {w_idx+1}: group first-seat order violated")
    if symmetry:
        w_keys = [wk[0][1] for wk in schedule]
        require(w_keys == sorted(w_keys), "Week ordering symmetry violated")


def decode_sgp_instance(inst: dict, groups: int, players: int, weeks: int, symmetry: bool) -> list[list[list[int]]]:
    roots = named(inst.get("elements", []))
    size = groups * players
    expected_roots = {f"p{i}" for i in range(1, size + 1)} | {f"w{i}" for i in range(1, weeks + 1)}
    require(set(roots) == expected_roots, "Golf population or week declarations changed")
    uid_to_rank: dict[str, int] = {}
    for idx in range(1, size + 1):
        pk = f"p{idx}"
        pnode = roots[pk]
        uid = pnode.get("uid")
        require(isinstance(uid, str) and bool(uid), f"Missing uid for {pk}")
        pe = named(pnode.get("elements", []))
        require(set(pe) == {"rank"} and pe["rank"].get("value") == idx, f"Bad rank for {pk}")
        uid_to_rank[uid] = idx
    require(len(uid_to_rank) == size, "Golfer identities repeated")
    week_uids = {roots[f"w{w}"].get("uid") for w in range(1, weeks + 1)}
    require(len(week_uids) == weeks and all(isinstance(u, str) and u for u in week_uids), "Week identities repeated")

    sched: list[list[list[int]]] = []
    group_uids: set[str] = set()
    for w in range(1, weeks + 1):
        wk_key = f"w{w}"
        we = named(roots[wk_key].get("elements", []))
        expected_we = {"index"} | {f"g{g}" for g in range(1, groups + 1)}
        require(set(we) == expected_we and we["index"].get("value") == w - 1, f"Bad structure/index in {wk_key}")
        wk_groups: list[list[int]] = []
        for g in range(1, groups + 1):
            gk = f"g{g}"
            node = we[gk]
            guid = node.get("uid")
            require(isinstance(guid, str) and guid not in group_uids, f"Golf group identity reused at {wk_key}.{gk}")
            group_uids.add(guid)
            elems = node.get("elements", [])
            seat_nodes = named([e for e in elems if e.get("ident") != "members"])
            require(set(seat_nodes) == {f"s{s}" for s in range(1, players + 1)},
                    f"Seat declarations changed at {wk_key}.{gk}")
            member_refs = [e.get("value") for e in elems if e.get("ident") == "members"]
            require(all(isinstance(r, str) and r in uid_to_rank for r in member_refs),
                    f"Invalid member reference at {wk_key}.{gk}")
            members = [uid_to_rank[r] for r in member_refs]
            seats: list[int] = []
            for s in range(1, players + 1):
                sk = f"s{s}"
                ref = seat_nodes[sk].get("value")
                require(isinstance(ref, str) and ref in uid_to_rank, f"Invalid golfer ref {ref} at {wk_key}.{gk}.{sk}")
                seats.append(uid_to_rank[ref])
            require(len(members) == len(set(members)) == players and sorted(members) == sorted(seats),
                    f"Golf membership does not match seats at {wk_key}.{gk}")
            wk_groups.append(seats)
        sched.append(wk_groups)
    verify_sgp_schedule(sched, groups, players, weeks, symmetry)
    return sched


def check_case(encoding: dict, root: Path, temporary, run) -> None:
    case = encoding["golfer_case"]
    mode = encoding.get("golfer_mode", "witness")
    sdir = root / "social-golfer"
    table = json.loads((sdir / "table_schedules.json").read_text())
    require(case in table, f"Unknown Social Golfer table case: {case}")
    info = table[case]
    G, P, W, sym = info["groups"], info["players"], info["weeks"], info["symmetry"]
    tdir = sdir / "table"

    if mode == "witness":
        expected = info["schedule"]
        require(expected is not None, f"Case {case} has no schedule for witness mode")
        sols = run(tdir / f"{case}-witness.cfr", f"{case}-w", 1, False)
        require(len(sols) == 1, f"Supplied schedule for {case} was rejected by Clafer!")
        got = decode_sgp_instance(sols[0], G, P, W, sym)
        require(got == expected, f"Decoded witness for {case} differs from supplied schedule")
    elif mode == "free":
        sols = run(tdir / f"{case}.cfr", f"{case}-free", 1, False)
        require(len(sols) == 1, f"Expected free synthesis schedule for {case}")
        decode_sgp_instance(sols[0], G, P, W, sym)
    else:
        raise AssertionError(f"Unknown golfer_mode: {mode}")
