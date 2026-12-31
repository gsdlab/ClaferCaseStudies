"""Fixed target and input-size configurations for the original LZSS decoder."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness.problems.lzss import copy_options

TARGET = b'Buffalo buffalo Buffalo'


def copy_ranges():
    """Each matching offset admits every length from three to its maximum."""
    result=[]
    for position in range(len(TARGET)):
        matches={}
        for offset,length in copy_options(position):
            matches.setdefault(offset,set()).add(length)
        for offset,lengths in sorted(matches.items()):
            maximum=max(lengths)
            assert lengths==set(range(3,maximum+1))
            result.append((position,offset,maximum))
    return result


def table_stream():
    """Retain the stream structure; specialize only the fixed-target copy test."""
    source=Path(__file__).with_name('stream.cfr').read_text()
    start=source.index('        // A copied byte reads')
    end=source.index('  [ all disj a; b : token',start)
    choices=[f'(outPosition = {p} && high = {o//256} && low = {o%256} && outputLength <= {n})'
             for p,o,n in copy_ranges()]
    replacement=('        // Generated complete copy ranges for this fixed target.\n'
                 '        // All offsets and lengths were checked, including overlap.\n'
                 '        [ '+'\n          || '.join(choices)+' ]\n')
    return source[:start]+replacement+source[end:]


def models():
    lines=['//# OPTIONS --minint=0 --maxint=300',
           'abstract TargetByte','  position -> integer','  value -> integer',
           '  ringHigh -> integer','  ringLow -> integer',
           '  [ ringHigh = (if position < 18 then 15 else 0) ]',
           '  [ ringLow = (if position < 18 then 238 + position else position - 18) ]']
    for index,value in enumerate(TARGET):
        lines += [f'out{index} : TargetByte',f'  [ position = {index} && value = {value} ]']
    result={'target.cfr':'\n'.join(lines)+'\n','table-stream.cfr':table_stream()}
    for size in (14,15,16):
        text=f'//# OPTIONS --import=stream.cfr\nstream : EncodedStream\n  [ #byte = {size} ]\n'
        if size==16:
            text+='  // The second source driver fixes input[11] to ASCII u.\n'
            text+='  [ all b : byte | b.position = 11 => b.value = 117 ]\n'
        result[f'input-{size}.cfr']=text
        result[f'table-input-{size}.cfr']=text.replace('stream.cfr','table-stream.cfr')
    return result


if __name__ == '__main__':
    for name,text in models().items():
        Path(__file__).with_name(name).write_text(text)
