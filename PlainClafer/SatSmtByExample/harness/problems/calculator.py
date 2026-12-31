"""Independent integer results for the source's three-token binary sublanguage."""
from pathlib import Path
from harness.common import named, require

OPERATORS = {'add':'+','subtract':'-','multiply':'*','divide':'/','remainder':'%'}


def result(a,op,b):
    if op in '/%' and b==0:return None
    return {'+':lambda:a+b,'-':lambda:a-b,'*':lambda:a*b,
            '/':lambda:a//b,'%':lambda:a%b}[op]()


def expected(op=None):
    return {(bytes((48+a,ord(symbol),48+b,0)),result(a,symbol,b))
            for a in range(10) for b in range(10) for symbol in OPERATORS.values()
            if op is None or (symbol==op and b==0)}


def integer(item):
    require(type(item.get('value')) is int and not item.get('elements'), 'Expected an integer attribute')
    return item['value']


def group(item):
    require('value' not in item, 'Expected a feature group')
    return named(item.get('elements',[]))


def decode(instance):
    roots=named(instance['elements'])
    require(set(roots)=={'expression'},'Expression root changed')
    fields=group(roots['expression'])
    require(set(fields)=={'left','right','operator','input','outcome'},'Expression structure changed')
    a,b=integer(fields['left']),integer(fields['right'])
    require(0<=a<=9 and 0<=b<=9,'Operands must be single digits')
    operators=group(fields['operator'])
    require(len(operators)==1 and set(operators)<=set(OPERATORS),'Expected one operator feature')
    name,item=next(iter(operators.items()))
    require(not group(item),'Operator feature must be empty')
    op=OPERATORS[name]
    inputs=group(fields['input'])
    require(set(inputs)=={'first','middle','last','terminator'},'Source input changed')
    values=[integer(inputs[k]) for k in ('first','middle','last','terminator')]
    require(values==[48+a,ord(op),48+b,0],'Four input bytes disagree with expression')
    outcome=group(fields['outcome']);answer=result(a,op,b)
    if answer is None:
        require(set(outcome)=={'zeroDivisor'} and not group(outcome['zeroDivisor']),
                'Undefined division/remainder must have an explicit error outcome')
    else:
        require(set(outcome)=={'value'} and integer(outcome['value'])==answer,'Integer result differs')
    return bytes(values),answer


def check_case(encoding,root,temporary,run):
    op=encoding.get('calculator_operator')
    wanted=expected(op)
    rows=run(root/encoding['model'],'complete',len(wanted)+1,True)
    require({decode(row) for row in rows}==wanted,'Complete binary expression set differs')
    model=root/encoding['model']
    header=f'//# OPTIONS --import="{model.as_posix()}"\n'
    def scenario(label,text):
        path=Path(temporary)/(encoding['id']+'-'+label+'.cfr');path.write_text(header+text)
        return run(path,label,2,True)
    if op:
        rows=scenario('printed','[ expression.left = 5 ]\n')
        require(len(rows)==1 and decode(rows[0])==(('5'+op+'0\0').encode(),None),'Printed fault differs')
        require(not scenario('nonzero','[ expression.right = 1 ]\n'),'Nonzero divisor accepted as a fault')
    else:
        require(not scenario('lost-error','[ expression.left = 5 && expression.right = 0 ]\n'
                            '[ expression.operator.divide && expression.outcome.value ]\n'),
                'Undefined division gained an arithmetic result')
