"""Independent Chapter 15 (Synthesis) oracles, strict decoders, and verification workloads."""
from functools import lru_cache
import itertools
from pathlib import Path
from harness.common import named, require


# ---------- §15.1 Logic circuit synthesis ----------

def eval_logic_gate(op, a, b, c, mask):
    if op == 'AND':
        return a & b
    if op == 'NAND':
        return (~(a & b)) & mask
    if op == 'OR':
        return a | b
    if op == 'XOR':
        return a ^ b
    if op == 'NOT':
        return (~a) & mask
    if op == 'ANDN':
        return ((~a) & b) & mask
    if op == 'NOR3':
        return (~(a | b | c)) & mask
    raise ValueError(f'Unknown logic gate op: {op}')


def decode_logic(instance, inputs, outputs, bits, gates, avail):
    n_in = len(inputs)
    total = n_in + gates
    mask = (1 << bits) - 1
    roots = named(instance['elements'])
    require(set(roots) == {f'w{i}' for i in range(total)}, 'Logic wire root declarations changed')
    uid_to_idx = {}
    for i in range(total):
        w = roots[f'w{i}']
        require('value' not in w and isinstance(w.get('uid'), str), 'Wire must be an object')
        uid_to_idx[w['uid']] = i
    require(len(uid_to_idx) == total, 'Duplicate Wire identities')

    need_op2 = any(op in avail for op in ('AND', 'NAND', 'OR', 'XOR', 'ANDN', 'NOR3', 'OR3', 'AND3'))
    need_op3 = any(op in avail for op in ('NOR3', 'OR3', 'AND3'))
    wire_vals = []
    program = []
    for i in range(total):
        elems = named(roots[f'w{i}'].get('elements', []))
        bit_val = 0
        for b in range(bits):
            if f't{b}' in elems:
                require('value' not in elems[f't{b}'] and not elems[f't{b}'].get('elements'), 'Wire bit must be plain')
                bit_val |= (1 << b)
        if i < n_in:
            require(set(elems) <= {f't{b}' for b in range(bits)}, 'Input wire has unexpected children')
            require(bit_val == inputs[i], f'Input wire w{i} truth table changed')
            wire_vals.append(bit_val)
            continue
        req = {'op1'} | ({'op2'} if need_op2 else set()) | ({'op3'} if need_op3 else set()) | ({'op'} if len(avail) > 1 else set())
        require(req <= set(elems) <= req | {f't{b}' for b in range(bits)}, f'Gate w{i} fields changed')
        op1 = uid_to_idx[elems['op1']['value']]
        require(0 <= op1 < i, f'Gate w{i} op1 does not reference earlier wire')
        op2 = uid_to_idx[elems['op2']['value']] if need_op2 else 0
        if need_op2:
            require(0 <= op2 < i, f'Gate w{i} op2 does not reference earlier wire')
        op3 = uid_to_idx[elems['op3']['value']] if need_op3 else 0
        if need_op3:
            require(0 <= op3 < i, f'Gate w{i} op3 does not reference earlier wire')
        if len(avail) == 1:
            op = avail[0]
        else:
            op_elems = named(elems['op'].get('elements', []))
            require(len(op_elems) == 1, 'Gate op group must pick exactly one operator')
            op_name = next(iter(op_elems))
            require(op_name.startswith('g') and op_name[1:] in avail, f'Unexpected gate op {op_name}')
            op = op_name[1:]
        computed = eval_logic_gate(op, wire_vals[op1], wire_vals[op2], wire_vals[op3], mask)
        require(computed == bit_val, f'Gate w{i} output {bit_val:b} disagrees with {op}({op1},{op2},{op3})={computed:b}')
        wire_vals.append(computed)
        program.append((op, op1, op2 if need_op2 else None, op3 if need_op3 else None))
    for o, want in enumerate(reversed(outputs)):
        require(wire_vals[total - 1 - o] == want, f'Circuit output {o} disagrees with specification')
    return tuple(program)


# ---------- §15.2.1 Shift-add-sub multiplication synthesis ----------

