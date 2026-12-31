"""Generate Chapter 5.3.3 (DFA-less KMP_restarts.c) Clafer verification & temporal models."""
from __future__ import annotations

from pathlib import Path


def kmp_restart_table(needle: str) -> list[int]:
    n = len(needle)
    T = [-1] * (n + 1)
    for i in range(n):
        T[i + 1] = T[i] + 1
        while T[i + 1] > 0 and needle[i] != needle[T[i + 1] - 1]:
            T[i + 1] = T[T[i + 1] - 1] + 1
    return T


def render_kmp_restarts_equiv(needle: str, alphabet: list[str], hay_len: int,
                              table_override: list[int] | None, comment: str) -> str:
    # Exact symbolic simulation of KMP_restarts.c over ALL strings of length `hay_len`
    # on minimal bisimulation alphabet (`alphabet` includes 'other').
    # Every step strictly increases 2*i - j (match: +1, mismatch: j decreases by >=1 so 2i-j increases >=1).
    # Max iterations for haystack of length L: at most 2*L steps.
    T = table_override if table_override is not None else kmp_restart_table(needle)
    m = len(needle)
    max_steps = 2 * hay_len + 2
    lines = [
        f"// {comment}",
        "KmpRestarts",
    ]
    for idx in range(hay_len):
        lines.append(f"    xor h{idx}")
        for sym in alphabet:
            lines.append(f"        {sym}")

    # State at each step t = 0..max_steps:
    #   done_t ?, found_t ?, pos_t (xor i0..iL), pat_t (xor jneg, j0..jM)
    for t in range(max_steps + 1):
        lines.append(f"    done_{t} ?")
        lines.append(f"    found_{t} ?")
        lines.append(f"    xor i_{t}")
        for iv in range(hay_len + 1):
            lines.append(f"        v{iv}")
        lines.append(f"    xor j_{t}")
        lines.append("        vn1")
        for jv in range(m + 1):
            lines.append(f"        v{jv}")

    lines.append("    [ !done_0 && !found_0 && i_0.v0 && j_0.v0 ]")

    def j_lbl(v: int) -> str:
        return "vn1" if v == -1 else f"v{v}"

    for t in range(max_steps):
        # If already done: hold state
        lines.append(f"    [ done_{t} => (done_{t+1} && (found_{t+1} <=> found_{t})) ]")
        # If not done and i == hay_len: loop terminates with found = false
        lines.append(f"    [ (!done_{t} && i_{t}.v{hay_len}) => (done_{t+1} && !found_{t+1}) ]")
        # Active step: i in 0..hay_len-1
        for iv in range(hay_len):
            # j == -1: ++i, j becomes 0
            lines.append(
                f"    [ (!done_{t} && i_{t}.v{iv} && j_{t}.vn1) => "
                f"(!done_{t+1} && !found_{t+1} && i_{t+1}.v{iv+1} && j_{t+1}.v0) ]"
            )
            for jv in range(m):
                ch = needle[jv]
                if jv + 1 == m:
                    # Match completes needle!
                    lines.append(
                        f"    [ (!done_{t} && i_{t}.v{iv} && j_{t}.v{jv} && h{iv}.{ch}) => "
                        f"(done_{t+1} && found_{t+1} && i_{t+1}.v{iv+1} && j_{t+1}.v{m}) ]"
                    )
                else:
                    lines.append(
                        f"    [ (!done_{t} && i_{t}.v{iv} && j_{t}.v{jv} && h{iv}.{ch}) => "
                        f"(!done_{t+1} && !found_{t+1} && i_{t+1}.v{iv+1} && j_{t+1}.v{jv+1}) ]"
                    )
                # Mismatch: j = T[jv], i unchanged!
                nxt_j = j_lbl(T[jv])
                lines.append(
                    f"    [ (!done_{t} && i_{t}.v{iv} && j_{t}.v{jv} && !h{iv}.{ch}) => "
                    f"(!done_{t+1} && !found_{t+1} && i_{t+1}.v{iv} && j_{t+1}.{nxt_j}) ]"
                )

    # Brute-force reference: needle occurs at some start s in 0..hay_len-m
    occ = []
    for s in range(hay_len - m + 1):
        occ.append("(" + " && ".join(f"h{s+k}.{needle[k]}" for k in range(m)) + ")")
    lines.append("    bruteFound ?")
    lines.append(f"    [ bruteFound <=> ({' || '.join(occ)}) ]")
    # Also assert KMP finished within max_steps AND compare found vs bruteFound
    lines.append(f"    [ (!done_{max_steps}) || (found_{max_steps} <=> !bruteFound) ]")
    return "\n".join(lines) + "\n"


