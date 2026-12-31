"""Generate Clafer models for SSBE §3.12.black-box (Eric Solomon's Black Box ray-tracing puzzle)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Directions: 0=north (-1,0), 1=east (0,1), 2=south (1,0), 3=west (0,-1)
DIRS = [(-1, 0), (0, 1), (1, 0), (0, -1)]
DIR_NAMES = ["north", "east", "south", "west"]


def trace_ray(n: int, atoms: set[tuple[int, int]], side: str, idx: int) -> tuple[str, int]:
    """Exact Eric Solomon Black Box ray tracer on an n x n board.

    Returns ('H', -1) for Hit, ('R', -1) for Reflection (including returning to entry port),
    or (exit_side, exit_idx) for emergence at a distinct perimeter port.
    """
    if side == "T":
        r, c, d = -1, idx, 2  # south
    elif side == "B":
        r, c, d = n, idx, 0   # north
    elif side == "L":
        r, c, d = idx, -1, 1  # east
    elif side == "R":
        r, c, d = idx, n, 3   # west
    else:
        raise ValueError(side)

    def has(rr: int, cc: int) -> bool:
        return (rr, cc) in atoms

    dr, dc = DIRS[d]
    dlr, dlc = DIRS[(d - 1) % 4]
    drr, drc = DIRS[(d + 1) % 4]
    nr, nc = r + dr, c + dc
    if has(nr, nc):
        return ("H", -1)
    if has(nr + dlr, nc + dlc) or has(nr + drr, nc + drc):
        return ("R", -1)
    r, c = nr, nc

    for _ in range(4 * n * n + 4):
        dr, dc = DIRS[d]
        dlr, dlc = DIRS[(d - 1) % 4]
        drr, drc = DIRS[(d + 1) % 4]
        fr, fc = r + dr, c + dc
        if not (0 <= fr < n and 0 <= fc < n):
            if fr < 0:
                ex = ("T", fc)
            elif fr >= n:
                ex = ("B", fc)
            elif fc < 0:
                ex = ("L", fr)
            else:
                ex = ("R", fr)
            return ("R", -1) if ex == (side, idx) else ex
        if has(fr, fc):
            return ("H", -1)
        fl = has(fr + dlr, fc + dlc)
        frg = has(fr + drr, fc + drc)
        if fl and frg:
            d = (d + 2) % 4
        elif fl:
            d = (d + 1) % 4
        elif frg:
            d = (d - 1) % 4
        else:
            r, c = fr, fc
    raise RuntimeError("Ray loop exceeded bound")


def _all_ports(n: int) -> list[tuple[str, int]]:
    return [(s, i) for s in ("T", "B", "L", "R") for i in range(n)]


def _exit_spec(n: int, side: str, idx: int) -> tuple[int, int, int]:
    """Return (r, c, dir_idx) of the last interior cell & outward direction exiting through (side, idx)."""
    if side == "T":
        return (0, idx, 0)      # moving north from row 0
    if side == "B":
        return (n - 1, idx, 2)  # moving south from row n-1
    if side == "L":
        return (idx, 0, 3)      # moving west from col 0
    if side == "R":
        return (idx, n - 1, 1)  # moving east from col n-1
    raise ValueError(side)


def _ray_encoding_4x4(atoms_target: set[tuple[int, int]], max_steps: int = 6) -> str:
    """Factored pure-Boolean Clafer model for 4x4 Black Box inverse atom reconstruction.

    Each ray step uses factored xor groups (st, row, col, dir) — keeping total slots compact (~2k)
    while faithfully tracing entry hit, edge reflection, 90-degree deflection, U-turn, and exit.
    """
    n = 4
    ports = _all_ports(n)
    obs = {p: trace_ray(n, atoms_target, p[0], p[1]) for p in ports}

    lines = [
        "//# OPTIONS --minint=0 --maxint=16",
        "// SSBE 3.12.black-box: exact 4x4 Black Box inverse reconstruction from all 16 perimeter rays.",
        f"// Target atoms: {sorted(atoms_target)} (exercises Hit, Edge Reflection, 90-deg Deflection, U-turn, Pass-through).",
        "opt Board",
    ]
    for r in range(n):
        for c in range(n):
            lines.append(f"  a_{r}_{c}")
    atom_sum = " + ".join(f"(#a_{r}_{c})" for r in range(n) for c in range(n))
    lines.append(f"  [ {atom_sum} = {len(atoms_target)} ]")

    seen_exits: set[tuple[str, int]] = set()
    traced_ports = []
    for p in ports:
        if p in seen_exits:
            continue
        traced_ports.append(p)
        out = obs[p]
        if out[1] >= 0:
            seen_exits.add(out)

    def atom_expr(rr: int, cc: int) -> str:
        return f"Board.a_{rr}_{cc}" if (0 <= rr < n and 0 <= cc < n) else "0 = 1"

    def neg_atom_expr(rr: int, cc: int) -> str:
        return f"!Board.a_{rr}_{cc}" if (0 <= rr < n and 0 <= cc < n) else "0 = 0"

    for side, idx in traced_ports:
        out_side, out_idx = obs[(side, idx)]
        if side == "T":
            er, ec, ed = 0, idx, 2
        elif side == "B":
            er, ec, ed = n - 1, idx, 0
        elif side == "L":
            er, ec, ed = idx, 0, 1
        else:
            er, ec, ed = idx, n - 1, 3

        dlr, dlc = DIRS[(ed - 1) % 4]
        drr, drc = DIRS[(ed + 1) % 4]
        e_hit = atom_expr(er, ec)
        e_refl = f"({neg_atom_expr(er, ec)} && ({atom_expr(er+dlr, ec+dlc)} || {atom_expr(er+drr, ec+drc)}))"
        e_enter = f"({neg_atom_expr(er, ec)} && {neg_atom_expr(er+dlr, ec+dlc)} && {neg_atom_expr(er+drr, ec+drc)})"

        rname = f"ray_{side}{idx}"
        lines.append(f"// Ray {side}{idx} -> {out_side}{'' if out_idx < 0 else out_idx}")
        lines.append(f"{rname}")
        for t in range(max_steps + 1):
            lines.append(f"  s{t}")
            lines.append("    xor st\n      moving\n      hit\n      refl\n      exited")
            lines.append("    xor row\n      r0\n      r1\n      r2\n      r3")
            lines.append("    xor col\n      c0\n      c1\n      c2\n      c3")
            lines.append("    xor dir\n      north\n      east\n      south\n      west")

        # Initial state s0
        lines.append(f"  [ ({e_hit}) <=> s0.st.hit ]")
        lines.append(f"  [ ({e_refl}) <=> s0.st.refl ]")
        lines.append(f"  [ ({e_enter}) <=> s0.st.moving ]")
        lines.append("  [ !s0.st.exited ]")
        lines.append(f"  [ s0.row.r{er} && s0.col.c{ec} && s0.dir.{DIR_NAMES[ed]} ]")

        # Transitions s{t} -> s{t+1}
        for t in range(max_steps):
            st_cur, st_nxt = f"s{t}", f"s{t+1}"
            # Terminal states stay unchanged (keeping row/col/dir for exited)
            lines.append(f"  [ {st_cur}.st.hit => ({st_nxt}.st.hit && {st_nxt}.row.r0 && {st_nxt}.col.c0 && {st_nxt}.dir.north) ]")
            lines.append(f"  [ {st_cur}.st.refl => ({st_nxt}.st.refl && {st_nxt}.row.r0 && {st_nxt}.col.c0 && {st_nxt}.dir.north) ]")
            for r in range(n):
                for c in range(n):
                    for d, dname in enumerate(DIR_NAMES):
                        # Preserve exited port coordinate (r, c, d)
                        if (r == 0 and d == 0) or (r == n - 1 and d == 2) or (c == 0 and d == 3) or (c == n - 1 and d == 1):
                            lines.append(
                                f"  [ ({st_cur}.st.exited && {st_cur}.row.r{r} && {st_cur}.col.c{c} && {st_cur}.dir.{dname}) => "
                                f"({st_nxt}.st.exited && {st_nxt}.row.r{r} && {st_nxt}.col.c{c} && {st_nxt}.dir.{dname}) ]"
                            )
                        dr, dc = DIRS[d]
                        dlr, dlc = DIRS[(d - 1) % 4]
                        drr, drc = DIRS[(d + 1) % 4]
                        fr, fc = r + dr, c + dc
                        src = f"({st_cur}.st.moving && {st_cur}.row.r{r} && {st_cur}.col.c{c} && {st_cur}.dir.{dname})"
                        if not (0 <= fr < n and 0 <= fc < n):
                            if fr < 0:
                                ex = ("T", fc)
                            elif fr >= n:
                                ex = ("B", fc)
                            elif fc < 0:
                                ex = ("L", fr)
                            else:
                                ex = ("R", fr)
                            if ex == (side, idx):
                                lines.append(f"  [ {src} => ({st_nxt}.st.refl && {st_nxt}.row.r0 && {st_nxt}.col.c0 && {st_nxt}.dir.north) ]")
                            else:
                                lines.append(
                                    f"  [ {src} => ({st_nxt}.st.exited && {st_nxt}.row.r{r} && {st_nxt}.col.c{c} && {st_nxt}.dir.{dname}) ]"
                                )
                        else:
                            fa = atom_expr(fr, fc)
                            nfa = neg_atom_expr(fr, fc)
                            fl = atom_expr(fr + dlr, fc + dlc)
                            nfl = neg_atom_expr(fr + dlr, fc + dlc)
                            frg = atom_expr(fr + drr, fc + drc)
                            nfrg = neg_atom_expr(fr + drr, fc + drc)
                            lines.append(
                                f"  [ ({src} && {fa}) => ({st_nxt}.st.hit && {st_nxt}.row.r0 && {st_nxt}.col.c0 && {st_nxt}.dir.north) ]"
                            )
                            has_fl = 0 <= fr + dlr < n and 0 <= fc + dlc < n
                            has_fr = 0 <= fr + drr < n and 0 <= fc + drc < n
                            if has_fl and has_fr:
                                lines.append(
                                    f"  [ ({src} && {nfa} && {fl} && {frg}) => ({st_nxt}.st.moving && {st_nxt}.row.r{r} && {st_nxt}.col.c{c} && {st_nxt}.dir.{DIR_NAMES[(d+2)%4]}) ]"
                                )
                            if has_fl:
                                lines.append(
                                    f"  [ ({src} && {nfa} && {fl} && {nfrg}) => ({st_nxt}.st.moving && {st_nxt}.row.r{r} && {st_nxt}.col.c{c} && {st_nxt}.dir.{DIR_NAMES[(d+1)%4]}) ]"
                                )
                            if has_fr:
                                lines.append(
                                    f"  [ ({src} && {nfa} && {nfl} && {frg}) => ({st_nxt}.st.moving && {st_nxt}.row.r{r} && {st_nxt}.col.c{c} && {st_nxt}.dir.{DIR_NAMES[(d-1)%4]}) ]"
                                )
                            lines.append(
                                f"  [ ({src} && {nfa} && {nfl} && {nfrg}) => ({st_nxt}.st.moving && {st_nxt}.row.r{fr} && {st_nxt}.col.c{fc} && {st_nxt}.dir.{dname}) ]"
                            )

        # Final observed outcome at s{max_steps}
        fin = f"s{max_steps}"
        if out_side == "H" and out_idx < 0:
            lines.append(f"  [ {fin}.st.hit ]")
        elif out_side == "R" and out_idx < 0:
            lines.append(f"  [ {fin}.st.refl ]")
        else:
            ex_r, ex_c, ex_d = _exit_spec(n, out_side, out_idx)
            lines.append(f"  [ {fin}.st.exited && {fin}.row.r{ex_r} && {fin}.col.c{ex_c} && {fin}.dir.{DIR_NAMES[ex_d]} ]")

    return "\n".join(lines) + "\n"


def _temporal_8x8_ray_model() -> str:
    """Classic 8x8 Eric Solomon Black Box temporal Clafer ray-tracing physics model."""
    atoms = {(1, 2), (1, 4), (4, 5), (6, 1)}
    lines = [
        "//# OPTIONS --minint=-1 --maxint=8",
        "// SSBE 3.12.black-box: classic 8x8 Eric Solomon Black Box ray-tracing physics in temporal Clafer.",
        f"// Fixed 4-atom board: {sorted(atoms)}.",
        "abstract final Atom",
        "  final r -> integer",
        "  final c -> integer",
    ]
    for i, (ar, ac) in enumerate(sorted(atoms)):
        lines.append(f"a{i} : Atom")
        lines.append(f"  [ r = {ar} && c = {ac} ]")

    def has_atom_expr(rexp: str, cexp: str) -> str:
        return " || ".join(f"({rexp} = {ar} && {cexp} = {ac})" for ar, ac in sorted(atoms))

    lines.extend([
        "Ray",
        "  r -> integer",
        "  c -> integer",
        "  [ r >= 0 && r <= 7 && c >= 0 && c <= 7 ]",
        "  xor mode",
        "    moving",
        "    hit",
        "    exited",
        "  xor dir",
        "    north",
        "    east",
        "    south",
        "    west",
        "  // Terminal modes self-loop",
        "  [ mode.hit => X (mode.hit && r = 0 && c = 0 && dir.north) ]",
        "  [ mode.exited => X (mode.exited && r = 0 && c = 0 && dir.north) ]",
    ])
    dir_specs = [
        ("north", -1, 0,  0, -1,  0,  1, "west",  "east",  "south"),
        ("east",   0, 1, -1,  0,  1,  0, "north", "south", "west"),
        ("south",  1, 0,  0,  1,  0, -1, "east",  "west",  "north"),
        ("west",   0,-1,  1,  0, -1,  0, "south", "north", "east"),
    ]
    for dname, dr, dc, dlr, dlc, drr, drc, dleft, dright, drev in dir_specs:
        fr, fc = f"(cr + ({dr}))", f"(cc + ({dc}))"
        flr, flc = f"(cr + ({dr + dlr}))", f"(cc + ({dc + dlc}))"
        frr, frc = f"(cr + ({dr + drr}))", f"(cc + ({dc + drc}))"
        out_of_bounds = f"({fr} < 0 || {fr} > 7 || {fc} < 0 || {fc} > 7)"
        f_atom = f"({has_atom_expr(fr, fc)})"
        fl_atom = f"({has_atom_expr(flr, flc)})"
        fr_atom = f"({has_atom_expr(frr, frc)})"
        lines.append(f"  // Moving {dname}")
        lines.append(
            f"  [ (mode.moving && dir.{dname}) => (let cr = r.dref in let cc = c.dref in ("
            f"({out_of_bounds} => X (mode.exited && r = 0 && c = 0 && dir.north)) && "
            f"((!{out_of_bounds} && {f_atom}) => X (mode.hit && r = 0 && c = 0 && dir.north)) && "
            f"((!{out_of_bounds} && !{f_atom} && {fl_atom} && {fr_atom}) => X (mode.moving && r = cr && c = cc && dir.{drev})) && "
            f"((!{out_of_bounds} && !{f_atom} && {fl_atom} && !{fr_atom}) => X (mode.moving && r = cr && c = cc && dir.{dright})) && "
            f"((!{out_of_bounds} && !{f_atom} && !{fl_atom} && {fr_atom}) => X (mode.moving && r = cr && c = cc && dir.{dleft})) && "
            f"((!{out_of_bounds} && !{f_atom} && !{fl_atom} && !{fr_atom}) => X (mode.moving && r = {fr} && c = {fc} && dir.{dname}))"
            f")) ]"
        )
    return "\n".join(lines) + "\n"


def models() -> dict[str, str]:
    target = {(1, 1), (1, 3)}
    return {
        "black-box-4x4.cfr": _ray_encoding_4x4(target, max_steps=6),
        "black-box-8x8-temporal-base.cfr": _temporal_8x8_ray_model(),
        "black-box-8x8-uturn.cfr": (
            "//# OPTIONS --import=black-box-8x8-temporal-base.cfr\n"
            "[ initially (Ray.mode.moving && Ray.r = 0 && Ray.c = 3 && Ray.dir.south) ]\n"
            "[ initially (X (Ray.mode.moving && Ray.r = 0 && Ray.c = 3 && Ray.dir.north)) ]\n"
            "[ initially (X (X Ray.mode.exited)) ]\n"
        ),
        "black-box-8x8-hit.cfr": (
            "//# OPTIONS --import=black-box-8x8-temporal-base.cfr\n"
            "[ initially (Ray.mode.moving && Ray.r = 1 && Ray.c = 0 && Ray.dir.east) ]\n"
            "[ initially (X (X Ray.mode.hit)) ]\n"
        ),
        "black-box-8x8-deflect.cfr": (
            "//# OPTIONS --import=black-box-8x8-temporal-base.cfr\n"
            "[ initially (Ray.mode.moving && Ray.r = 3 && Ray.c = 7 && Ray.dir.west) ]\n"
            "[ initially (F Ray.mode.exited) ]\n"
        ),
    }


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 3 §3.12 Black Box Clafer files.")


if __name__ == "__main__":
    main()