def eval_mult_program(program, x):
    regs = [x]
    for op, a, b in program:
        if op == 'add':
            regs.append(regs[a] + regs[b])
        elif op == 'sub':
            regs.append(regs[a] - regs[b])
        elif op == 'shl':
            regs.append(regs[a] << b)
        else:
            raise ValueError(f'Unknown mult op: {op}')
    return regs[-1]


def decode_mult(instance, target, steps, max_shift=8):
    roots = named(instance['elements'])
    require(set(roots) == {f'r{i}' for i in range(steps + 1)}, 'Mult register root declarations changed')
    uid_to_idx = {roots[f'r{i}']['uid']: i for i in range(steps + 1)}
    require(len(uid_to_idx) == steps + 1, 'Duplicate Reg identities')
    vals = []
    program = []
    for i in range(steps + 1):
        elems = named(roots[f'r{i}'].get('elements', []))
        val = elems['val']['value']
        require(type(val) is int and not elems['val'].get('elements'), 'Invalid Reg val')
        if i == 0:
            require(set(elems) == {'val'} and val == 1, 'r0 must equal 1')
            vals.append(val)
            continue
        require(set(elems) == {'val', 'op1', 'kind'}, f'Register r{i} fields changed')
        op1 = uid_to_idx[elems['op1']['value']]
        require(0 <= op1 < i, f'Register r{i} op1 must reference earlier register')
        kinds = named(elems['kind'].get('elements', []))
        require(len(kinds) == 1, 'Mult kind must select one operation')
        kname, knode = next(iter(kinds.items()))
        kfields = named(knode.get('elements', []))
        if kname in ('add', 'sub'):
            require(set(kfields) == {'op2'}, f'{kname} must contain only op2')
            op2 = uid_to_idx[kfields['op2']['value']]
            require(0 <= op2 < i, f'Register r{i} op2 must reference earlier register')
            computed = vals[op1] + vals[op2] if kname == 'add' else vals[op1] - vals[op2]
            program.append((kname, op1, op2))
        elif kname == 'shl':
            require(set(kfields) == {'shift'}, 'shl must contain only shift')
            sh = kfields['shift']['value']
            require(type(sh) is int and 1 <= sh <= max_shift, 'Shift count out of range')
            computed = vals[op1] << sh
            program.append(('shl', op1, sh))
        else:
            raise ValueError(f'Unknown mult kind: {kname}')
        require(computed == val, f'Register r{i} value {val} disagrees with {computed}')
        vals.append(computed)
    require(vals[-1] == target, f'Final register {vals[-1]} disagrees with target {target}')
    for probe in (0, 1, 7, 123, -19):
        require(eval_mult_program(program, probe) == probe * target, f'Synthesized mult failed on x={probe}')
    return tuple(program)


# ---------- §15.2.3 UTF-8 sketching (198_v2.py) ----------

def utf8_expected_solutions():
    return frozenset((0x250000, 3, 0x16 | (hi << 5)) for hi in range(8))


def utf8_leading_len(x):
    if (x >> 7) == 0:
        return 1
    if (x >> 5) == 0b110:
        return 2
    if (x >> 4) == 0b1110:
        return 3
    if (x >> 3) == 0b11110:
        return 4
    return None


def ashr22(a, shift):
    signed = a - (1 << 22) if (a & (1 << 21)) else a
    return (signed >> shift) & ((1 << 22) - 1)


def decode_utf8(instance, signed_ashr=True):
    roots = named(instance['elements'])
    require(set(roots) == {'a', 'c', 'shift'}, 'UTF-8 sketch root declarations changed')
    a_elems = named(roots['a'].get('elements', []))
    c_elems = named(roots['c'].get('elements', []))
    require(set(a_elems) <= {f'b{k}' for k in range(16, 22)}, 'Unknown bit in a')
    require(set(c_elems) <= {f'b{k}' for k in range(8)}, 'Unknown bit in c')
    a = sum(1 << k for k in range(16, 22) if f'b{k}' in a_elems)
    c = sum(1 << k for k in range(8) if f'b{k}' in c_elems)
    b = roots['shift']['value']
    require(type(b) is int and 0 <= b <= 7 and not roots['shift'].get('elements'), 'Invalid shift b')
    for x in range(256):
        t = utf8_leading_len(x)
        if t is None:
            continue
        idx = (x >> b) & c
        shifted = ashr22(a, idx) if signed_ashr else (a >> idx)
        require((shifted & 3) == t - 1, f'UTF-8 formula failed on byte 0x{x:02x}')
    return (a, b, c)


