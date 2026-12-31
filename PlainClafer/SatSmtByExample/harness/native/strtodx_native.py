"""Check original strtodx.c parsing and first out-of-bounds powersOf10 read."""
import re
import subprocess
import tempfile
from pathlib import Path
from harness.common import require
from harness.problems.strtodx import FIXTURES, MARKERS, PRINTED, buffer, parse


def check(path):
    text = path.read_text()
    tex = path.with_name('strtodx_EN.tex').read_text()
    require('#define BUFSIZE 7' in text and 'klee_assume(buf[BUFSIZE-1]==0);' in text,
            'Original seven-byte NUL-terminated driver changed')
    require('static int maxExponent = 307;' in text, 'Original maxExponent changed')
    require('1e1, 1e2, 1e4, 1e8, 1e16, 1e32, //1e64, 1e128, 1e256,' in text,
            'Original truncated powersOf10 table changed')
    require("b'.0f-79\\x00'" in tex, 'Published KLEE witness changed')

    # Strip klee include and main() (whose double-to-int return cast is outside
    # the table-read boundary), and guard powTab[i] before any OOB array read.
    require('dblExp *= powTab[i];' in text, 'Original powTab access line missing')
    head = text.split('#define BUFSIZE', 1)[0]
    head = re.sub(r'#include\s+"klee\.h"', '', head)
    guarded = head.replace(
        'dblExp *= powTab[i];',
        '{ if (powTab == powersOf10 && i >= 6) { last_invalid_read = i; if (endPtr) *endPtr = p; return 0.0; } dblExp *= powTab[i]; }',
        1,
    )
    require('last_invalid_read = i;' in guarded, 'Failed to guard powTab[i]')

    # Build a comprehensive corpus: all fixtures, all 308 magnitudes 0..307,
    # all 10 exponent markers, sign/dot/whitespace/high-byte edge cases.
    cases = list(FIXTURES.values())
    for m in range(308):
        cases.append(buffer(f'1e{m}'.encode()))
    for ch in MARKERS:
        cases.append(buffer(bytes((49, ch, 54, 52))))
        cases.append(buffer(bytes((49, ch, 45, 54, 52))))
    for extra in (
        b'\0\0\0\0\0\0\0',
        b'      \0',
        b'-\0\0\0\0\0\0',
        b'+.\0\0\0\0\0',
        b'.\0\0\0\0\0\0',
        b'.12345\0',
        b'1e\0\0\0\0\0',
        b'1e-\0\0\0\0',
        b'1e+0\0\0\0',
        b'.123e3\0',
        b'.123e67',
        b'1e0064\0',
        b'1e0308\0',
        bytes((255, 49, 101, 54, 52, 0, 0)),
        bytes((49, 101, 54, 52, 128, 255, 0)),
    ):
        if len(extra) == 7 and extra[-1] == 0:
            cases.append(extra)
    # Deduplicate preserving order.
    seen = set()
    unique_cases = []
    for raw in cases:
        if raw not in seen:
            seen.add(raw)
            unique_cases.append(raw)

    arr_init = ',\n'.join('  {' + ','.join(str(b) for b in raw) + '}' for raw in unique_cases)
    harness = f'''
#include <stdio.h>
static int last_invalid_read = -1;
{guarded}
int main(void) {{
    static const unsigned char cases[][7] = {{
{arr_init}
    }};
    size_t count = sizeof(cases) / sizeof(cases[0]);
    for (size_t k = 0; k < count; ++k) {{
        char buf[7];
        for (int j = 0; j < 7; ++j) buf[j] = (char)cases[k][j];
        char *end = NULL;
        last_invalid_read = -1;
        (void)strtodx(buf, &end, 10);
        printf("%zu %td %d\\n", k, end - buf, last_invalid_read);
    }}
    return 0;
}}
'''
    with tempfile.TemporaryDirectory(prefix='clafer-strtodx-native-') as temporary:
        src = Path(temporary) / 'check.c'
        exe = Path(temporary) / 'check'
        src.write_text(harness)
        subprocess.run(['cc', '-std=c99', '-O1', '-Wall', '-Wextra', '-Wno-unused-variable',
                        str(src), '-o', str(exe)], check=True, capture_output=True, text=True)
        out = subprocess.run([str(exe)], check=True, capture_output=True, text=True).stdout
    lines = out.strip().splitlines()
    require(len(lines) == len(unique_cases), 'Native C harness output count differs')
    fault_counts = {6: 0, 7: 0, 8: 0, None: 0}
    for line, raw in zip(lines, unique_cases):
        idx_s, end_s, inv_s = line.split()
        expected = parse(raw)
        c_end = int(end_s)
        c_inv = None if int(inv_s) < 0 else int(inv_s)
        require(c_end == expected['endPosition'],
                f'endPosition mismatch for {raw!r}: C={c_end}, oracle={expected["endPosition"]}')
        require(c_inv == expected['invalidRead'],
                f'invalidRead mismatch for {raw!r}: C={c_inv}, oracle={expected["invalidRead"]}')
        fault_counts[c_inv] += 1
    require(parse(PRINTED)['invalidRead'] == 6 and parse(PRINTED)['magnitude'] == 80,
            'Published witness classification changed')
    return {
        'case': 'strtodx',
        'status': 'passed',
        'checked_inputs': len(unique_cases),
        'fault_counts': {str(k): v for k, v in fault_counts.items()},
        'adaptation': (
            'Compiled unchanged strtodx() parsing and exponent logic with cc, guarding '
            'powTab[i] at i>=6 to report the first out-of-bounds read before undefined '
            'access and omitting klee.h and main() double-to-int cast. No KLEE rerun claimed.'
        ),
    }
