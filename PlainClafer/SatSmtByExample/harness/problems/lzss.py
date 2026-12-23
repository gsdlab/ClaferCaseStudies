"""Initialized LZSS execution and an independent bounded compression oracle."""
from functools import lru_cache
from pathlib import Path
from harness.common import named, require

TARGET=b'Buffalo buffalo Buffalo'
PRINTED15=bytes.fromhex('ff42756666616c6f200962eff4eef4')
FORMATTED15=bytes.fromhex('ff42756666616c6f200962eff4eef5')
PRINTED16=bytes.fromhex('ff42756666616c6f20136275f0f2edf5')


def execute(raw,limit=23):
    """Stop at input exhaustion exactly as the source; reject undefined reads/writes."""
    ring=[32]*4078+[None]*18
    cursor=0;write=4078;flags=0;flag_position=None;output=[];tokens=[];end_cursor=0
    tail='exhausted'
    while True:
        start=cursor;flags >>= 1;new_flag=(flags&256)==0
        if new_flag:
            if cursor==len(raw):break
            flag_position=cursor;flags=raw[cursor]|0xff00;cursor+=1
        data_position=cursor
        if cursor==len(raw):
            tail='finalFlag' if new_flag else 'exhausted';break
        literal=bool(flags&1);offset=None
        if literal:
            value=raw[cursor];cursor+=1;length=1
        else:
            low=raw[cursor];cursor+=1
            if cursor==len(raw):
                tail='finalFlagAndPartialCopy' if new_flag else 'partialCopy';break
            high=raw[cursor];cursor+=1;offset=low|((high&240)<<4);length=(high&15)+3
        out_position=len(output)
        for k in range(length):
            c=value if literal else ring[(offset+k)%4096]
            require(c is not None,'Source reads an uninitialized ring slot')
            require(len(output)<limit,'Source writes beyond the destination capacity')
            output.append(c);ring[write]=c;write=(write+1)%4096
        tokens.append({'index':len(tokens),'inPosition':start,'outPosition':out_position,
                       'outputLength':length,'consumed':cursor-start,'flagPosition':flag_position,
                       'dataPosition':data_position,'literal':literal,'offset':offset})
        end_cursor=cursor
    return bytes(output),tokens,end_cursor,tail


@lru_cache(None)
def copy_options(position):
    """All initialized ring offsets and lengths matching the next target bytes."""
    options=[]
    for offset in range(4096):
        for k in range(min(18,len(TARGET)-position)):
            slot=(offset+k)%4096
            previous=(slot-4078)%4096
            value=TARGET[previous] if previous<position+k else (32 if slot<4078 else None)
            if value!=TARGET[position+k]:break
            if k>=2:options.append((offset,k+1))
    return tuple(options)


@lru_cache(None)
def minimum(position=0,bit=0):
    if position==len(TARGET):return 0
    flag=int(bit==0);next_bit=(bit+1)%8
    choices=[1+minimum(position+1,next_bit)]
    choices += [2+minimum(position+length,next_bit) for _,length in copy_options(position)]
    return flag+min(choices)


def plans(budget,position=0,bit=0):
    if position==len(TARGET):
        yield ();return
    flag=int(bit==0);next_bit=(bit+1)%8
    choices=[(None,1,1)]+[(offset,length,2) for offset,length in copy_options(position)]
    for offset,length,cost in choices:
        remaining=budget-flag-cost
        if remaining<minimum(position+length,next_bit):continue
        for rest in plans(remaining,position+length,next_bit):
            yield ((position,offset,length),)+rest


