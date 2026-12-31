"""Generate two encodings of the complete named preference instance."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def models(data):
    men, women = data['men'], data['women']
    mp, wp = data['men_preferences'], data['women_preferences']
    size = len(men)
    header = f'//# OPTIONS --minint=0 --maxint={size}\n'
    lines = [header.rstrip(), '// SSBE 22.6: reciprocal references define a perfect matching.',
             'abstract Man', '  wife -> Woman', '  rank -> integer',
             f'    [ this >= 0 && this < {size} ]', '  [ wife.husband = this ]',
             'abstract Woman', '  husband -> Man', '  rank -> integer',
             f'    [ this >= 0 && this < {size} ]', '  [ husband.wife = this ]']
    for names, others, preferences, kind, relation in (
            (men, women, mp, 'Man', 'wife'), (women, men, wp, 'Woman', 'husband')):
        for i, name in enumerate(names):
            expr = str(size-1)
            for rank, other in reversed(list(enumerate(preferences[i][:-1]))):
                expr = f'if {relation} = {others[other]} then {rank} else ({expr})'
            lines += ['', f'{name} : {kind}', f'  [ rank = ({expr}) ]']
    lines += ['', '// For every potential pair, at least one prefers the current partner.']
    for m, man in enumerate(men):
        for w, woman in enumerate(women):
            lines.append(f'[ {man}.rank <= {mp[m].index(w)} || {woman}.rank <= {wp[w].index(m)} ]')
    references = '\n'.join(lines) + '\n'
    lines = [header.rstrip(), '// A selected pair is a feature under the man who chooses it.']
    for m, man in enumerate(men):
        lines += [f'xor {man}', *['  '+women[w] for w in mp[m]]]
    lines += ['', '// Exactly one selected pair involves each woman.']
    for woman in women:
        lines.append('[ one (' + ' ++ '.join(f'{man}.{woman}' for man in men) + ') ]')
    lines += ['', '// A blocking pair would mean that both selected partners rank lower.']
    for m, man in enumerate(men):
        for w, woman in enumerate(women):
            worse_women = mp[m][mp[m].index(w)+1:]
            worse_men = wp[w][wp[w].index(m)+1:]
            if worse_women and worse_men:
                a = ' || '.join(f'{man}.{women[v]}' for v in worse_women)
                b = ' || '.join(f'{men[v]}.{woman}' for v in worse_men)
                lines += [f'// {man} and {woman}', f'[ !(({a}) && ({b})) ]']
    return {'references.cfr': references, 'presence.cfr': '\n'.join(lines)+'\n'}


if __name__ == '__main__':
    data = json.loads((ROOT/'instance.json').read_text())
    for name, text in models(data).items():
        (ROOT/name).write_text(text)
