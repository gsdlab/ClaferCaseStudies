"""Replay Chapter 15 (Synthesis) native Z3Py sources without modifying their logic."""
import contextlib
import hashlib
import io
import os
import re
from unittest.mock import patch

from harness.common import require
from harness.problems.synthesis import (
    ashr22, eval_mult_program, havel_hakimi, simulate_dfa, utf8_expected_solutions, utf8_leading_len,
)


def check_logic(path):
    """Execute unchanged logic.py (default 2-input XOR from NAND) and audit nand.txt/andn.txt."""
    src = path.read_text()
    require('INPUTS=[0b1100, 0b1010]' in src and 'OUTPUTS=[0b0110]' in src and 'avail=[I_NAND]' in src,
            'logic.py default XOR-from-NAND problem changed')
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            exec(compile(src, str(path), 'exec'), {'__name__': '__main__'})
        except SystemExit as exc:
            require(exc.code in (0, None), f'logic.py exited with {exc.code}')
    out = buf.getvalue()
    require('4 instructions' in out and 'sat!' in out, 'logic.py failed to synthesize 4-NAND XOR')
    # Also audit TAOCP 7.1.1 nand.txt & andn.txt optimal gate counts
    taocp_dir = path.parents[1] / 'TAOCP_711_4_and_5'
    nand_txt = (taocp_dir / 'nand.txt').read_text()
    andn_txt = (taocp_dir / 'andn.txt').read_text()
    require('5 instructions for OUTPUTS TT (Knuth\'s representation)= 1001' in nand_txt, 'nand.txt XNOR count changed')
    require('2 instructions for OUTPUTS TT (Knuth\'s representation)= 0001' in andn_txt, 'andn.txt AND count changed')
    return {
        'case': 'synth-logic',
        'status': 'passed',
        'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'default_xor_nand_gates': 4,
        'adaptation': 'Executed unchanged logic.py in memory catching exit(0); audited TAOCP nand.txt and andn.txt tables.',
    }


def check_program(path):
    """Execute unchanged mult.py for 12 & 123, and unchanged 198_v2.py (UTF-8 sketching)."""
    src = path.read_text()
    results = {}
    for mult_val, expected_steps in ((12, 4), (123, 5)):
        buf = io.StringIO()
        with patch('sys.argv', [str(path), str(mult_val)]), contextlib.redirect_stdout(buf):
            try:
                exec(compile(src, str(path), 'exec'), {'__name__': '__main__'})
            except SystemExit as exc:
                require(exc.code in (0, None), f'mult.py exited with {exc.code}')
        out = buf.getvalue()
        require(f'attempt, STEPS= {expected_steps}' in out and 'tests are passed' in out,
                f'mult.py failed for multiplier={mult_val}')
        results[str(mult_val)] = expected_steps

    # Execute unchanged 198_v2.py (UTF-8 sketching)
    utf8_path = path.parents[1] / 'TAOCP_713_198/198_v2.py'
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ns = {'__name__': '__main__'}
        exec(compile(utf8_path.read_text(), str(utf8_path), 'exec'), ns)
    parsed = {
        (int(m[1], 16), int(m[2], 16), int(m[3], 16))
        for m in re.finditer(r'a,b,c = (0x[0-9a-f]+) (0x[0-9a-f]+) (0x[0-9a-f]+)', buf.getvalue())
    }
    require(parsed == utf8_expected_solutions(), 'Native 198_v2.py solutions differ from oracle')
    for a, b, c in parsed:
        for x in range(256):
            t = utf8_leading_len(x)
            if t is not None:
                require((ashr22(a, (x >> b) & c) & 3) == t - 1, 'UTF-8 AShr replay failed')
    return {
        'case': 'synth-program',
        'status': 'passed',
        'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'utf8_v2_sha256': hashlib.sha256(utf8_path.read_bytes()).hexdigest(),
        'mult_steps': results,
        'utf8_v2_solutions': len(parsed),
        'semantic_note': '198.py and 198_v2.py rely on Z3 BitVec arithmetic right shift (AShr) sign-extending bit 21 of 0x250000 at shift 22.',
        'adaptation': 'Executed unchanged mult.py (argv 12, 123) and unchanged 198_v2.py in memory.',
    }


