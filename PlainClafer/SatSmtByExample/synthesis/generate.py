"""Generate Clafer models for Chapter 15 (Synthesis): logic circuits, programs/sketching, DFAs, and degree sequences."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def render_logic(inputs, outputs, bits, gates, avail):
    """DAG logic-circuit synthesis (§§15.1.1-15.1.2) with optional truth-table bits and Wire references."""
    lines = [
        'abstract Wire',
        *[f'  t{b} ?' for b in range(bits)],
    ]
    n_in = len(inputs)
    for i, mask in enumerate(inputs):
        lines.append(f'w{i} : Wire')
        for b in range(bits):
            tok = f't{b}' if (mask >> b) & 1 else f'no t{b}'
            lines.append(f'  [ {tok} ]')
    need_op2 = any(op in avail for op in ('AND', 'NAND', 'OR', 'XOR', 'ANDN', 'NOR3', 'OR3', 'AND3'))
    need_op3 = any(op in avail for op in ('NOR3', 'OR3', 'AND3'))
    for g in range(gates):
        idx = n_in + g
        earlier = ' ++ '.join(f'w{k}' for k in range(idx))
        lines.append(f'w{idx} : Wire')
        lines.append('  op1 -> Wire')
        lines.append(f'  [ op1.dref in ({earlier}) ]')
        if need_op2:
            lines.append('  op2 -> Wire')
            lines.append(f'  [ op2.dref in ({earlier}) ]')
        if need_op3:
            lines.append('  op3 -> Wire')
            lines.append(f'  [ op3.dref in ({earlier}) ]')
        if len(avail) > 1:
            lines.append('  xor op')
            for op in avail:
                lines.append(f'    g{op}')
        for b in range(bits):
            def expr(op):
                if op == 'AND':
                    return f'(op1.t{b} && op2.t{b})'
                if op == 'NAND':
                    return f'!(op1.t{b} && op2.t{b})'
                if op == 'OR':
                    return f'(op1.t{b} || op2.t{b})'
                if op == 'XOR':
                    return f'((op1.t{b} && !op2.t{b}) || (!op1.t{b} && op2.t{b}))'
                if op == 'NOT':
                    return f'!op1.t{b}'
                if op == 'ANDN':
                    return f'(!op1.t{b} && op2.t{b})'
                if op == 'NOR3':
                    return f'!(op1.t{b} || op2.t{b} || op3.t{b})'
                raise ValueError(op)

            if len(avail) == 1:
                lines.append(f'  [ t{b} <=> {expr(avail[0])} ]')
            else:
                for op in avail:
                    lines.append(f'  [ op.g{op} => (t{b} <=> {expr(op)}) ]')
    total = n_in + gates
    for o, mask in enumerate(reversed(outputs)):
        w = total - 1 - o
        for b in range(bits):
            tok = f'w{w}.t{b}' if (mask >> b) & 1 else f'no w{w}.t{b}'
            lines.append(f'[ {tok} ]')
    return '\n'.join(lines) + '\n'


def render_mult(target, steps, max_shift=8, minint=-512, maxint=512):
    """Shift-add-sub constant multiplication synthesis (§15.2.1 mult.py)."""
    lines = [
        f'//# OPTIONS --minint={minint} --maxint={maxint}',
        'abstract Reg',
        '  val -> integer',
        'r0 : Reg',
        '  [ val = 1 ]',
    ]
    for s in range(1, steps + 1):
        earlier = ' ++ '.join(f'r{k}' for k in range(s))
        lines.append(f'r{s} : Reg')
        lines.append('  op1 -> Reg')
        lines.append(f'  [ op1.dref in ({earlier}) ]')
        lines.append('  xor kind')
        lines.append('    add')
        lines.append('      op2 -> Reg')
        lines.append(f'      [ op2.dref in ({earlier}) ]')
        lines.append('      [ parent.parent.val = parent.parent.op1.val + op2.val ]')
        lines.append('    sub')
        lines.append('      op2 -> Reg')
        lines.append(f'      [ op2.dref in ({earlier}) ]')
        lines.append('      [ parent.parent.val = parent.parent.op1.val - op2.val ]')
        lines.append('    shl')
        lines.append('      shift -> integer')
        lines.append(f'      [ shift >= 1 && shift <= {max_shift} ]')
        pw = ''
        for k in range(1, max_shift):
            pw += f'(if shift = {k} then {1 << k} else '
        pw += f'{1 << max_shift}' + ')' * (max_shift - 1)
        lines.append(f'      [ parent.parent.val = parent.parent.op1.val * {pw} ]')
    lines.append(f'[ r{steps}.val = {target} ]')
    return '\n'.join(lines) + '\n'


def _utf8_len(x):
    if (x >> 7) == 0:
        return 1
    if (x >> 5) == 0b110:
        return 2
    if (x >> 4) == 0b1110:
        return 3
    if (x >> 3) == 0b11110:
        return 4
    return None


def render_utf8(signed_ashr=True):
    """UTF-8 leading-byte sketching (§15.2.3 198_v2.py): 22-bit AShr vs LShR."""
    lines = [
        '//# OPTIONS --minint=0 --maxint=260',
        'a',
        *[f'  b{k} ?' for k in range(16, 22)],
        'c',
        *[f'  b{k} ?' for k in range(8)],
        'shift -> integer',
        '  [ this >= 0 && this <= 7 ]',
    ]
    for x in range(256):
        t = _utf8_len(x)
        if t is None:
            continue
        want0 = (t - 1) & 1
        want1 = ((t - 1) >> 1) & 1

        def mask_expr(v):
            terms = [f'{1 << k} * (#c.b{k})' if k > 0 else '(#c.b0)' for k in range(8) if (v >> k) & 1]
            return ' + '.join(terms) if terms else '0'

        idx_e = ''
        for b in range(7):
            idx_e += f'(if shift = {b} then ({mask_expr(x >> b)}) else '
        idx_e += f'({mask_expr(x >> 7)})' + ')' * 7

        def bit_of_a(pos_expr):
            parts = [f'(({pos_expr}) = {k} && a.b{k})' for k in range(16, 21)]
            if signed_ashr:
                parts.append(f'(({pos_expr}) >= 21 && a.b21)')
            else:
                parts.append(f'(({pos_expr}) = 21 && a.b21)')
            return '(' + ' || '.join(parts) + ')'

        b0_cond = bit_of_a('idx')
        b1_cond = bit_of_a('idx + 1')
        e0 = b0_cond if want0 else f'!{b0_cond}'
        e1 = b1_cond if want1 else f'!{b1_cond}'
        lines.append(f'[ let idx = {idx_e} in ({e0} && {e1}) ]')
    return '\n'.join(lines) + '\n'


def render_dfa(n_states, test_strings, accept_fn, split_accept=True):
    """Prefix-trie DFA synthesis (§§15.3.1-15.3.2) with State object references."""
    acc = f's{n_states - 1}' if split_accept else 's0'
    lines = [
        'abstract State',
        '  on0 -> State',
        '  on1 -> State',
    ]
    for i in range(n_states):
        lines.append(f's{i} : State')
    prefixes = {''}
    for s in test_strings:
        for k in range(1, len(s) + 1):
            prefixes.add(s[:k])
    for w in sorted(prefixes, key=lambda x: (len(x), x)):
        nm = 'at_e' if w == '' else f'at_{w}'
        lines.append(f'{nm} -> State')
        if w == '':
            lines.append(f'[ {nm} = s0 ]')
        else:
            parent = 'at_e' if len(w) == 1 else f'at_{w[:-1]}'
            lines.append(f'[ {nm} = {parent}.on{w[-1]} ]')
    for w in test_strings:
        nm = 'at_e' if w == '' else f'at_{w}'
        lines.append(f'[ {nm} = {acc} ]' if accept_fn(w) else f'[ {nm} != {acc} ]')
    return '\n'.join(lines) + '\n'


def render_degree_unlabeled(seq):
    """Unlabeled degree-class Vertex reference encoding (§15.4.1) enabling Z3 non-isomorphic enumeration."""
    by_deg = {}
    for d in seq:
        by_deg[d] = by_deg.get(d, 0) + 1
    lines = [
        f'//# OPTIONS --minint=0 --maxint={len(seq) + 2}',
        'abstract Vertex',
        '  adj -> Vertex *',
        '  [ !(this in adj.dref) ]',
        '  [ all u : adj.dref | this in u.adj.dref ]',
    ]
    for d in sorted(by_deg, reverse=True):
        cnt = by_deg[d]
        mult = '' if cnt == 1 else f' {cnt}'
        lines.append(f'd{d} : Vertex{mult}')
        lines.append(f'  [ #adj = {d} ]')
    return '\n'.join(lines) + '\n'


def render_degree_labeled(seq):
    """Labeled optional-edge matrix encoding (§15.4.1) for complete labeled graph enumeration."""
    n = len(seq)
    lines = [f'//# OPTIONS --minint=0 --maxint={n + 2}']
    for u in range(n):
        for v in range(u + 1, n):
            lines.append(f'e{u}_{v} ?')
    for u in range(n):
        inc = [f'e{min(u, v)}_{max(u, v)}' for v in range(n) if v != u]
        lines.append(f'[ #({" ++ ".join(inc)}) = {seq[u]} ]')
    return '\n'.join(lines) + '\n'


ALL_0_5 = [''] + [format(v, f'0{L}b') for L in range(1, 6) for v in range(1 << L)]
BIN_0_255 = [bin(i)[2:] for i in range(256)]
BIN_0_63 = [bin(i)[2:] for i in range(64)]
BIN_0_127 = [bin(i)[2:] for i in range(128)]


def models():
    in2 = [0b1100, 0b1010]
    in3 = [0b11110000, 0b11001100, 0b10101010]
    std4 = ['AND', 'OR', 'XOR', 'NOT']
    return {
        # §15.1.1 Logic circuit synthesis & Apollo Guidance Computer
        'logic/xor-nand-3.cfr': render_logic(in2, [0b0110], 4, 3, ['NAND']),
        'logic/xor-nand-4.cfr': render_logic(in2, [0b0110], 4, 4, ['NAND']),
        'logic/and-nor3-2.cfr': render_logic(in2, [0b1000], 4, 2, ['NOR3']),
        'logic/and-nor3-3.cfr': render_logic(in2, [0b1000], 4, 3, ['NOR3']),
        'logic/maj3-3.cfr': render_logic(in3, [0b11101000], 8, 3, std4),
        'logic/maj3-4.cfr': render_logic(in3, [0b11101000], 8, 4, std4),
        'logic/full-adder-4.cfr': render_logic(in3, [0b11101000, 0b10010110], 8, 4, std4),
        'logic/full-adder-5.cfr': render_logic(in3, [0b11101000, 0b10010110], 8, 5, std4),
        # §15.1.2 TAOCP 7.1.1 Exercises 4 & 5
        'logic/xnor-nand-4.cfr': render_logic(in2, [0b1001], 4, 4, ['NAND']),
        'logic/xnor-nand-5.cfr': render_logic(in2, [0b1001], 4, 5, ['NAND']),
        'logic/andn-and-1.cfr': render_logic(in2, [0b1000], 4, 1, ['ANDN']),
        'logic/andn-and-2.cfr': render_logic(in2, [0b1000], 4, 2, ['ANDN']),
        # §15.2.1 Shift-add-sub constant multiplication
        'program/mult-12-2.cfr': render_mult(12, 2),
        'program/mult-12-3.cfr': render_mult(12, 3),
        'program/mult-123-3.cfr': render_mult(123, 3),
        'program/mult-123-4.cfr': render_mult(123, 4),
        # §15.2.3 TAOCP 7.1.3 Ex 198 UTF-8 sketching
        'program/utf8-ashr.cfr': render_utf8(signed_ashr=True),
        'program/utf8-lshr.cfr': render_utf8(signed_ashr=False),
        # §§15.3.1-15.3.2 DFA synthesis
        'dfa/dfa-001-3.cfr': render_dfa(3, ALL_0_5, lambda w: '001' in w, split_accept=True),
        'dfa/dfa-001-4.cfr': render_dfa(4, ALL_0_5, lambda w: '001' in w, split_accept=True),
        'dfa/dfa-001-source-4.cfr': render_dfa(4, BIN_0_255, lambda w: '001' in w, split_accept=True),
        'dfa/dfa-div3-3-split.cfr': render_dfa(3, BIN_0_63, lambda w: int(w, 2) % 3 == 0, split_accept=True),
        'dfa/dfa-div3-4-split.cfr': render_dfa(4, BIN_0_63, lambda w: int(w, 2) % 3 == 0, split_accept=True),
        'dfa/dfa-div3-2-shared.cfr': render_dfa(2, BIN_0_63, lambda w: int(w, 2) % 3 == 0, split_accept=False),
        'dfa/dfa-div3-3-shared.cfr': render_dfa(3, BIN_0_63, lambda w: int(w, 2) % 3 == 0, split_accept=False),
        'dfa/dfa-div5-4-shared.cfr': render_dfa(4, BIN_0_127, lambda w: int(w, 2) % 5 == 0, split_accept=False),
        'dfa/dfa-div5-5-shared.cfr': render_dfa(5, BIN_0_127, lambda w: int(w, 2) % 5 == 0, split_accept=False),
        # §15.4.1 Degree sequence / graph realization
        'degree-sequence/pearls-3211111-iso.cfr': render_degree_unlabeled((3, 2, 1, 1, 1, 1, 1)),
        'degree-sequence/pearls-3211111-labeled.cfr': render_degree_labeled((3, 2, 1, 1, 1, 1, 1)),
        'degree-sequence/wiki-32222111-iso.cfr': render_degree_unlabeled((3, 2, 2, 2, 2, 1, 1, 1)),
        'degree-sequence/graphic-66664440.cfr': render_degree_unlabeled((6, 6, 6, 6, 4, 4, 4, 0)),
        'degree-sequence/nongraphic-66664330.cfr': render_degree_unlabeled((6, 6, 6, 6, 4, 3, 3, 0)),
        'degree-sequence/se-12.cfr': render_degree_unlabeled((8, 8, 7, 7, 6, 6, 4, 3, 2, 1, 1, 1)),
    }


if __name__ == '__main__':
    expected = models()
    for rel, text in expected.items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    print(f'Generated {len(expected)} synthesis models in {ROOT}')
