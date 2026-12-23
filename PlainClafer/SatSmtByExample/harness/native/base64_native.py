"""Check the unchanged decoder on the defined successful-input family."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
from harness.problems.base64_decoder import ALPHABET, PREFIX, accepted
from harness.common import STUDY_ROOT, require


def source_length(count):
    require(type(count) is int and 0 <= count <= 31, 'Original input bounds changed')
    remaining = count
    while remaining > 4:
        remaining -= 4
    return ((count+3)//4)*3-((4-remaining)&3)


def check(path):
    text = path.read_text()
    table = re.search(r'pr2six\[256\]\s*=\s*\{(.*?)\};',text,re.S)
    require(table is not None, 'Original alphabet table is missing')
    numbers = list(map(int,re.findall(r'\b\d+\b',re.sub(r'/\*.*?\*/','',table.group(1),flags=re.S))))
    require(numbers == [ALPHABET.index(c) if c in ALPHABET else 64 for c in range(256)],
            'Original byte-to-sextet mapping differs')
    for assumption in ('char input[32]', 'uint8_t output[16+1]', 'input[31]==0',
                       'Base64decode(output, input)==16', 'output[i]==i'):
        require(assumption in text, 'Original driver assumptions changed')
    require([n for n in range(32) if source_length(n) == 16] == [22], 'Source return-length argument differs')
    data = json.loads((STUDY_ROOT/'base64-decoder/instances.json').read_text())['inputs']
    printed = re.search(r'object 0: hex : (.*?)\nobject 0: text:',
                        path.with_name('base64_EN.tex').read_text(),re.S)
    require(printed is not None, 'Published KLEE bytes are missing')
    raw = bytes.fromhex(''.join(printed.group(1).split()).removeprefix('0x'))
    require(raw == bytes(data['published']), 'Published raw input differs from fixture')
    for value in data.values():
        accepted(bytes(value))
    fixtures = ',\n'.join('{'+','.join(map(str,value))+'}' for value in data.values())
    body = '''
static int check_input(const unsigned char input[32]) {
    unsigned char output[17];
    memset(output,0xEE,sizeof output);
    if(Base64decode((char*)output,(const char*)input)!=16) return 1;
    for(int i=0;i<16;i++) if(output[i]!=i) return 2;
    return output[16]!=0;
}
int main(void) {
    const unsigned char fixtures[][32] = {FIXTURES};
    for(unsigned i=0;i<sizeof(fixtures)/sizeof(fixtures[0]);i++) if(check_input(fixtures[i])) return 10;
    // Observe the original function's writes safely, with enough capacity
    // for every prefix allowed by the input buffer. Compare the resulting
    // footprint with the original driver's 17-byte capacity separately.
    for(int n=0;n<=31;n++) {
        unsigned char probe[32]={0}, output[24];
        memset(probe,'A',n);
        memset(output,0xEE,sizeof output);
        int returned=Base64decode((char*)output,(const char*)probe);
        if(returned!=3*n/4) return 12;
        for(int i=0;i<24;i++) if(output[i]!=(i<=returned ? 0 : 0xEE)) return 13;
    }
    const char *alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    unsigned long checked=0;
    unsigned char input[32];
    for(int last=48;last<64;last++) for(int stop=0;stop<256;stop++) {
        if(pr2six[stop]<64) continue;
        for(int suffix=0;suffix<256;suffix++) {
            memcpy(input,"PREFIX",21);
            input[21]=alphabet[last]; input[22]=stop;
            for(int i=23;i<31;i++) input[i]=suffix;
            input[31]=0;
            if(check_input(input)) return 11;
            checked++;
        }
    }
    printf("%lu\\n",checked);
    return 0;
}
'''.replace('FIXTURES',fixtures).replace('PREFIX',PREFIX.decode())
    with tempfile.TemporaryDirectory(prefix='clafer-base64-c-') as temporary:
        root = Path(temporary)
        (root/'klee.h').write_text('#include <stdlib.h>\n#include <stddef.h>\n'
                                  'static void klee_make_symbolic(void*p,size_t n,const char*s){abort();}\n'
                                  'static void klee_assume(long n){abort();}\n'
                                  'static void klee_assert(long n){abort();}\n')
        (root/'check.c').write_text('#include <stdio.h>\n#define main source_main\n#include '
                                   +json.dumps(str(path.resolve()))+'\n#undef main\n'+body)
        subprocess.run(['cc','-std=c11','-O2','-I',str(root),str(root/'check.c'),'-o',str(root/'check')],
                       capture_output=True,text=True,check=True,timeout=30)
        result = subprocess.run([str(root/'check')],capture_output=True,text=True,check=True,timeout=30)
    require(int(result.stdout) == 16*192*256, 'Native input-family sample count differs')
    return {'case':'base64-decoder','status':'passed','uniform_suffix_inputs_checked':16*192*256,
            'fixtures_checked':len(data),'successful_alphabet_length':22,
            'capacity_prefixes_checked':32,
            'capacity_adaptation':'A separate 24-byte destination safely observes the unchanged function at every prefix length0..31. It writes floor(3*n/4)+1 bytes. Comparing that footprint with the original17-byte driver capacity identifies prefixes23..31 as too large; no overflowing driver execution is performed.',
            'adaptation':'Compile the unchanged decoder with the original 17-byte output capacity. Check every final-symbol/nonalphabet-stop combination and all uniform suffix values, plus all literal fixtures. KLEE and unsafe nonaccepting paths are not executed.',
            'source_argument':'Return length sixteen requires22 alphabet bytes. The first21 symbols are fixed; four low bits of the last sextet are discarded. Byte22 stops the scan and bytes23..30 are never read. These eight independent free bytes justify the full input-family count; mixed suffixes are not exhaustively executed.',
            'source_family_count':16*192*256**8}
