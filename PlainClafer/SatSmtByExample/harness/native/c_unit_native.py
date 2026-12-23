"""Execute original pure C functions; symbolic KLEE entry points are not run."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
from harness.common import require
from harness.problems.html_color import PRINTED, classify, route, ROUTES
from harness.problems.c_strcmp import expected


def check(kind, path):
    text = path.read_text()
    if kind == 'html-color':
        require('HTML_color(uint8_t R, uint8_t G, uint8_t B)' in text, 'Original unsigned-byte signature changed')
        printed = [int(x,16) for x in re.findall(r'object [012]: hex : (0x[0-9a-f]+)',
                                                path.with_name('color_EN.tex').read_text())]
        require(tuple(tuple(printed[i:i+3]) for i in range(0,len(printed),3)) == PRINTED,
                'Published KLEE color witnesses changed')
        body = r'''
int main(void) {
    unsigned long counts[7] = {0}, paths[8] = {0};
    for (unsigned r=0; r<256; r++) for (unsigned g=0; g<256; g++) for (unsigned b=0; b<256; b++) {
        int actual = HTML_color(r,g,b);
        int expected = (r==0 && g==0 && b==0) ? 1 : (r==255 && g==0 && b==0) ? 2 :
            (r==0 && g==255 && b==0) ? 3 : (r==0 && g==0 && b==255) ? 4 :
            (r%17==0 && g%17==0 && b%17==0) ? 5 : 6;
        if (actual != expected) return 10;
        counts[actual]++;
        int branch = actual<6 ? actual-1 : r%17 ? 5 : g%17 ? 6 : 7;
        paths[branch]++;
    }
    for (int i=1;i<=6;i++) printf("%lu ",counts[i]);
    printf("\n");
    for (int i=0;i<8;i++) printf("%lu ",paths[i]);
    printf("\n");
    return 0;
}
'''
    else:
        require(kind == 'c-strcmp', 'Unknown C unit example')
        for token in ('char input1[2]', 'char input2[2]', "input1[0]>='a'", "input1[0]<='z'",
                      "input2[0]>='a'", "input2[0]<='z'", 'input1[1]==0', 'input2[1]==0'):
            require(token in text, 'Original string driver assumptions changed')
        body = r'''
int main(void) {
    for (int a=97;a<=122;a++) for (int b=97;b<=122;b++) {
        char left[2] = {(char)a,0}, right[2] = {(char)b,0};
        printf("%d %d %d\n",a,b,my_strcmp(left,right));
    }
    return 0;
}
'''
    with tempfile.TemporaryDirectory(prefix='clafer-book-c-') as temporary:
        root = Path(temporary)
        (root/'klee.h').write_text('#include <stdlib.h>\n#include <stddef.h>\n'
                                  'static void klee_make_symbolic(void *p,size_t n,const char *s) { abort(); }\n'
                                  'static void klee_assume(long n) { abort(); }\n')
        (root/'check.c').write_text('#include <stdio.h>\n#define main source_main\n#include '
                                   +json.dumps(str(path.resolve()))+'\n#undef main\n'+body)
        subprocess.run(['cc','-std=c11','-O2','-I',str(root),str(root/'check.c'),'-o',str(root/'check')],
                       capture_output=True,text=True,check=True,timeout=30)
        process = subprocess.run([str(root/'check')],capture_output=True,text=True,check=True,timeout=30)
    if kind == 'html-color':
        counts, paths = (list(map(int,line.split())) for line in process.stdout.splitlines())
        require(counts == [1,1,1,1,16**3-4,256**3-16**3], 'Native color outcome counts differ')
        require(paths == [1,1,1,1,4092,240*256**2,16*240*256,16**2*240], 'Native short-circuit partition differs')
        require({route(rgb) for rgb in PRINTED} == set(ROUTES), 'Published tests miss a classifier route')
        return {'case':kind,'status':'passed','inputs_checked':256**3,'outcome_counts':counts,
                'semantic_route_counts':dict(zip(ROUTES,paths)),
                'adaptation':'Compile the original C function and exhaust all unsigned-byte triples against the independent divisibility formula. Read all published KLEE witnesses. Counts describe the eight semantic classifier routes, not a rerun of KLEE or its LLVM path enumeration.'}
    actual = {tuple(map(int,line.split())) for line in process.stdout.splitlines()}
    require(len(process.stdout.splitlines()) == 676 and actual == expected(), 'Native bounded comparison set differs')
    return {'case':kind,'status':'passed','inputs_checked':len(actual),
            'adaptation':'Compile the unchanged custom C comparison and execute every pair of inputs allowed by its driver. KLEE and general unbounded string inputs are not executed.'}
