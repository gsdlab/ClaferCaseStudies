"""Independent calendar oracle and strict source-profile checks."""
import calendar
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from harness.common import named, require

EPOCH = datetime(1970,1,1,tzinfo=timezone.utc)
NAMES = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
LENGTHS = (31,28,31,30,31,30,31,31,30,31,30,31)
MAXIMUM = 2**32-1


def expected(timestamp, buggy=False):
    require(type(timestamp) is int and 0 <= timestamp <= MAXIMUM, 'Timestamp outside uint32')
    actual = EPOCH+timedelta(seconds=timestamp)
    ordinal = (actual.date()-date(actual.year,1,1)).days
    used_year = actual.year-1900 if buggy else actual.year
    remaining = ordinal
    for month in range(1,13):
        length = calendar.monthrange(used_year,month)[1]
        if remaining < length:
            break
        remaining -= length
    else:
        month = None
    return {'year':actual.year,'yearStart':(date(actual.year,1,1)-EPOCH.date()).days,
            'dayOfYear':ordinal,'weekday':(actual.weekday()+1)%7,
            'leap':calendar.isleap(actual.year),'monthLeap':calendar.isleap(used_year),
            'monthYear':used_year,'month':month,'day':remaining+1 if month else None}


def integer(element):
    require(type(element.get('value')) is int and not element.get('elements'), 'Expected a plain integer')
    return element['value']


def flag(fields,key):
    if key in fields:
        require('value' not in fields[key] and not fields[key].get('elements'), 'Expected a presence flag')
    return key in fields


def decode(instance,buggy=False,representation='ordinal'):
    roots = named(instance['elements'])
    require(set(roots) == set(NAMES)|{'conversion'}, 'Calendar root structure changed')
    months = {}
    start = 0
    for i,name in enumerate(NAMES):
        item = roots[name]
        require('value' not in item, 'Month is a catalogue object')
        fields = named(item.get('elements',[]))
        required = {'number','start','length'} | ({'afterFebruary'} if i>1 else set()) | ({'february'} if i==1 else set())
        require(set(fields) == required, 'Month catalogue fields differ')
        require(tuple(integer(fields[k]) for k in ('number','start','length')) == (i,start,LENGTHS[i]),
                'Month catalogue constants differ')
        flag(fields,'afterFebruary'); flag(fields,'february')
        require(item['uid'] not in months, 'Repeated month identity')
        months[item['uid']] = i+1
        start += LENGTHS[i]
    conversion = roots['conversion']
    require('value' not in conversion, 'Conversion must be an object')
    fields = named(conversion.get('elements',[]))
    require(representation in ('ordinal','split'), 'Unknown epoch-day representation')
    required = {'hour','minute','second','dayOfYear','weekday','outcome'}
    required |= ({'dayNumber','year','yearStart','monthYear'} if representation=='ordinal' else
                 {'dayBlock','dayRemainder','yearOffset','leapsBefore'})
    allowed = required|{'leap','monthLeap'}|({'faulty'} if representation=='split' else set())
    require(required <= set(fields) <= allowed, 'Calendar fields changed')
    values = {k:integer(v) for k,v in fields.items() if k in required-{'outcome'}}
    h,m,s = (values[k] for k in ('hour','minute','second'))
    if representation=='ordinal':
        d=values['dayNumber']
    else:
        block,remainder=values['dayBlock'],values['dayRemainder']
        require(0<=block<=136 and 0<=remainder<365, 'Invalid split epoch day')
        d=365*block+remainder
        require(flag(fields,'faulty') == buggy, 'Source variant flag differs')
    require(0<=d<=49710 and 0<=h<24 and 0<=m<60 and 0<=s<60, 'Invalid time components')
    timestamp = 86400*d+3600*h+60*m+s
    oracle = expected(timestamp,buggy)
    for k in (('year','yearStart','dayOfYear','weekday','monthYear') if representation=='ordinal'
              else ('dayOfYear','weekday')):
        require(values[k] == oracle[k], f'Calendar field {k} differs')
    if representation=='split':
        require(values['yearOffset']==oracle['year']-1900, 'Year offset differs')
        require(values['leapsBefore']==oracle['yearStart']-365*(oracle['year']-1970), 'Leap-day count differs')
    for k in ('leap','monthLeap'):
        require(flag(fields,k) == oracle[k], f'Leap-year flag {k} differs')
    outcome = fields['outcome']
    require('value' not in outcome, 'Outcome must be a group')
    choices = named(outcome.get('elements',[]))
    if oracle['month'] is None:
        require(set(choices) == {'invalidMonth'}, 'First invalid table read was not exposed')
        flag(choices,'invalidMonth')
    else:
        require(set(choices) == {'date'} and 'value' not in choices['date'], 'Expected a defined date')
        parts = named(choices['date'].get('elements',[]))
        require(set(parts) == {'month','day','start','length'}, 'Date fields changed')
        ref = parts['month']
        require(not ref.get('elements') and ref.get('value') in months, 'Invalid month reference')
        month = months[ref['value']]
        require(month == oracle['month'] and integer(parts['day']) == oracle['day'], 'Decoded source date differs')
        require(integer(parts['length']) == calendar.monthrange(oracle['monthYear'],month)[1], 'Month length differs')
        require(integer(parts['start']) == oracle['dayOfYear']-oracle['day']+1, 'Month start differs')
    return timestamp,oracle