def check_dfa(path):
    """Execute unchanged DFA/1.py (001 substring) and DFA/2.py (divisibility by 3) without dot subprocess."""
    dfa1_src = path.read_text()
    dfa2_path = path.with_name('2.py')
    dfa2_src = dfa2_path.read_text()

    def parse_dfa(stdout, states):
        trans = [[None, None] for _ in range(states)]
        for s, b, nxt in re.findall(r'\[(\d+), "([01])", (\d+)\]', stdout):
            trans[int(s)][int(b)] = int(nxt)
        require(all(t[0] is not None and t[1] is not None for t in trans), 'Incomplete native DFA output')
        return tuple(tuple(t) for t in trans)

    buf1 = io.StringIO()
    with patch('os.system', return_value=0), patch('builtins.open', lambda *a, **k: io.StringIO()), contextlib.redirect_stdout(buf1):
        try:
            exec(compile(dfa1_src, str(path), 'exec'), {'__name__': '__main__'})
        except SystemExit as exc:
            require(exc.code in (0, None), f'DFA/1.py exited with {exc.code}')
    t001 = parse_dfa(buf1.getvalue(), 4)
    for i in range(256):
        w = bin(i)[2:]
        require((simulate_dfa(t001, w) == 3) == ('001' in w), f'Native 1.py DFA failed on training string "{w}"')
    # Record the exact source discrepancy: bin(i)[2:] omits leading-zero strings of length >= 2
    # (such as "01" and "001"), so s0 --0--> is only tested as a 1-bit string "0" and never followed!
    leading_zero_mismatches = [
        w for L in range(2, 6) for v in range(1 << (L - 1))
        for w in (format(v, f'0{L}b'),)
        if (simulate_dfa(t001, w) == 3) != ('001' in w)
    ]

    buf2 = io.StringIO()
    with patch('sys.argv', [str(dfa2_path), '3', '4']), patch('os.system', return_value=0), \
            patch('builtins.open', lambda *a, **k: io.StringIO()), contextlib.redirect_stdout(buf2):
        exec(compile(dfa2_src, str(dfa2_path), 'exec'), {'__name__': '__main__'})
    require('test OK' in buf2.getvalue(), 'Native DFA/2.py self-test failed')
    tdiv3 = parse_dfa(buf2.getvalue(), 4)
    for n in range(1024):
        require((simulate_dfa(tdiv3, bin(n)[2:]) == 3) == (n % 3 == 0), f'Native 2.py div-3 DFA failed on {n}')

    return {
        'case': 'synth-dfa',
        'status': 'passed',
        'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'dfa2_sha256': hashlib.sha256(dfa2_path.read_bytes()).hexdigest(),
        'dfa_001_states': 4,
        'dfa_001_leading_zero_mismatches': leading_zero_mismatches[:8],
        'source_discrepancy': (
            'DFA/1.py trains only on bin(i)[2:] for i in 0..255, omitting all strings of length >= 2 '
            'with a leading 0 ("00", "01", "001", ...). Because the transition s0--0--> is only ever '
            'evaluated at length 1 ("0"), the synthesized 4-state DFA can falsely accept "01".'
        ),
        'dfa_div3_split_states': 4,
        'adaptation': 'Executed unchanged DFA/1.py and DFA/2.py (3 4) in memory with GraphViz file/dot side effects mocked out.',
    }


def check_degree_seq(path):
    """Execute unchanged degree_seq/seq.py (first 1 witness of 12-vertex default) without dot side effects."""
    src = path.read_text()
    require('seq=[8,8,7,7,6,6,4,3,2,1,1,1]' in src, 'seq.py default degree sequence changed')
    # Stop after the first graph (replace loop bound 10 -> 1 only in memory; constraints untouched)
    require('for i in range(10): # 10 results' in src, 'seq.py enumeration loop changed')
    adapted = src.replace('for i in range(10): # 10 results', 'for i in range(1): # 1 result')
    buf = io.StringIO()
    with patch('os.system', return_value=0), patch('builtins.open', lambda *a, **k: io.StringIO()), contextlib.redirect_stdout(buf):
        ns = {'__name__': '__main__', 'os': os}
        exec(compile(adapted, str(path), 'exec'), ns)
    edges = [(int(a), int(b)) for a, b in re.findall(r'^(\d+) - (\d+)$', buf.getvalue(), re.M)]
    seq = (8, 8, 7, 7, 6, 6, 4, 3, 2, 1, 1, 1)
    require(havel_hakimi(seq) and len(edges) == sum(seq) // 2, 'Native seq.py edge count differs')
    norm = {(min(u, v), max(u, v)) for u, v in edges}
    require(len(norm) == len(edges) and all(u != v and 0 <= u < 12 and 0 <= v < 12 for u, v in norm),
            'Native seq.py produced loop or duplicate edge')
    deg = [0] * 12
    for u, v in norm:
        deg[u] += 1
        deg[v] += 1
    require(tuple(deg) == seq, f'Native seq.py degrees {tuple(deg)} != {seq}')
    return {
        'case': 'synth-degree-seq',
        'status': 'passed',
        'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'default_vertices': 12,
        'default_edges': len(norm),
        'adaptation': 'Executed seq.py with identical constraints, capped at 1 witness (range(10)->range(1)) and GraphViz file/dot mocked.',
    }
