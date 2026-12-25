"""Generate golfer models for the recorded cases or a specified G-P-W instance."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def model(groups, players, weeks, symmetry=True):
    if groups < 1 or players < 2 or weeks < 1:
        raise ValueError('Expected positive groups/weeks and at least two players per group')
    size = groups*players
    lines = [f'//# OPTIONS --minint=0 --maxint={max(size, weeks)}',
             f'// SSBE 11: {groups} groups of {players} players for {weeks} weeks.',
             'abstract Golfer', '  rank -> integer']
    for i in range(1, size+1):
        lines += [f'p{i} : Golfer', f'  [ rank = {i} ]']
    lines += ['', 'abstract Group']
    lines += [f'  s{i} -> Golfer' for i in range(1, players+1)]
    lines += [f'  members -> Golfer {players}',
              '  [ members.dref = '+' ++ '.join(f's{i}.dref' for i in range(1, players+1))+' ]']
    if symmetry:
        lines += [f'  [ s{i}.rank < s{i+1}.rank ]' for i in range(1, players)]
    lines += ['', 'abstract Week', '  index -> integer']
    lines += [f'  g{i} : Group' for i in range(1, groups+1)]
    # Disjoint groups with G*P distinct membership slots cover the whole population.
    lines += [f'  [ no (g{i}.members.dref ** g{j}.members.dref) ]'
              for i in range(1, groups+1) for j in range(i+1, groups+1)]
    if symmetry:
        lines += [f'  [ g{i}.s1.rank < g{i+1}.s1.rank ]' for i in range(1, groups)]
    for i in range(1, weeks+1):
        lines += [f'w{i} : Week', f'  [ index = {i-1} ]']
    lines += ['', '// Groups in different weeks share at most one golfer.']
    lines += [f'[ all a; b : Week | a.index < b.index => #(a.g{i}.members.dref ** b.g{j}.members.dref) <= 1 ]'
              for i in range(1, groups+1) for j in range(1, groups+1)]
    if symmetry:
        lines += ['// Native week ordering: second player of the group containing player 1.',
                  '[ all a; b : Week | a.index < b.index => a.g1.s2.rank < b.g1.s2.rank ]']
    return '\n'.join(lines)+'\n'


def witness_model(filename, schedule):
    lines = [f'//# OPTIONS --import={filename}', '// Validate this supplied schedule against every generic constraint.']
    for week, groups in enumerate(schedule, 1):
        for group, people in enumerate(groups, 1):
            lines += [f'[ w{week}.g{group}.s{seat} = p{person} ]' for seat, person in enumerate(people, 1)]
    return '\n'.join(lines)+'\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--groups', type=int)
    parser.add_argument('--players', type=int)
    parser.add_argument('--weeks', type=int)
    parser.add_argument('--no-symmetry', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if any(v is not None for v in (args.groups, args.players, args.weeks, args.output)) or args.no_symmetry:
        if any(v is None for v in (args.groups, args.players, args.weeks, args.output)):
            parser.error('Specify groups, players, weeks and output together')
        args.output.write_text(model(args.groups, args.players, args.weeks, not args.no_symmetry))
    else:
        data = json.loads((ROOT/'instances.json').read_text())
        for key, case in data['cases'].items():
            (ROOT/(key+'.cfr')).write_text(model(case['groups'], case['players_per_group'], case['weeks'], case['symmetry']))
            if 'witness' in case:
                (ROOT/(key+'-witness.cfr')).write_text(witness_model(key+'.cfr', case['witness']))