def encode(plan):
    raw=[];flag_positions=[]
    for i,(position,offset,length) in enumerate(plan):
        if i%8==0:flag_positions.append(len(raw));raw.append(0)
        if offset is None:
            raw[flag_positions[-1]] |= 1<<(i%8);raw.append(TARGET[position])
        else:
            raw.extend((offset%256,((offset//256)<<4)|(length-3)))
    return bytes(raw),flag_positions[-1]


@lru_cache(None)
def complete_inputs(size,require_u=False):
    """Enumerate all bounded plans, unused flag bits and legal incomplete tails."""
    answers=set()
    for plan in plans(size):
        raw,flag_position=encode(plan);bit=len(plan)%8;remaining=size-len(raw)
        if remaining>2:continue  # Every additional complete token would add output.
        # Only the final, partially used flag byte has unconstrained high bits.
        variants=(range(1<<(8-bit)) if bit else (0,))
        for high in variants:
            prefix=bytearray(raw)
            if bit:prefix[flag_position] |= high<<bit
            tails=[]
            if remaining==0:tails=[b'']
            elif bit==0:
                if remaining==1:tails=[bytes((flag,)) for flag in range(256)]
                else:tails=[bytes((flag,low)) for flag in range(0,256,2) for low in range(256)]
            elif remaining==1 and (prefix[flag_position]>>bit)&1==0:
                tails=[bytes((low,)) for low in range(256)]
            for tail in tails:
                candidate=bytes(prefix)+tail
                if require_u and candidate[11]!=ord('u'):continue
                require(execute(candidate)[0]==TARGET,'Bounded compression oracle produced an invalid input')
                answers.add(candidate)
    return frozenset(answers)


def binding(raw):
    return '\n'.join(f'[ all b : stream.byte | b.position = {i} => b.value = {value} ]'
                     for i,value in enumerate(raw))+'\n'


def fields(item):
    require('value' not in item,'Expected a structured object')
    return named(item.get('elements',[]))


def integer(item):
    require(type(item.get('value')) is int and not item.get('elements'),'Expected an integer attribute')
    return item['value']


def reference(item,targets):
    require(not item.get('elements') and item.get('value') in targets,'Invalid object reference')
    return targets[item['value']]


def weight(item,position):
    values=fields(item)
    require(set(values)=={'position','value'},'Bit weight fields changed')
    require(integer(values['position'])==position and integer(values['value'])==1<<position,
            'Bit weight differs')


def decode(instance,size,require_u=False):
    roots=named(instance['elements'])
    require(set(roots)=={'stream'}|{f'out{i}' for i in range(23)},'LZSS root structure changed')
    for i,expected in enumerate(TARGET):
        out=fields(roots[f'out{i}'])
        require(set(out)=={'position','value','ringHigh','ringLow'},'Target byte fields changed')
        require(tuple(integer(out[k]) for k in ('position','value','ringHigh','ringLow'))==
                (i,expected,(4078+i)%4096//256,(4078+i)%256),'Target byte or ring coordinate differs')
    stream=roots['stream'];require('value' not in stream,'Stream must be an object')
    children=stream.get('elements',[])
    byte_objects=[x for x in children if x['ident']=='byte']
    token_objects=[x for x in children if x['ident']=='token']
    rest=named([x for x in children if x['ident'] not in ('byte','token')])
    require(set(rest)=={'last','endCursor','nextBit','tail'},'Stream fields changed')
    require(len(byte_objects)==size,'Input byte count differs from driver')
    by_position={};byte_ids={}
    for item in byte_objects:
        values=fields(item);require(set(values)=={'position','value'},'Input byte fields changed')
        position,value=integer(values['position']),integer(values['value'])
        require(0<=position<size and position not in by_position and item['uid'] not in byte_ids,
                'Input byte positions or identities repeat')
        require(0<=value<=255,'Input value is not a byte')
        by_position[position]=value;byte_ids[item['uid']]=position
    raw=bytes(by_position[i] for i in range(size))
    require(not require_u or raw[11]==ord('u'),'Original second-driver side constraint was dropped')
    output,expected_tokens,end_cursor,tail=execute(raw)
    require(output==TARGET,'Source does not produce the full target')
    require(len(token_objects)==len(expected_tokens),'Complete token count differs')
    token_ids={};tokens={}
    for item in token_objects:
        values=fields(item);index=integer(values['index'])
        require(0<=index<len(expected_tokens) and index not in tokens and item['uid'] not in token_ids,
                'Token indices or identities repeat')
        tokens[index]=values;token_ids[item['uid']]=index
    for token in expected_tokens:
        i=token['index'];actual=tokens[i]
        numeric={'index','inPosition','outPosition','outputLength','consumed','flagPosition'}
        required=numeric|{'bit','flag','data','kind'}|({'predecessor'} if i else set())
        require(set(actual)==required,'Token fields changed')
        require(all(integer(actual[k])==token[k] for k in numeric),'Token cursor or length differs')
        weight(actual['bit'],i%8)
        require(reference(actual['flag'],byte_ids)==token['flagPosition'],'Wrong controlling flag byte')
        require(reference(actual['data'],byte_ids)==token['dataPosition'],'Wrong token data byte')
        if i:require(reference(actual['predecessor'],token_ids)==i-1,'Token chain is not sequential')
        kind=fields(actual['kind'])
        if token['literal']:
            require(set(kind)=={'literal'} and not fields(kind['literal']),'Expected a literal token')
        else:
            require(set(kind)=={'copy'},'Expected a copy token')
            copy=fields(kind['copy']);require(set(copy)=={'second','high','low'},'Copy fields changed')
            require(reference(copy['second'],byte_ids)==token['dataPosition']+1,'Wrong second copy byte')
            require((integer(copy['high']),integer(copy['low']))==divmod(token['offset'],256),
                    'Copy ring address differs')
    require(reference(rest['last'],token_ids)==len(tokens)-1,'Last-token link differs')
    require(integer(rest['endCursor'])==end_cursor,'Complete-token end cursor differs')
    weight(rest['nextBit'],len(tokens)%8)
    alternatives=fields(rest['tail']);require(set(alternatives)=={tail},'Incomplete-tail classification differs')
    branch=fields(alternatives[tail])
    if tail=='finalFlagAndPartialCopy':
        require(set(branch)=={'trailingFlag'} and reference(branch['trailingFlag'],byte_ids)==end_cursor,
                'Wrong trailing control byte')
    else:require(not branch,'Unexpected tail fields')
    return raw


def check_case(encoding,root,temporary,run):
    model=root/encoding['model'];size=encoding['lzss_size'];mode=encoding['lzss_case']
    require_u=encoding.get('lzss_require_u',False)
    expected=complete_inputs(size,require_u)
    header=f'//# OPTIONS --import="{model.as_posix()}"\n'
    def scenario(label,raw,cap=1,complete=False):
        path=Path(temporary)/(encoding['id']+'-'+label+'.cfr');path.write_text(header+binding(raw))
        return run(path,label,cap,complete)
    if mode=='complete':
        require(expected,'Use a consistency witness before a no-input proof')
        rows=run(model,'complete',max(len(expected)+1,encoding.get('enumeration_cap',128)),True)
        require({decode(row,size,require_u) for row in rows}==expected,'Complete source input set differs')
    elif mode=='minimum':
        require(size==14 and not expected and minimum()==15,'Independent minimum-size oracle differs')
        valid=root/encoding.get('lzss_consistency_model','lzss/input-15.cfr')
        path=Path(temporary)/(encoding['id']+'-consistency.cfr')
        path.write_text(f'//# OPTIONS --import="{valid.as_posix()}"\n'+binding(PRINTED15))
        rows=run(path,'consistency',1,False)
        require(len(rows)==1 and decode(rows[0],15)==PRINTED15,'Minimum proof lacks a valid consistency instance')
        require(not run(model,'too-short',1,True),'Fourteen-byte encoding contradicts the independent minimum')
        return
    elif mode=='synthesis':
        rows=run(model,'synthesis',1,False)
        require(len(rows)==1 and decode(rows[0],size,require_u) in expected,'Missing or invalid source input')
    else:
        require(mode=='witness','Unknown LZSS workload')
        raw=PRINTED16 if require_u else PRINTED15
        rows=scenario('printed',raw)
        require(len(rows)==1 and decode(rows[0],size,require_u)==raw,'Printed input did not reproduce')
    if size==15:
        require(not scenario('formatted-overflow',FORMATTED15,2,True),'The overlong prose-formatted output was accepted')
    elif require_u:
        padded=bytearray(PRINTED15+b'\0');padded[9]=1
        require(execute(padded)[0]==TARGET,'Side-constraint probe must otherwise decode correctly')
        require(not scenario('missing-u',padded,2,True),'Original input[11]=u constraint was dropped')
