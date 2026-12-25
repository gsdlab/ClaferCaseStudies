"""Generate the two published divisor choices and their classifier queries."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from harness.problems.fixed_point import classifier_constraint


def generated():
    result = {}
    for divisor in (2, 3):
        name = f'equation-{divisor}'
        result[name+'-base.cfr'] = f'''//# OPTIONS --import=divide.cfr
// SSBE 4.14, exercise 2: Q8.8 one is 256 in the original word.
x : Word
shifted : Word
leftDivision : Division
rightDivision : Division
[ shifted.whole.dref = (x.whole.dref + 255) % 256 ]
[ shifted.fraction.dref = x.fraction.dref ]
[ leftDivision.inputWhole.dref = shifted.whole.dref ]
[ leftDivision.inputFraction.dref = shifted.fraction.dref ]
[ rightDivision.inputWhole.dref = x.whole.dref ]
[ rightDivision.inputFraction.dref = x.fraction.dref ]
[ leftDivision.divisor.dref = {divisor} && rightDivision.divisor.dref = {divisor} ]
'''
        relation = 'leftDivision.output.ceilingWhole.dref = rightDivision.output.whole.dref'
        classification = classifier_constraint(divisor)
        result[name+'.cfr'] = f'//# OPTIONS --import={name}-base.cfr\n[ {relation} ]\n'
        result[name+'-compact.cfr'] = ('//# OPTIONS --import=word.cfr\n'
                                      '// Derived full-word classifier; compare with the original relation.\n'
                                      f'x : Word\n[ {classification} ]\n')
        result[name+'-equivalence.cfr'] = (f'//# OPTIONS --import={name}-base.cfr\n'
                                          f'[ !(({relation}) <=> ({classification})) ]\n')
    return result


if __name__ == '__main__':
    for name, text in generated().items():
        (ROOT/name).write_text(text)
