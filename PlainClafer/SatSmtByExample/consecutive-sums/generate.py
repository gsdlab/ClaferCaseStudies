"""Generate arithmetic and set encodings of positive consecutive sums."""
from math import isqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def generated():
    result = {}
    for target in (15, 1050):
        maximum = (isqrt(1+8*target)-1)//2
        # A positive run has first <= target/length. Under that guard the
        # product is <= 2*target + length*(length-1), without relying on the
        # product equality itself to rule out wrapped solutions.
        bound = 2*target+maximum*(maximum-1)
        result[f'arithmetic-{target}.cfr'] = f'''//# OPTIONS --minint=0 --maxint={bound}
// SSBE 3.13: include the one-term representation required by the prose.
first -> integer
  [ this >= 1 && this <= {target} ]
terms -> integer
  [ this >= 1 && this <= {maximum} ]
[ first <= {target} / terms ]
[ terms * (2 * first + terms - 1) = {2*target} ]
'''
        result[f'set-{target}.cfr'] = f'''//# OPTIONS --minint=0 --maxint={target+maximum*(maximum-1)}
// Distinct positive values fill their whole interval exactly when span = count.
terms -> integer 1..{maximum}
[ all t : terms | t.dref >= 1 && t.dref <= {target} ]
[ all t : terms | t.dref <= {target} / #terms + #terms - 1 ]
[ (max terms.dref) - (min terms.dref) + 1 = #terms ]
[ sum terms.dref = {target} ]
'''
        result[f'source-{target}.cfr'] = f'''//# OPTIONS --import=arithmetic-{target}.cfr
// The source driver starts at two terms, omitting the prose's trivial answer.
[ terms >= 2 ]
'''
    return result


if __name__ == '__main__':
    for name, text in generated().items():
        (ROOT/name).write_text(text)
