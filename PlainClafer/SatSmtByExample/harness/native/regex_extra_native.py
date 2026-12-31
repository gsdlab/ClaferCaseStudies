"""Native C/Python replay for Chapter 6 (Regular Expressions) CBMC config parser and KLEE div-3."""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from harness.common import require
from harness.problems.regex_extra import RE_DIV3_FULL, RE_KLEE_ODD


def run_native_replay(native_root: Path) -> dict:
    cbmc_dir = native_root / "regexp/fun/files/CBMC"
    results: dict[str, dict] = {}

    # 1. Compile and replay config.c + naive() from 1.c..4.c on concrete counterexamples & valid strings
    with tempfile.TemporaryDirectory(prefix="regex-cbmc-native-") as td:
        td_p = Path(td)
        driver = """
#include <stdio.h>
#include "STAGE_FILE"

int run_tests(void) {
    const char *cases[] = {
        "a=0",
        "  y=",
        "\\tp=0",
        "j=9\\xb8",
        " \\tabc \\t = \\t 42 \\t ",
        " = 5",
        "x=1y"
    };
    for (int i = 0; i < 7; i++) {
        printf("%d %d %d\\n", i, naive((char*)cases[i]), fsm_main(cases[i]));
    }
    return 0;
}
"""
        for stg in (1, 2, 3, 4):
            src = (cbmc_dir / f"{stg}.c").read_text()
            # Rename main -> orig_main so our test harness can call naive() & fsm_main()
            patched = src.replace("int main()", "int orig_main()")
            (td_p / f"s{stg}.c").write_text(patched)
            (td_p / "config.c").write_text((cbmc_dir / "config.c").read_text())
            drv = td_p / f"drv{stg}.c"
            drv.write_text(driver.replace("STAGE_FILE", f"s{stg}.c") + "\nint main(void){return run_tests();}\n")
            exe = td_p / f"exe{stg}"
            subprocess.run(["cc", "-O2", "-I", str(td_p), str(drv), "-o", str(exe)], check=True)
            out = subprocess.check_output([str(exe)], text=True).strip().splitlines()
            pairs = [tuple(int(x) for x in l.split()[1:]) for l in out]
            # cases: 0:"a=0"(fsm=1), 1:"  y="(fsm=-1), 2:"\tp=0"(fsm=1), 3:"j=9\xb8"(fsm=-1), 4:valid(fsm=1), 5:" = 5"(fsm=-1), 6:"x=1y"(fsm=-1)
            if stg == 1:
                require(pairs[1] == (1, -1), f"Stage 1 must mis-accept '  y=': {pairs[1]}")
            elif stg == 2:
                require(pairs[1] == (-1, -1) and pairs[2] == (-1, 1), f"Stage 2 mismatch: {pairs}")
            elif stg == 3:
                require(pairs[2] == (1, 1) and pairs[3] == (1, -1), f"Stage 3 mismatch: {pairs}")
            elif stg == 4:
                require(all(nv == fm for nv, fm in pairs), f"Stage 4 must match fsm_main on all test cases: {pairs}")
            results[f"cbmc_stage{stg}"] = {"status": "ok", "pairs": pairs}

    # 2. Verify KLEE 1.c.part / 2.c.part div-3 regex discrepancy
    odd_end0 = [f"{v:09b}" for v in range(512) if RE_KLEE_ODD.match(f"{v:09b}") and f"{v:09b}".endswith("0")]
    full_end0 = [f"{v:09b}" for v in range(1, 512) if RE_DIV3_FULL.match(f"{v:09b}") and f"{v:09b}".endswith("0")]
    require(odd_end0 == [], "Source ^(1(01*0)*1)*$ must have 0 matches ending in '0'")
    require(len(full_end0) > 0 and "111001110" in full_end0 and 0b111001110 == 462, "Full div3 regex must match even multiples of 3")
    require(bool(RE_KLEE_ODD.match("111010001")) and 0b111010001 == 465, "2.c.part witness 465 mismatch")
    results["klee_div3_discrepancy"] = {"status": "ok", "odd_end0": 0, "full_positive_end0": len(full_end0)}
    return results


if __name__ == "__main__":
    import json
    import os
    import sys
    raw = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SAT_SMT_SOURCES")
    if not raw:
        raise SystemExit("Usage: python3 regex_extra_native.py /path/to/current_tree (or set SAT_SMT_SOURCES)")
    print(json.dumps(run_native_replay(Path(raw)), indent=2))