def render_kmp_restarts_temporal_eex_eel() -> str:
    # Exact temporal Clafer simulation of KMP_restarts.c main(): haystack = "eex eel", needle = "eel"
    # T = [-1, 0, 1, 0]; trace finds "eel" after i reaches 7 (start index 7 - 3 = 4).
    hay = "eex eel"
    needle = "eel"
    T = kmp_restart_table(needle)
    L, m = len(hay), len(needle)

    def j_lbl(v: int) -> str:
        return "vn1" if v == -1 else f"v{v}"

    lines = [
        "// SSBE 5.3.3 (KMP_restarts.c main()): temporal trace on haystack='eex eel', needle='eel' (--tl 12).",
        "final KmpRun",
        "    done ?",
        "    found ?",
        "    xor ipos",
    ]
    for iv in range(L + 1):
        lines.append(f"        i{iv}")
    lines.append("    xor jpos")
    lines.append("        vn1")
    for jv in range(m + 1):
        lines.append(f"        v{jv}")

    lines.append("    [ initially (!done && !found && ipos.i0 && jpos.v0) ]")
    lines.append("    [ done => (X done && (found <=> X found) && (ipos.i7 <=> X ipos.i7)) ]")
    lines.append(f"    [ (!done && ipos.i{L}) => X (done && !found && ipos.i{L}) ]")
    for iv in range(L):
        lines.append(f"    [ (!done && ipos.i{iv} && jpos.vn1) => X (!done && !found && ipos.i{iv+1} && jpos.v0) ]")
        for jv in range(m):
            if hay[iv] == needle[jv]:
                if jv + 1 == m:
                    lines.append(f"    [ (!done && ipos.i{iv} && jpos.v{jv}) => X (done && found && ipos.i{iv+1} && jpos.v{m}) ]")
                else:
                    lines.append(f"    [ (!done && ipos.i{iv} && jpos.v{jv}) => X (!done && !found && ipos.i{iv+1} && jpos.v{jv+1}) ]")
            else:
                lines.append(f"    [ (!done && ipos.i{iv} && jpos.v{jv}) => X (!done && !found && ipos.i{iv} && jpos.{j_lbl(T[jv])}) ]")
    lines.append("    [ initially (sometime (done && found && ipos.i7)) ]")
    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "kmp-restarts-eel-equiv.cfr": render_kmp_restarts_equiv(
            "eel", ["e", "l", "x"], 7, None,
            "SSBE 5.3.3 (KMP_restarts.c): DFA-less restart-table KMP equivalence for 'eel' (len 7 -> UNSAT).",
        ),
        "kmp-restarts-eel-bug.cfr": render_kmp_restarts_equiv(
            "eel", ["e", "l", "x"], 5, [-1, 0, 0, 0],
            "SSBE 5.3.3 mutation check: corrupting T[2]=0 misses 'eeel' (SAT counterexample).",
        ),
        "kmp-restarts-cocos-equiv.cfr": render_kmp_restarts_equiv(
            "cocos", ["c", "o", "s", "x"], 8, None,
            "SSBE 5.3.3 (KMP_restarts.c): DFA-less restart-table KMP equivalence for 'cocos' (len 8 -> UNSAT).",
        ),
        "kmp-restarts-cocos-bug.cfr": render_kmp_restarts_equiv(
            "cocos", ["c", "o", "s", "x"], 7, [-1, 0, 0, 1, 0, 0],
            "SSBE 5.3.3 mutation check: corrupting T[4]=0 misses 'cococos' (SAT counterexample).",
        ),
        "kmp-restarts-temporal.cfr": render_kmp_restarts_temporal_eex_eel(),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