def binding(timestamp,representation='ordinal'):
    d,c = divmod(timestamp,86400); h,c = divmod(c,3600); m,s = divmod(c,60)
    parts = {'hour':h,'minute':m,'second':s}
    if representation=='ordinal':
        parts['dayNumber']=d
    else:
        parts.update(dayBlock=d//365,dayRemainder=d%365)
    return '\n'.join(f'[ conversion.{k} = {v} ]' for k,v in parts.items())+'\n'


def check_case(encoding,root,temporary,run):
    model = root/encoding['model']
    mode = encoding['time_case']
    buggy = mode in ('bug-days','bug-witnesses')
    representation = encoding.get('time_representation','ordinal')
    bind = lambda t: binding(t,representation)
    read = lambda row: decode(row,buggy,representation)
    header = f'//# OPTIONS --import="{model.as_posix()}"\n'

    def scenario(label,constraints,cap=1,complete=False):
        path = Path(temporary)/(encoding['id']+'-'+label+'.cfr')
        path.write_text(header+constraints)
        return run(path,label,cap,complete)

    if mode in ('fixed-witnesses','bug-witnesses'):
        stamps = [0,978243712,1645488640,1645568542,MAXIMUM]
        for year in (1972,2000,2100):
            for month,day in ((2,28),(3,1),(12,31)):
                stamps.append(int((datetime(year,month,day,tzinfo=timezone.utc)-EPOCH).total_seconds()))
        stamps.append(int((datetime(2000,2,29,tzinfo=timezone.utc)-EPOCH).total_seconds()))
        for t in stamps:
            rows = scenario('timestamp-'+str(t),bind(t),2,True)
            require(len(rows)==1 and read(rows[0])[0]==t, 'Timestamp witness did not reproduce uniquely')
    elif mode == 'bug-days':
        rows = scenario('invalid-days','[ conversion.hour = 0 && conversion.minute = 0 && conversion.second = 0 ]\n'
                        '[ conversion.outcome.invalidMonth ]\n',3,True)
        actual = {read(row)[0]//86400 for row in rows}
        require(actual == {11322}, 'Complete projected invalid-day set differs')
    elif mode == 'fixed-safety':
        rows = run(model,'consistency',1,False)
        require(len(rows)==1, 'Corrected calendar has no consistency witness')
        read(rows[0])
        require(not scenario('invalid-read','[ conversion.outcome.invalidMonth ]\n',2,True),
                'Corrected source can read an invalid month')
    elif mode in ('day','instant'):
        rows = run(model,'inverse',2 if mode=='instant' else 1,mode=='instant')
        require(len(rows)==1, 'Inverse date requires a result')
        t,_ = read(rows[0])
        require(t//86400==19045 and (mode=='day' or t==1645568542), 'Inverse target differs')
        printed = 1645488640 if mode=='day' else 1645568542
        rows = scenario('printed',bind(printed),2,True)
        require(len(rows)==1 and read(rows[0])[0]==printed, 'Printed inverse witness differs')
        outside = ('conversion.dayNumber != 19045' if representation=='ordinal' else
                   'conversion.dayBlock != 52 || conversion.dayRemainder != 65')
        require(not scenario('outside-day','[ '+outside+' ]\n',2,True),
                'Inverse date accepts a different UTC day')
        if mode == 'day':
            for clock in (0,86399):
                t=19045*86400+clock
                rows=scenario('clock-'+str(clock),bind(t),2,True)
                require(len(rows)==1 and read(rows[0])[0]==t, 'Time of day was accidentally fixed')
    else:
        raise ValueError('Unknown UNIX time workload')
    require(not scenario('beyond-uint32',bind(MAXIMUM+1),2,True), 'Upper driver bound was dropped')
