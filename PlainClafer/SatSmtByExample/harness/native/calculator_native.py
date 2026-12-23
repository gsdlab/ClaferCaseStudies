"""Observe the source interpreter, stopping at faults and its nonadvancing loop."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
from harness.common import require


def check(path):
    source=path.read_text()
    require('#define BUFSIZE 4' in source and 'input[BUFSIZE-1]==0' in source,
            'Original four-byte driver changed')
    printed=path.with_name('calc_EN.tex').read_text()
    require("b'5/0\\x00'" in printed and "b'5%0\\x00'" in printed, 'Printed fault inputs changed')
    replacements={
        'char rt=input[input_idx];':'if (input_idx < 0 || input_idx >= BUFSIZE) stop_at(6);\n    char rt=input[input_idx];',
        'buf[n++] = ch;':'if (n < 0 || n >= BUFSIZE-1) stop_at(7);\n    buf[n++] = ch;',
        'rtn /= factor();':'{ int divisor=factor(); if(divisor==0) stop_at(3); rtn /= divisor; }',
        'rtn %= factor();':'{ int divisor=factor(); if(divisor==0) stop_at(4); rtn %= divisor; }',
        'while (look_ahead == ADD_OP)\n    {':'while (look_ahead == ADD_OP)\n    {\n        if(buf[0]==\'^\') stop_at(8);',
    }
    for old,new in replacements.items():
        require(source.count(old)==1,'Source scanner/evaluator flow changed')
        source=source.replace(old,new)
    require(source.count('isdigit (ch)')==2,'Source digit tests changed')
    source=source.replace('isdigit (ch)','checked_digit(ch)')
    preamble=r'''
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <ctype.h>
#include <setjmp.h>
#include <limits.h>
static jmp_buf resume;
static int classification;
static void stop_at(int kind) { classification=kind; longjmp(resume,1); }
static void source_exit(int code) { stop_at(code ? 2 : 1); }
static int checked_digit(int c) {
    if(c<0 && c!=EOF) stop_at(5);
    return isdigit(c);
}
#define exit source_exit
#define main unused_source_main
'''
    body=r'''
#undef main
#undef exit
static int evaluate(unsigned a,unsigned b,unsigned c,int *value) {
    input[0]=(char)a; input[1]=(char)b; input[2]=(char)c; input[3]=0;
    input_idx=0; n=0; ch=0; look_ahead=END_INPUT; classification=0;
    if(setjmp(resume)==0) { init(); *value=expr(); }
    return classification;
}
int main(void) {
    if(CHAR_BIT!=8 || INT_MAX<32767) return 40;
    unsigned long counts[9]={0};
    for(unsigned a=0;a<256;a++) for(unsigned b=0;b<256;b++) for(unsigned c=0;c<256;c++) {
        int value=0;
        int kind=evaluate(a,b,c,&value); counts[kind]++;
        int division=a>='0' && a<='9' && b=='/' && c=='0';
        int remainder=a>='0' && a<='9' && b=='%' && c=='0';
        if((kind==3)!=division || (kind==4)!=remainder) return 41;
        if(a>='0' && a<='9' && c>='0' && c<='9') {
            int x=a-'0',y=c-'0',expected=0;
            switch(b) {
                case '+':expected=x+y;break;
                case '-':expected=x-y;break;
                case '*':expected=x*y;break;
                case '/':if(!y) continue; expected=x/y;break;
                case '%':if(!y) continue; expected=x%y;break;
                default:continue;
            }
            if(kind || value!=expected) return 42;
        }
    }
    for(int i=0;i<9;i++) printf("%lu ",counts[i]);
    printf("\n"); return 0;
}
'''
    with tempfile.TemporaryDirectory(prefix='clafer-calculator-source-') as temporary:
        root=Path(temporary)
        (root/'klee.h').write_text('#include <stddef.h>\n'
                                 'static void klee_make_symbolic(void *p,size_t n,const char *s) { abort(); }\n'
                                 'static void klee_assume(int n) { abort(); }\n')
        (root/'check.c').write_text(preamble+source+body)
        subprocess.run(['cc','-std=c11','-O2','-I',str(root),str(root/'check.c'),'-o',str(root/'check')],
                       capture_output=True,text=True,check=True,timeout=30)
        process=subprocess.run([str(root/'check')],capture_output=True,text=True,check=True,timeout=60)
    counts=list(map(int,process.stdout.split()))
    require(len(counts)==9 and sum(counts)==256**3 and counts[3:5]==[10,10],
            'Full input-space error observations differ')
    return {'case':'calculator','status':'passed','inputs_checked':256**3,
            'observation_counts':dict(zip(('returned','exit-zero','exit-nonzero','division-by-zero',
                                          'remainder-by-zero','invalid-ctype-argument','input-boundary',
                                          'token-boundary','nonadvancing-caret-loop'),counts)),
            'adaptation':'Execute the source scanner/parser for every four-byte driver input (final byte NUL). Trap exits, stop before invalid ctype arguments, array accesses and zero division/remainder, and detect the unchanged caret loop that cannot advance. Compare all 500 binary expressions and the complete 20 division/remainder fault inputs. No KLEE execution or behavior after undefined operations is claimed.'}
