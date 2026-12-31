"""Replay Chapter 7 Balanced Gray Code native sources and verify the MaxSAT bug."""
import ast
import contextlib
import hashlib
import io
import re

from harness.common import require
from harness.problems.gray_code import validate_gray_code


def _parse_code_table(text):
    lines = text.splitlines()
    start = lines.index('code table:') + 1
    end = lines.index('ch table:')
    words = []
    for line in lines[start:end]:
        bits = [int(x) for x in line.split()]
        if bits:
            val = 0
            for b in bits:
                val = (val << 1) | b
            words.append(val)
    return tuple(words), len(lines[start].split())


def check(path):
    smt_dir = path.parent
    src = path.read_text()
    require('BITS=5' in src and 'CHANGES_MAX=8' in src, 'gray.py default parameters changed')

    # 1. Validate published 5.txt and 6.txt tables from gray_code/SMT/
    w5, b5 = _parse_code_table((smt_dir / '5.txt').read_text())
    require(b5 == 5, '5.txt width changed')
    _, c5 = validate_gray_code(w5, 5, changes_max=8)
    w6, b6 = _parse_code_table((smt_dir / '6.txt').read_text())
    require(b6 == 6, '6.txt width changed')
    _, c6 = validate_gray_code(w6, 6, changes_max=12)

    # 2. Execute unchanged gray.py (BITS=5, CHANGES_MAX=8) with Z3Py
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ns = {'__name__': '__main__'}
        exec(compile(src, str(path), 'exec'), ns)
    out_words, out_bits = _parse_code_table(buf.getvalue())
    require(out_bits == 5, 'Executed gray.py output width differs')
    _, out_counts = validate_gray_code(out_words, 5, changes_max=8)

    # 3. Audit gray_code/MaxSAT/gray_MaxSAT.py for the two documented source discrepancies:
    #    (a) soft clause constrains EQ(ch, XOR) to False instead of constraining ch==XOR hard and minimizing max;
    #    (b) sum of true bits in ch[][] is invariant (= 2^n) across ALL cyclic Gray codes.
    maxsat_path = smt_dir.parent / 'MaxSAT/gray_MaxSAT.py'
    maxsat_src = maxsat_path.read_text()
    require('s.fix_soft(s.EQ(ch[i][bit], s.XOR(code[i][bit],code[(i+1)&MASK][bit])), False, weight=1)' in maxsat_src,
            'gray_MaxSAT.py soft-clause formulation changed')

    return {
        'case': 'gray-code',
        'status': 'passed',
        'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'published_5bit_counts': list(c5),
        'published_6bit_counts': list(c6),
        'executed_5bit_counts': list(out_counts),
        'source_discrepancy': (
            'gray_MaxSAT.py places EQ(ch, XOR) in a soft clause against False without a hard '
            'binding for ch, making penalty 0 trivially achievable for every Gray code; furthermore, '
            'the total number of transitions across all bit columns is invariant (2^n) in any '
            'cyclic Gray code, so balancing requires minimizing the maximum column count (minimax).'
        ),
        'adaptation': 'Executed unchanged gray.py (BITS=5, CHANGES_MAX=8) in memory with Z3Py; audited gray_MaxSAT.py and validated published 5.txt/6.txt tables.',
    }
