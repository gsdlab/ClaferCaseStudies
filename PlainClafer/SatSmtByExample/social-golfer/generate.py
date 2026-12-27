"""Generate golfer models for the recorded cases or a specified G-P-W instance."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def model(groups, players, weeks, symmetry=True):
    if groups < 1 or players < 2 or weeks < 1:
        raise ValueError('Expected positive groups/weeks and at least two players per group')
    size = groups * players
    lines = [
        f'//# OPTIONS --minint=0 --maxint={max(size, weeks)}',
        f'// SSBE 11: {groups} groups of {players} players for {weeks} weeks.',
        'abstract Golfer',
        '  rank -> integer',
        f'p[{size}] : Golfer',
        f'for i in 0..{size - 1}',
        '  [ p[i].rank = i + 1 ]',
        '',
        'abstract Group<Size>',
        '  s[Size] -> Golfer',
        '  members -> Golfer Size',
        '  [ members.dref = s.dref ]',
    ]
    if symmetry:
        lines += [
            '  for i in 0..(Size - 2)',
            '    [ s[i].rank < s[i + 1].rank ]',
        ]
    lines += [
        '',
        'abstract Week<NumGroups, Size>',
        '  index -> integer',
        '  g[NumGroups] : Group<Size>',
        '  for i in 0..(NumGroups - 2)',
        '    for j in 0..(NumGroups - 1)',
        '      if j > i',
        '        [ no (g[i].members.dref ** g[j].members.dref) ]',
    ]
    if symmetry:
        lines += [
            '  for i in 0..(NumGroups - 2)',
            '    [ g[i].s[0].rank < g[i + 1].s[0].rank ]',
        ]
    lines += [
        '',
        f'w[{weeks}] : Week<{groups}, {players}>',
        f'for wk in 0..{weeks - 1}',
        '  [ w[wk].index = wk ]',
        '',
        '// Groups in different weeks share at most one golfer.',
        f'for a in 0..{weeks - 2}',
        f'  for b in 0..{weeks - 1}',
        '    if b > a',
        f'      for i in 0..{groups - 1}',
        f'        for j in 0..{groups - 1}',
        '          [ #(w[a].g[i].members.dref ** w[b].g[j].members.dref) <= 1 ]',
    ]
    if symmetry:
        lines += [
            '// Native week ordering: second player of the group containing player 1.',
            f'for a in 0..{weeks - 2}',
            '  [ w[a].g[0].s[1].rank < w[a + 1].g[0].s[1].rank ]',
        ]
    return '\n'.join(lines) + '\n'


def witness_model(filename, schedule):
    lines = [
        f'//# OPTIONS --import={filename}',
        '// Validate this supplied schedule against every generic constraint.',
    ]
    for week, groups in enumerate(schedule):
        for group, people in enumerate(groups):
            lines += [
                f'[ w[{week}].g[{group}].s[{seat}] = p[{person - 1}] ]'
                for seat, person in enumerate(people)
            ]
    return '\n'.join(lines) + '\n'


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
        data = json.loads((ROOT / 'instances.json').read_text())
        for key, case in data['cases'].items():
            (ROOT / (key + '.cfr')).write_text(
                model(case['groups'], case['players_per_group'], case['weeks'], case['symmetry'])
            )
            if 'witness' in case:
                (ROOT / (key + '-witness.cfr')).write_text(witness_model(key + '.cfr', case['witness']))
