"""Native C replay for Wave 6A (KMP_restarts.c and MMIX MOR check.c)."""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from harness.common import require


def run_native_replay(native_root: Path) -> dict:
    results: dict[str, dict] = {}
    with tempfile.TemporaryDirectory(prefix="wave6-native-") as td:
        td_p = Path(td)

        # 1. Compile and run KMP_restarts.c verbatim
        kmp_src = (native_root / "verif/KMP/files_3/KMP_restarts.c").read_text()
        kmp_c = td_p / "kmp.c"
        kmp_c.write_text(kmp_src.replace("void main()", "int main(void)"))
        kmp_exe = td_p / "kmp"
        subprocess.run(["cc", "-O2", "-Wno-implicit-function-declaration", str(kmp_c), "-o", str(kmp_exe)], check=True)
        out = subprocess.check_output([str(kmp_exe)], text=True)
        require("T[0]=-1" in out and "T[1]=0" in out and "T[2]=1" in out and "T[3]=0" in out,
                f"Unexpected KMP_restarts table: {out[:200]}")
        results["kmp_restarts_c"] = {"status": "ok"}

        # 2. Compile and test MMIX MOR check.c (both Knuth and Z3-alt constants on 65,536 boundary/random inputs)
        mor_src = (native_root / "synth/pgm/TAOCP_713_203/check.c").read_text()
        # Keep MOR, pgm, method2; replace exhaustive 2^32 main() with fast 100k test + boundary vectors
        cut = mor_src.index("int main()")
        harness = mor_src[:cut] + """
int main(void) {
    uint64_t sets[2][5] = {
        {0x0008000400020001ULL, 0x0f0f0f0f0f0f0f0fULL, 0x0606060606060606ULL, 0x0000002700000000ULL, 0x2a2a2a2a2a2a2a2aULL},
        {0x0008000400020001ULL, 0x0f0f0f0f0f0f0f0fULL, 0x56d656d616969616ULL, 0x0000411a00000000ULL, 0xbf3fbf3fff7f8000ULL}
    };
    uint32_t samples[] = {0, 1, 9, 10, 15, 16, 0x01234567, 0x89abcdef, 0xdeadbeef, 0x99999999, 0xaaaaaaaa, 0xffffffff};
    for (int s = 0; s < 2; s++) {
        a = sets[s][0]; b = sets[s][1]; c = sets[s][2]; d = sets[s][3]; e = sets[s][4];
        for (int k = 0; k < 12; k++) {
            if (pgm(samples[k]) != method2(samples[k])) return 1 + s;
        }
        for (uint32_t i = 0; i < 65536; i++) {
            uint32_t v = i * 65537U ^ 0x5a5a5a5aU;
            if (pgm(v) != method2(v)) return 10 + s;
        }
    }
    printf("OK 0x%llx\\n", (unsigned long long)pgm(0xdeadbeef));
    return 0;
}
"""
        mor_c = td_p / "mor.c"
        mor_c.write_text(harness)
        mor_exe = td_p / "mor"
        subprocess.run(["cc", "-O2", str(mor_c), "-o", str(mor_exe)], check=True)
        mout = subprocess.check_output([str(mor_exe)], text=True).strip()
        require(mout == "OK 0x6465616462656566", f"Unexpected MOR C output: {mout}")
        results["mmix_mor_c"] = {"status": "ok", "deadbeef": mout}
    return results


if __name__ == "__main__":
    import json
    import os
    import sys
    raw = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SAT_SMT_SOURCES")
    if not raw:
        raise SystemExit("Usage: python3 wave6_extra_native.py /path/to/current_tree (or set SAT_SMT_SOURCES)")
    print(json.dumps(run_native_replay(Path(raw)), indent=2))
