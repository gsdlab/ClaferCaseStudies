"""Strict inverse-decoder checking, including noncanonical bits and ignored bytes."""
import base64
import json
from pathlib import Path
from harness.common import named, require


ALPHABET = b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
TARGET = bytes(range(16))
CANONICAL = base64.b64encode(TARGET)
PREFIX = CANONICAL[:21]


def accepted(raw):
    require(len(raw) == 32 and raw[31] == 0, 'Input must preserve the original 32-byte driver')
    stop = next((i for i,c in enumerate(raw) if c not in ALPHABET),len(raw))
    require(stop == 22, 'Returned length sixteen requires twenty-two alphabet bytes')
    result = base64.b64decode(raw[:stop]+b'==',validate=True)
    require(result == TARGET, 'Decoded bytes differ from the original target')
    return raw


def element_value(element):
    value = element.get('value')
    require(type(value) is int and 0 <= value < 256, 'Expected an unsigned byte')
    return value


def plain_value(element):
    value = element_value(element)
    require(not element.get('elements'), 'Unexpected byte children')
    return value


def sextet(element):
    value = element_value(element)
    fields = named(element.get('elements', []))
    require(value < 64 and set(fields) == {'ascii'}, 'Sextet structure changed')
    require(plain_value(fields['ascii']) == ALPHABET[value], 'Alphabet mapping differs')
    return value


def decode(instance, kind):
    roots = named(instance['elements'])
    require(set(roots) == {'input'} and 'value' not in roots['input'], 'Encoded input container changed')
    raw_fields = roots['input'].get('elements', [])
    suffix = [x for x in raw_fields if x['ident'] == 'suffix']
    fields = named([x for x in raw_fields if x['ident'] != 'suffix'])
    expected = {f'q_{i}' for i in range(5)} | {'lastA','lastB','lastOutput','stop','finalNul'}
    require(kind in ('named','indexed'), 'Unknown suffix representation')
    if kind == 'named':
        expected |= {f's_{i}' for i in range(8)}
    require(set(fields) == expected, 'Encoded input fields changed')
    codes = []
    for i in range(5):
        group = fields[f'q_{i}']
        require('value' not in group, 'Quad must contain symbols and decoded bytes')
        items = named(group.get('elements', []))
        require(set(items) == {'a','b','c','d','first','second','third'}, 'Quad structure changed')
        values = [sextet(items[c]) for c in 'abcd']
        codes.extend(values)
        # Bit concatenation is independent of the model's division/remainder equations.
        packed = sum(value << (18-6*j) for j,value in enumerate(values)).to_bytes(3,'big')
        for j,label in enumerate(('first','second','third')):
            require(plain_value(items[label]) == packed[j] == 3*i+j, 'Decoded quad differs')
    a,b = sextet(fields['lastA']),sextet(fields['lastB'])
    codes.extend((a,b))
    require(plain_value(fields['lastOutput']) == ((a << 2) | (b >> 4)) == 15,
            'Decoded final byte differs')
    if kind == 'named':
        require(not suffix, 'Named suffix contains indexed entries')
        tail = [plain_value(fields[f's_{i}']) for i in range(8)]
    else:
        require(len(suffix) == 8, 'Indexed suffix must retain eight bytes')
        indexed = {}
        for item in suffix:
            value = element_value(item)
            position = named(item.get('elements', []))
            require(set(position) == {'position'}, 'Suffix position structure changed')
            index = plain_value(position['position'])
            require(0 <= index < 8 and index not in indexed, 'Suffix positions repeat or are invalid')
            indexed[index] = value
        tail = [indexed[i] for i in range(8)]
    raw = bytes([ALPHABET[v] for v in codes]+[plain_value(fields['stop'])]+tail
                +[plain_value(fields['finalNul'])])
    return accepted(raw)


