"""Replay complete bounded oracle sets through the unchanged source decoder."""
import ast
import ctypes
import json
from pathlib import Path
import re
import subprocess
import tempfile
from harness.common import require
from harness.problems.lzss import TARGET,PRINTED15,PRINTED16,FORMATTED15,complete_inputs,execute,minimum


def check(path):
    original=path.read_text();second=path.with_name('klee_lzss2.c').read_text()
    section=path.with_name('LZSS_EN.tex').read_text()
    printed=[bytes.fromhex(x[2:]) for x in re.findall(r'object 0: hex : (0x[0-9a-f]+)',section)]
    require(printed==[PRINTED15,PRINTED16],'Printed compressed inputs changed')
    line=next(line for line in section.splitlines() if line.startswith('"\\xff"'))
    require(ast.literal_eval(line).encode('latin1')==FORMATTED15,'Formatted C-string variant changed')
    for text,size in ((original,15),(second,16)):
        require(re.findall(r'^#define COMPRESSED_LEN (\d+)$',text,re.M)==[str(size)],'Original source input size changed')
        require('#define PLAIN_TEXT "Buffalo buffalo Buffalo"' in text and
                '#define PLAIN_TEXT_LEN strlen(PLAIN_TEXT)' in text,'Original output target/capacity changed')
    require("klee_assume(input[11]=='u');" in second,'Second driver side constraint changed')
    prefix='// https://en.wikipedia.org/wiki/Buffalo'
    require(original.split(prefix)[0]==second.split(prefix)[0],'The source decoder variants now differ')
    require(minimum()==15 and not complete_inputs(14),'Minimum compressed-size oracle changed')
    groups={'source-15':complete_inputs(15),'source-16-with-u':complete_inputs(16,True),
            'diagnostic-16-unconstrained':complete_inputs(16)}
    candidates=set().union(*groups.values())|{FORMATTED15}
    preamble=('#include <stdlib.h>\n#include <stddef.h>\n'
              'void klee_make_symbolic(void *p,size_t n,const char *s) { abort(); }\n'
              'void klee_assume(int n) { abort(); }\nvoid klee_assert(int n) { abort(); }\n'
              '#define main unused_source_main\n')
    with tempfile.TemporaryDirectory(prefix='clafer-lzss-source-') as temporary:
        root=Path(temporary);c=root/'decoder.c';library_path=root/'decoder.so'
        c.write_text(preamble+'#include '+json.dumps(str(path.resolve()))+'\n')
        subprocess.run(['cc','-std=c11','-O2','-shared','-fPIC',str(c),'-o',str(library_path)],
                       capture_output=True,text=True,check=True,timeout=30)
        library=ctypes.CDLL(str(library_path));decode=library.decompress_lzss
        decode.argtypes=[ctypes.POINTER(ctypes.c_ubyte),ctypes.POINTER(ctypes.c_ubyte),ctypes.c_uint32]
        decode.restype=ctypes.c_int
        for raw in candidates:
            oracle=execute(raw,512)[0]  # Also checks that every ring read is initialized.
            data=(ctypes.c_ubyte*len(raw))(*raw)
            output=(ctypes.c_ubyte*512)(*([0xcc]*512))
            length=decode(output,data,len(raw))
            require(length==len(oracle) and bytes(output[:length])==oracle,'Native decompressor differs')
            require(all(v==0xcc for v in output[length:]),'Unexpected native write footprint')
            require(oracle==(TARGET+b' ' if raw==FORMATTED15 else TARGET),'Unexpected target or prose-variant output')
    return {'case':'lzss','status':'passed','minimum_complete_bytes':15,
            'input_counts':{name:len(values) for name,values in groups.items()},
            'formatted_variant_written':24,'source_destination_capacity':23,
            'adaptation':'The unchanged decoder reproduces all bounded oracle inputs, including unused flag bits and incomplete-copy tails. A larger safe destination observes write footprints and exposes the prose variant\'s extra byte; independent ring simulation rules out uninitialized reads before native calls. The sixteen-byte unconstrained set is an explicit diagnostic beyond the second driver\'s input[11]=u condition. KLEE and executions after undefined accesses are not claimed.'}