# ---------- §§15.3.1-15.3.2 DFA synthesis ----------

def simulate_dfa(trans, bits, start=0):
    s = start
    for ch in bits:
        s = trans[s][int(ch)]
    return s


def decode_dfa(instance, n_states, split_accept, validator):
    roots = named(instance['elements'])
    state_names = {f's{i}' for i in range(n_states)}
    require(state_names <= set(roots), 'DFA missing state declarations')
    uid_to_idx = {roots[f's{i}']['uid']: i for i in range(n_states)}
    require(len(uid_to_idx) == n_states, 'Duplicate DFA state identities')
    trans = []
    for i in range(n_states):
        elems = named(roots[f's{i}'].get('elements', []))
        require(set(elems) == {'on0', 'on1'}, f'DFA state s{i} fields changed')
        t0 = uid_to_idx[elems['on0']['value']]
        t1 = uid_to_idx[elems['on1']['value']]
        trans.append((t0, t1))
    trans = tuple(trans)
    acc = n_states - 1 if split_accept else 0
    # Verify every trie reference node against independent DFA simulation
    for name, node in roots.items():
        if not name.startswith('at_'):
            continue
        w = '' if name == 'at_e' else name[3:]
        require(uid_to_idx[node['value']] == simulate_dfa(trans, w), f'Trie node {name} disagrees with DFA simulation')
    validator(trans, acc)
    return trans


# ---------- §15.4.1 Degree sequence / graph realization ----------

def havel_hakimi(seq):
    rem = sorted([d for d in seq if d > 0], reverse=True)
    while rem:
        d = rem.pop(0)
        if d > len(rem):
            return False
        for i in range(d):
            rem[i] -= 1
            if rem[i] < 0:
                return False
        rem = sorted([x for x in rem if x > 0], reverse=True)
    return True


def canonical_graph(seq, edges):
    n = len(seq)
    by_deg = {}
    for i, d in enumerate(seq):
        by_deg.setdefault(d, []).append(i)
    deg_groups = [by_deg[d] for d in sorted(by_deg, reverse=True)]
    best = None
    for prod in itertools.product(*(itertools.permutations(g) for g in deg_groups)):
        perm = [0] * n
        for orig_g, p_g in zip(deg_groups, prod):
            for u, v in zip(orig_g, p_g):
                perm[u] = v
        mapped = tuple(sorted((min(perm[u], perm[v]), max(perm[u], perm[v])) for u, v in edges))
        if best is None or mapped < best:
            best = mapped
    return best


@lru_cache(maxsize=None)
def all_degree_realizations(seq):
    n = len(seq)
    rem = list(seq)
    labeled = []
    chosen = []

    def bt(u):
        if u == n:
            labeled.append(tuple(chosen))
            return
        need = rem[u]
        avail = [w for w in range(u + 1, n) if rem[w] > 0]
        if len(avail) < need:
            return
        for comb in itertools.combinations(avail, need):
            for w in comb:
                rem[w] -= 1
                chosen.append((u, w))
            rem[u] = 0
            bt(u + 1)
            rem[u] = need
            for w in comb:
                rem[w] += 1
                chosen.pop()

    bt(0)
    noniso = frozenset(canonical_graph(seq, e) for e in labeled)
    return frozenset(labeled), noniso


