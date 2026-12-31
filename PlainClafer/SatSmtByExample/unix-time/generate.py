"""Month catalogue and source-specific configurations for section 18.4."""
from pathlib import Path


def models():
    names = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
    lengths = (31,28,31,30,31,30,31,31,30,31,30,31)
    table = ['//# OPTIONS --minint=0 --maxint=600',
             '// Gregorian month offsets before a possible leap day.',
             'abstract Month', '  number -> integer', '  start -> integer',
             '  length -> integer', '  afterFebruary ?', '  february ?']
    start = 0
    for i,(name,length) in enumerate(zip(names,lengths)):
        table += [f'{name} : Month',f'  [ number = {i} && start = {start} && length = {length} ]',
                  f'  [ {"" if i>1 else "no "}afterFebruary ]',
                  f'  [ {"" if i==1 else "no "}february ]']
        start += length
    result = {'months.cfr':'\n'.join(table)+'\n'}
    for mode in ('fixed','buggy'):
        result[mode+'.cfr'] = ('//# OPTIONS --import=calendar.cfr\n'
                             'conversion : Calendar\n'
                             f'  [ monthYear = year{" - 1900" if mode=="buggy" else ""} ]\n')
        result['split-'+mode+'.cfr'] = ('//# OPTIONS --import=split-calendar.cfr\n'
                                      'conversion : Calendar\n'
                                      f'  [ {"" if mode=="buggy" else "no "}faulty ]\n')
    result['day.cfr'] = ('//# OPTIONS --import=fixed.cfr\n'
                        '[ conversion.year = 2022 && conversion.outcome.date.month = feb ]\n'
                        '[ conversion.outcome.date.day = 22 ]\n')
    result['instant.cfr'] = ('//# OPTIONS --import=day.cfr\n'
                            '[ conversion.hour = 22 && conversion.minute = 22 && conversion.second = 22 ]\n')
    result['split-day.cfr'] = ('//# OPTIONS --import=split-fixed.cfr\n'
                              '[ conversion.yearOffset = 122 && conversion.outcome.date.month = feb ]\n'
                              '[ conversion.outcome.date.day = 22 ]\n')
    result['split-instant.cfr'] = ('//# OPTIONS --import=split-day.cfr\n'
                                  '[ conversion.hour = 22 && conversion.minute = 22 && conversion.second = 22 ]\n')
    return result


if __name__ == '__main__':
    for name,text in models().items():
        Path(__file__).with_name(name).write_text(text)