def binding(raw,kind):
    require(len(raw) == 32, 'Expected a complete driver input')
    expressions = [f'input.q[{i//4}].{"abcd"[i%4]}.ascii = {raw[i]}' for i in range(20)]
    expressions += [f'input.lastA.ascii = {raw[20]}',f'input.lastB.ascii = {raw[21]}',
                    f'input.stop = {raw[22]}',f'input.finalNul = {raw[31]}']
    if kind == 'named':
        expressions += [f'input.s[{i}] = {raw[23+i]}' for i in range(8)]
    else:
        expressions += [f'all s : input.suffix | (s.position = {i} => s.dref = {raw[23+i]})'
                        for i in range(8)]
    return '\n'.join('[ '+expression+' ]' for expression in expressions)+'\n'


def check_case(encoding,root,temporary,run):
    if encoding.get('base64_case') == 'capacity':
        rows = run(root/encoding['model'],'capacities',33,True)
        actual = set()
        for row in rows:
            fields = named(row['elements'])
            require({'prefixLength','returned','written'} <= set(fields)
                    and set(fields) <= {'prefixLength','returned','written','overflow'},
                    'Capacity structure changed')
            n,length,written = (plain_value(fields[k]) for k in ('prefixLength','returned','written'))
            if 'overflow' in fields:
                require('value' not in fields['overflow'] and not fields['overflow'].get('elements'),
                        'Overflow flag must use presence')
            actual.add((n,length,written,'overflow' in fields))
        expected = {(n,3*n//4,3*n//4+1,n>=23) for n in range(32)}
        require(actual == expected, 'Complete source write-capacity classification differs')
        return
    kind,workload = encoding['suffix_encoding'],encoding['base64_case']
    model = root/encoding['model']
    header = f'//# OPTIONS --import="{model.as_posix()}"\n'
    fixtures = json.loads((root/'base64-decoder/instances.json').read_text())['inputs']

    def scenario(label,constraints,complete=False):
        path = Path(temporary)/(encoding['id']+'-'+label+'.cfr')
        path.write_text(header+constraints)
        return run(path,label,2 if complete else 1,complete)

    if workload == 'synthesis':
        rows = run(model,'input',1,False)
        require(len(rows) == 1, 'Source preimage requires a witness')
        decode(rows[0],kind)
    elif workload == 'witnesses':
        for label,data in fixtures.items():
            raw = accepted(bytes(data))
            # Indexed objects can have irrelevant identity variants. Bind all
            # bytes and validate a witness; complete byte-set enumeration is not claimed.
            rows = scenario(label,binding(raw,kind))
            require(len(rows) == 1 and decode(rows[0],kind) == raw, 'Published or padded input differs')
    else:
        require(workload == 'prefixes', 'Unknown inverse Base64 workload')
        fixed = '[ input.stop = 0 ]\n'
        fixed += ('\n'.join(f'[ input.s[{i}] = 0 ]' for i in range(8))+'\n' if kind == 'named' else
                  '[ all s : input.suffix | s.dref = 0 ]\n')
        actual = set()
        for index in range(17):
            block = '\n'.join(f'[ input.lastB.ascii != {raw[21]} ]' for raw in sorted(actual))
            rows = scenario(f'prefix-{index}',fixed+block)
            if not rows:
                break
            raw = decode(rows[0],kind)
            require(raw not in actual, 'Projected blocking repeated a prefix')
            actual.add(raw)
        else:
            raise ValueError('Projected prefix enumeration did not exhaust')
        expected = {PREFIX+bytes((c,))+bytes(10) for c in ALPHABET[48:64]}
        require(actual == expected, 'Complete sixteen-prefix diagnostic differs')
    canonical = bytes(fixtures['canonical-padded'])
    wrong = bytearray(canonical); wrong[0] = ord('B')
    require(not scenario('wrong-output',binding(wrong,kind),True), 'Incorrect decoded output accepted')
    wrong = bytearray(canonical); wrong[31] = 1
    require(not scenario('driver-nul',binding(wrong,kind),True), 'Original final-NUL assumption dropped')
