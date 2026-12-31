"""Compare the source date converters with Python's Gregorian calendar.

Printing is observed in memory. Faulty loops stop immediately before an invalid
table read; terminal inverse-query assertions become a reported hit. KLEE is
not executed, and source arithmetic and branch predicates remain unchanged.
"""
import ctypes
import json
from pathlib import Path
import re
import subprocess
import tempfile
from harness.common import require
from harness.problems.unix_time import expected, MAXIMUM


class Result(ctypes.Structure):
    _fields_ = [(key,ctypes.c_int) for key in
                ('fault','year','month','day','hour','minute','second','weekday','hit')]


PREAMBLE = r'''
#include <stdio.h>
#include <stdint.h>
#include <stdarg.h>
#include <string.h>
#include <time.h>
typedef struct { int fault,year,month,day,hour,minute,second,weekday,hit; } Result;
static Result observed;
static int capture(const char *format,...);
#define printf capture
#define main unused_source_main
'''

POSTAMBLE = r'''
#undef printf
#undef main
static int capture(const char *format,...) {
    static const char *months[] = {"January","February","March","April","May","June",
        "July","August","September","October","November","December"};
    static const char *days[] = {"Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"};
    va_list args; va_start(args,format);
    if (strcmp(format,"%04d-%s-%02d %02d:%02d:%02d\n")==0) {
        observed.year=va_arg(args,int);
        const char *name=va_arg(args,const char *);
        for (int i=0;i<12;i++) if(strcmp(name,months[i])==0) observed.month=i+1;
        observed.day=va_arg(args,int); observed.hour=va_arg(args,int);
        observed.minute=va_arg(args,int); observed.second=va_arg(args,int);
    } else if (strcmp(format,"week day: %s\n")==0) {
        const char *name=va_arg(args,const char *);
        for(int i=0;i<7;i++) if(strcmp(name,days[i])==0) observed.weekday=i;
    } else abort();
    va_end(args); return 0;
}
Result observe(uint32_t input) {
    memset(&observed,0xff,sizeof observed); observed.fault=0; observed.hit=0;
    decode_UNIX_time(input); return observed;
}
int time_bytes(void) { return sizeof(time_t); }
int ulong_bytes(void) { return sizeof(unsigned long); }
'''


def instrument(source,kind):
    require('uint32_t time;' in source, 'Driver must retain the complete unsigned 32-bit input')
    require('void decode_UNIX_time(const time_t time)' in source, 'Source conversion signature changed')
    require('((year) % 100) || !((year) % 400)' in source, 'Gregorian leap rule changed')
    table = re.search(r'const int _ytab\[2\]\[12\]\s*=\s*\{(.*?)\};',source,re.S)
    require(table is not None and list(map(int,re.findall(r'\d+',table[1]))) ==
            [31,28,31,30,31,30,31,31,30,31,30,31,31,29,31,30,31,30,31,31,30,31,30,31],
            'Source month table changed')
    loop = 'while (dayno >= _ytab[LEAPYEAR(year)][month])'
    require(source.count(loop)==1 and source.count('year = year - YEAR0;')==1, 'Source month flow changed')
    offset_before = source.index('year = year - YEAR0;') < source.index(loop)
    require(offset_before == (kind in ('buggy','array')), 'Year offset position changed')
    if kind in ('buggy','array'):
        source = source.replace(loop,'while (month < 12 && dayno >= _ytab[LEAPYEAR(year)][month])')
        end = source.index('}',source.index('while (month < 12'))+1
        source = source[:end]+'\nif (month == 12) { observed.fault=1; return; }\n'+source[end:]
    if kind in ('day','instant'):
        predicate = 'YEAR0+year==2022 && month==1 && dayno+1==22'
        require(predicate in source, 'Inverse query changed date')
        if kind=='instant':
            require('hour==22 && minutes==22 && seconds==22' in source, 'Inverse query changed clock')
        terminal = 'klee_assert(0);' if kind=='instant' else 'assert(0);'
        require(source.count(terminal)==1, 'Expected one terminal inverse-query assertion')
        source = source.replace(terminal,'observed.hit=1;')
    return source


def check(path):
    printed = [int(x) for x in re.findall(r'object 0: uint: (\d+)',path.with_name('UNIXdatetime_EN.tex').read_text())]
    require(printed == [978243712,978243712,1645488640,1645568542], 'Printed timestamp witnesses changed')
    counts = {}
    with tempfile.TemporaryDirectory(prefix='clafer-date-source-') as temporary:
        root=Path(temporary)
        (root/'klee.h').write_text('#include <stdlib.h>\n#include <stddef.h>\n'
                                 'static void klee_make_symbolic(void *p,size_t n,const char *s) { abort(); }\n'
                                 'static void klee_assert(int n) { if(!n) abort(); }\n')
        for kind,filename in [('fixed','klee_time1_fixed.c'),('buggy','klee_time1.c'),('array','klee_time2.c'),
                              ('day','klee_time3.c'),('instant','klee_time4.c')]:
            source=instrument(path.with_name(filename).read_text(),kind)
            c=root/(kind+'.c'); so=root/(kind+'.so')
            c.write_text(PREAMBLE+source+POSTAMBLE)
            subprocess.run(['cc','-std=c11','-O2','-shared','-fPIC','-I',str(root),str(c),'-o',str(so)],
                           capture_output=True,text=True,check=True,timeout=30)
            library=ctypes.CDLL(str(so));observe=library.observe
            observe.argtypes=[ctypes.c_uint32];observe.restype=Result
            require(library.time_bytes()>=8 and library.ulong_bytes()>=4,
                    'Native host cannot preserve the source driver unsigned range')
            calls=0

            def compare(t):
                nonlocal calls
                result=observe(t);calls+=1
                if kind in ('day','instant'):
                    hit=(t//86400==19045) if kind=='day' else (t==1645568542)
                    require(result.hit==hit, 'Original inverse predicate differs')
                    return
                oracle=expected(t,kind!='fixed')
                require(result.fault == (oracle['month'] is None), 'First invalid source read differs')
                if result.fault:
                    return
                h,c=divmod(t%86400,3600);m,s=divmod(c,60)
                require((result.year,result.month,result.day,result.weekday)==
                        tuple(oracle[k] for k in ('year','month','day','weekday')),
                        'Native calendar differs from independent date oracle')
                require((result.hour,result.minute,result.second)==(h,m,s), 'Native clock differs')

            for day in range(49711):
                compare(day*86400)
            if kind in ('day','instant'):
                for clock in range(86400):
                    compare(19045*86400+clock)
            else:
                for day in (0,789,11015,11016,11321,11322,19045,47540,49710):
                    for clock in (0,1,59,60,3599,3600,22912,23295,86399):
                        if day*86400+clock<=MAXIMUM:
                            compare(day*86400+clock)
                compare(MAXIMUM)
            counts[kind]=calls
    return {'case':'unix-time','status':'passed','source_calls':counts,
            'adaptation':'The corrected converter is observed through its printf calls. Both faulty sources stop before the first invalid month-table read. Inverse-query terminal assertions report a hit. All 49711 UTC day boundaries and every clock value on the inverse target day are checked, plus clock and uint32 endpoints; KLEE and the complete 2^32 timestamp set are not executed.'}