def decode_degree_unlabeled(instance, seq):
    n = len(seq)
    expected_counts = {}
    for d in seq:
        expected_counts[d] = expected_counts.get(d, 0) + 1
    vertices = instance['elements']
    require(len(vertices) == n, f'Expected {n} Vertex instances')
    actual_counts = {}
    ordered = []
    for d in sorted(expected_counts, reverse=True):
        group = [v for v in vertices if v['ident'] == f'd{d}']
        actual_counts[d] = len(group)
        ordered.extend((d, v) for v in group)
    require(actual_counts == expected_counts, 'Vertex degree-class counts changed')
    uid_to_idx = {v['uid']: i for i, (_, v) in enumerate(ordered)}
    require(len(uid_to_idx) == n, 'Duplicate Vertex identities')
    adj = [set() for _ in range(n)]
    for i, (want_d, v) in enumerate(ordered):
        for child in v.get('elements', []):
            require(child['ident'] == 'adj' and child['value'] in uid_to_idx, 'Invalid Vertex adj reference')
            j = uid_to_idx[child['value']]
            require(j != i, 'Graph contains a self-loop')
            require(j not in adj[i], 'Graph contains a parallel edge')
            adj[i].add(j)
        require(len(adj[i]) == want_d, f'Vertex {i} degree {len(adj[i])} != {want_d}')
    for i in range(n):
        for j in adj[i]:
            require(i in adj[j], f'Adjacency ({i},{j}) is not symmetric')
    edges = tuple(sorted((i, j) for i in range(n) for j in adj[i] if i < j))
    require(len(edges) == sum(seq) // 2, 'Edge count mismatch')
    return edges


def decode_degree_labeled(instance, seq):
    n = len(seq)
    roots = named(instance['elements'])
    allowed = {f'e{u}_{v}' for u in range(n) for v in range(u + 1, n)}
    require(set(roots) <= allowed, 'Unknown labeled edge declaration')
    edges = []
    deg = [0] * n
    for name, node in roots.items():
        require('value' not in node and not node.get('elements'), 'Edge must be plain optional presence')
        u, v = map(int, name[1:].split('_'))
        edges.append((u, v))
        deg[u] += 1
        deg[v] += 1
    require(tuple(deg) == tuple(seq), f'Labeled degrees {tuple(deg)} != {tuple(seq)}')
    return tuple(sorted(edges))


# ---------- Workload dispatcher ----------

LOGIC_SPECS = {
    'synth-xor-nand': ([0b1100, 0b1010], [0b0110], 4, 4, ['NAND'], 'synthesis/logic/xor-nand-3.cfr'),
    'synth-and-nor3': ([0b1100, 0b1010], [0b1000], 4, 3, ['NOR3'], 'synthesis/logic/and-nor3-2.cfr'),
    'synth-maj3': ([0b11110000, 0b11001100, 0b10101010], [0b11101000], 8, 4, ['AND', 'OR', 'XOR', 'NOT'], 'synthesis/logic/maj3-3.cfr'),
    'synth-full-adder': ([0b11110000, 0b11001100, 0b10101010], [0b11101000, 0b10010110], 8, 5, ['AND', 'OR', 'XOR', 'NOT'], 'synthesis/logic/full-adder-4.cfr'),
    'synth-taocp-xnor-nand': ([0b1100, 0b1010], [0b1001], 4, 5, ['NAND'], 'synthesis/logic/xnor-nand-4.cfr'),
    'synth-taocp-andn-and': ([0b1100, 0b1010], [0b1000], 4, 2, ['ANDN'], 'synthesis/logic/andn-and-1.cfr'),
}


def check_case(encoding, root, temporary, run):
    model = root / encoding['model']
    header = f'//# OPTIONS --import="{model.as_posix()}"\n'
    kind = encoding['synth_case']

    def scenario(label, text, cap=2, complete=True):
        path = Path(temporary) / (encoding['id'] + '-' + label + '.cfr')
        path.write_text(header + text)
        return run(path, label, cap, complete)

    if kind in LOGIC_SPECS:
        ins, outs, bits, gates, avail, smaller_rel = LOGIC_SPECS[kind]
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, f'Missing logic synthesis witness for {kind}')
        decode_logic(rows[0], ins, outs, bits, gates, avail)
        # Check exact gate-count minimality on the (gates - 1) companion model
        require(not run(root / smaller_rel, 'smaller-unsat', 2, True),
                f'{kind} unexpectedly solved with fewer than {gates} gates')
    elif kind in ('synth-mult-12', 'synth-mult-123'):
        target, steps, smaller_rel = (12, 3, 'synthesis/program/mult-12-2.cfr') if kind == 'synth-mult-12' else (123, 4, 'synthesis/program/mult-123-3.cfr')
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, f'Missing mult witness for {target}')
        decode_mult(rows[0], target, steps)
        require(not run(root / smaller_rel, 'smaller-unsat', 2, True),
                f'Multiplier {target} unexpectedly solved in {steps - 1} steps')
    elif kind == 'synth-utf8-ashr':
        expected = utf8_expected_solutions()
        rows = run(model, 'complete', len(expected) + 2, True)
        actual = {decode_utf8(r, signed_ashr=True) for r in rows}
        require(actual == expected, 'UTF-8 AShr 22-bit solution set differs from 198_v2.py')
        require(not scenario('wrong-shift', '[ shift != 3 ]\n'), 'UTF-8 sketch cannot succeed with shift != 3')
    elif kind == 'synth-utf8-lshr':
        # First confirm consistency base (signed AShr) is satisfiable
        base_rows = run(root / 'synthesis/program/utf8-ashr.cfr', 'ashr-consistency', 1, False)
        require(len(base_rows) == 1, 'UTF-8 AShr consistency base failed')
        decode_utf8(base_rows[0], signed_ashr=True)
        require(not run(model, 'lshr-unsat', 2, True), '22-bit unsigned LShR UTF-8 sketch must be UNSAT')
    elif kind == 'synth-dfa-001':
        def check_001(trans, acc):
            for L in range(10):
                for v in range(1 << L):
                    w = format(v, f'0{L}b') if L > 0 else ''
                    require((simulate_dfa(trans, w) == acc) == ('001' in w), f'001 DFA failed on "{w}"')
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, 'Missing 4-state 001 DFA witness')
        decode_dfa(rows[0], 4, True, check_001)
        require(not scenario('false-accept-01', '[ s0.on0.on1 = s3 ]\n'), 'Complete 001 DFA cannot accept "01"')
        require(not run(root / 'synthesis/dfa/dfa-001-3.cfr', '3-states-unsat', 2, True), '001 DFA cannot exist in 3 states')
    elif kind == 'synth-dfa-001-source':
        def check_src(trans, acc):
            for i in range(256):
                w = bin(i)[2:]
                require((simulate_dfa(trans, w) == acc) == ('001' in w), f'001 source DFA failed on "{w}"')
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, 'Missing literal 1.py 001 DFA witness')
        decode_dfa(rows[0], 4, True, check_src)
        # Prove the exact source discrepancy: literal 1.py permits a 4-state DFA that falsely accepts "01"!
        bug_rows = scenario('false-accept-01', '[ s0.on0.on1 = s3 ]\n', cap=1, complete=False)
        require(len(bug_rows) == 1, 'Expected literal 1.py training to permit false acceptance of "01"')
        bug_trans = decode_dfa(bug_rows[0], 4, True, check_src)
        require(simulate_dfa(bug_trans, '01') == 3, 'False-accept witness did not accept "01"')
    elif kind in ('synth-dfa-div3-split', 'synth-dfa-div3-shared', 'synth-dfa-div5-shared'):
        cfg = {
            'synth-dfa-div3-split': (3, 4, True, 'synthesis/dfa/dfa-div3-3-split.cfr'),
            'synth-dfa-div3-shared': (3, 3, False, 'synthesis/dfa/dfa-div3-2-shared.cfr'),
            'synth-dfa-div5-shared': (5, 5, False, 'synthesis/dfa/dfa-div5-4-shared.cfr'),
        }[kind]
        div, k, split, smaller_rel = cfg
        def check_div(trans, acc, div=div):
            for n in range(1024):
                w = bin(n)[2:]
                require((simulate_dfa(trans, w) == acc) == (n % div == 0), f'div-{div} DFA failed on {n} ({w})')
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, f'Missing {kind} DFA witness')
        decode_dfa(rows[0], k, split, check_div)
        require(not run(root / smaller_rel, 'smaller-unsat', 2, True), f'{kind} unexpectedly solved with {k - 1} states')
    elif kind == 'synth-deg-pearls-iso':
        seq = (3, 2, 1, 1, 1, 1, 1)
        _, expected_iso = all_degree_realizations(seq)
        require(len(expected_iso) == 2, 'Expected 2 non-isomorphic graphs for (3,2,1,1,1,1,1)')
        if getattr(run, 'backend', None) in ('choco', 'z3'):
            rows = run(model, 'complete-noniso', len(expected_iso) + 2, True)
            actual = {canonical_graph(seq, decode_degree_unlabeled(r, seq)) for r in rows}
            require(len(rows) == len(expected_iso) and actual == expected_iso, 'Non-isomorphic (3,2,1,1,1,1,1) set differs')
        else:
            rows = run(model, 'witness', 1, False)
            require(len(rows) == 1, 'Missing (3,2,1,1,1,1,1) witness')
            require(canonical_graph(seq, decode_degree_unlabeled(rows[0], seq)) in expected_iso, 'Invalid graph witness')
        require(not scenario('self-loop', '[ d3 in d3.adj.dref ]\n'), 'Simple graph cannot have self-loop')
    elif kind == 'synth-deg-pearls-labeled':
        seq = (3, 2, 1, 1, 1, 1, 1)
        expected_lab, _ = all_degree_realizations(seq)
        require(len(expected_lab) == 40, 'Expected 40 labeled graphs for (3,2,1,1,1,1,1)')
        rows = run(model, 'complete', len(expected_lab) + 2, True)
        actual = {decode_degree_labeled(r, seq) for r in rows}
        require(actual == expected_lab, 'Complete labeled (3,2,1,1,1,1,1) enumeration differs')
    elif kind == 'synth-deg-wiki-iso':
        seq = (3, 2, 2, 2, 2, 1, 1, 1)
        _, expected_iso = all_degree_realizations(seq)
        require(len(expected_iso) == 12, 'Expected 12 non-isomorphic graphs for (3,2,2,2,2,1,1,1)')
        if getattr(run, 'backend', None) in ('choco', 'z3'):
            rows = run(model, 'complete-noniso', len(expected_iso) + 2, True)
            actual = {canonical_graph(seq, decode_degree_unlabeled(r, seq)) for r in rows}
            require(len(rows) == len(expected_iso) and actual == expected_iso, 'Non-isomorphic (3,2,2,2,2,1,1,1) set differs')
        else:
            rows = run(model, 'witness', 1, False)
            require(len(rows) == 1, 'Missing Wikipedia degree-sequence witness')
            require(canonical_graph(seq, decode_degree_unlabeled(rows[0], seq)) in expected_iso, 'Invalid graph witness')
        require(not scenario('self-loop', '[ d3 in d3.adj.dref ]\n'), 'Simple graph cannot have self-loop')
    elif kind == 'synth-deg-nongraphic':
        cons_seq = (6, 6, 6, 6, 4, 4, 4, 0)
        require(havel_hakimi(cons_seq) and not havel_hakimi((6, 6, 6, 6, 4, 3, 3, 0)), 'Havel-Hakimi check failed')
        cons_rows = run(root / 'synthesis/degree-sequence/graphic-66664440.cfr', 'graphic-consistency', 1, False)
        require(len(cons_rows) == 1, 'Satisfiable consistency graph (6,6,6,6,4,4,4,0) failed')
        decode_degree_unlabeled(cons_rows[0], cons_seq)
        require(not run(model, 'nongraphic-unsat', 2, True), 'Non-graphical sequence (6,6,6,6,4,3,3,0) must be UNSAT')
    elif kind == 'synth-deg-se12':
        seq = (8, 8, 7, 7, 6, 6, 4, 3, 2, 1, 1, 1)
        require(havel_hakimi(seq), 'Default 12-vertex sequence must be graphical')
        rows = run(model, 'witness', 1, False)
        require(len(rows) == 1, 'Missing 12-vertex default degree-sequence witness')
        decode_degree_unlabeled(rows[0], seq)
        require(not scenario('impossible-degree', '[ some v : d8 | #v.adj = 7 ]\n'), 'Degree-8 vertex cannot have degree 7')
    else:
        raise ValueError(f'Unknown synthesis case: {kind}')
