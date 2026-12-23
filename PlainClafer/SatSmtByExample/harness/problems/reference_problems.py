"""Finite reference calculations independent of Clafer and the native solvers."""
from itertools import combinations, permutations, product, groupby
from functools import lru_cache
from collections import deque, defaultdict, Counter
import math
from fractions import Fraction


MENU_PRICES = (215, 275, 335, 355, 420, 580)
COMMITTEES = ((1, 2, 3), (2, 3, 4), (3, 4, 5),
              (4, 5, 6), (5, 6, 7), (1, 6, 7))
NOTE_VALUES = (1, 3, 5, 10, 25, 50, 100)
REGISTER_NOTES = (1, 0, 2, 2, 0, 12, 10)
WALLET_NOTES = (2, 1, 1, 1, 0, 15, 20)
REGISTER_PENALTIES = (100, 50, 20, 10, 5, 2, 1)
JUMP_BODIES = (64, 81, 12, 50, 60)
JUMP_TARGETS = (2, 4, 1, 0, 2)
COIN_VALUES = (1, 2, 5, 10, 20, 50, 100, 200)
WORD_MODULUS = 1 << 32


def two_bit_additions(target=None):
    return {(a, b, (a+b) % 4) for a in range(4) for b in range(4)
            if target is None or (a+b) % 4 == target}


def school_word_solutions():
    """Complete small candidate set derived from the three word equations.

    2*c = 10 modulo M fixes c modulo M/2. Reducing (c+1)*s = 12
    modulo M/2 gives 3*s = 6 modulo M/4, hence s = 2 modulo M/4.
    Since c is odd, c*(s-t-1) = 0 fixes t modulo M. Check all candidates
    with ordinary Python integer arithmetic, without a solver or bit circuit.
    """
    modulus = WORD_MODULUS
    answers = set()
    for c in (5, 5+modulus//2):
        for s in (2+k*(modulus//4) for k in range(4)):
            t = (s-1) % modulus
            if (2*c-10) % modulus == (c*s+s-12) % modulus == (c*s-t*c-c) % modulus == 0:
                answers.add((c, s, t))
    return answers


def school_linear_solution():
    """Exact Gaussian elimination of the supplied real linear system."""
    rows = [list(map(Fraction, row)) for row in ((3, 2, -1, 1), (2, -2, 4, -2), (-2, 1, -2, 0))]
    for column in range(3):
        pivot = next(r for r in range(column, 3) if rows[r][column])
        rows[column], rows[pivot] = rows[pivot], rows[column]
        scale = rows[column][column]
        rows[column] = [value/scale for value in rows[column]]
        for r in range(3):
            if r != column:
                scale = rows[r][column]
                rows[r] = [a-scale*b for a, b in zip(rows[r], rows[column])]
    return tuple(row[-1] for row in rows)


@lru_cache(None)
def consecutive_sums(target):
    """Accumulate every possible positive consecutive run, without a sum formula."""
    answers = set()
    for first in range(1, target+1):
        total, following = 0, first
        while total < target:
            total += following
            following += 1
        if total == target:
            answers.add((first, following-first))
    return frozenset(answers)


@lru_cache(None)
def coin_sums():
    """Exhaust all ways to spend the remaining pennies, largest coin first."""
    answers = set()

    def visit(index, remaining, suffix):
        if index == 0:
            answers.add((remaining, *suffix))
            return
        value = COIN_VALUES[index]
        for count in range(remaining//value+1):
            visit(index-1, remaining-count*value, (count, *suffix))

    visit(len(COIN_VALUES)-1, 200, ())
    return frozenset(answers)


def coin_sum_count():
    """Independent unbounded-change dynamic programming, without tuple enumeration."""
    ways = [1]+[0]*200
    for value in COIN_VALUES:
        for amount in range(value, 201):
            ways[amount] += ways[amount-value]
    return ways[200]


def tomography_readings(rows, angles):
    """Evaluate source raster rotation without using generated detector tables.

    Retain truncation after rounding, upper clipping, Python negative indexing,
    overwriting collisions, and the omitted final row/column on this odd grid.
    """
    if len(rows) != 11 or any(len(row) != 11 or set(row)-{'*', ' '} for row in rows):
        raise ValueError('Tomography image must be an 11-by-11 star/space grid')
    if angles not in (3, 4):
        raise ValueError('Unexpected tomography angle count')
    readings = []
    for a in range(angles):
        theta = a * (math.pi / angles)
        cosine, sine = math.cos(theta), math.sin(theta)
        destinations = {}
        for r, c in product(range(10), repeat=2):
            coordinates = (cosine*(r-5)-sine*(c-5), sine*(r-5)+cosine*(c-5))
            target = tuple(min(int(round(value, 3))+5, 10) % 11 for value in coordinates)
            destinations[target] = rows[r][c] == '*'
        readings.append([sum(value for (r, c), value in destinations.items() if r == row)
                         for row in range(11)])
    return readings


def crossword_slots(pattern):
    """Find maximal horizontal and vertical runs, including boundary pairs."""
    if not pattern or not pattern[0] or any(len(row) != len(pattern[0]) or set(row)-{'*', ' '} for row in pattern):
        raise ValueError('Crossword pattern must be a rectangular star/space grid')
    height, width = len(pattern), len(pattern[0])
    slots = []
    for direction, dr, dc in (('h', 0, 1), ('v', 1, 0)):
        index = 0
        # Row-major horizontal and column-major vertical ordering matches the source.
        positions = ((r, c) for r in range(height) for c in range(width)) if direction == 'h' else (
                    (r, c) for c in range(width) for r in range(height))
        for r, c in positions:
            if pattern[r][c] != '*':
                continue
            pr, pc = r-dr, c-dc
            if 0 <= pr < height and 0 <= pc < width and pattern[pr][pc] == '*':
                continue
            cells = []
            while r < height and c < width and pattern[r][c] == '*':
                cells.append((r, c))
                r, c = r+dr, c+dc
            if len(cells) > 1:
                slots.append((direction+str(index), tuple(cells)))
                index += 1
    return tuple(slots)


def validate_crossword(rows, pattern, words):
    if len(rows) != len(pattern) or any(len(row) != len(p) for row, p in zip(rows, pattern)):
        raise ValueError('Crossword dimensions changed')
    if any((letter == ' ') != (mark == ' ') for row, p in zip(rows, pattern) for letter, mark in zip(row, p)):
        raise ValueError('Crossword blocked cells changed')
    slots = crossword_slots(pattern)
    filled = tuple(''.join(rows[r][c] for r, c in cells) for _, cells in slots)
    if any(word not in words for word in filled):
        raise ValueError('Crossword contains a word outside the dictionary')
    if len(set(filled)) != len(filled):
        raise ValueError('Crossword repeats a dictionary word')
    return filled


def validate_menage_seating(seating, couples, both_parities=False):
    people = {(sex, pair) for sex in (0, 1) for pair in range(couples)}
    if len(seating) != 2*couples or any(len(p) != 2 or any(type(x) is not int for x in p) for p in seating) or set(seating) != people:
        raise ValueError('Ménage participants are missing or repeated')
    if not both_parities and seating[0][0] != 0:
        raise ValueError('Ménage source fixes a man in the first seat')
    for i, (sex, pair) in enumerate(seating):
        neighbor = seating[(i+1) % len(seating)]
        if neighbor[0] == sex or neighbor[1] == pair:
            raise ValueError('Ménage neighbors have the same sex or are spouses')


def menage_seatings(couples, both_parities=False):
    """Place individual people clockwise, checking the closing edge too.

    Seats are labeled: rotations and reflections remain distinct, as in the
    native source. Sex 0 means man and sex 1 means woman.
    """
    if type(couples) is not int or not 1 <= couples <= 5:
        raise ValueError('Complete ménage oracle supports one through five couples')
    answers = set()

    def visit(prefix, remaining):
        if not remaining:
            if prefix[-1][1] != prefix[0][1]:
                answers.add(prefix)
            return
        for person in remaining:
            if not prefix:
                if person[0] and not both_parities:
                    continue
            elif person[0] == prefix[-1][0] or person[1] == prefix[-1][1]:
                continue
            visit((*prefix, person), remaining - {person})

    visit((), {(sex, pair) for sex in (0, 1) for pair in range(couples)})
    return answers


def preference_ranks(preferences):
    size = len(preferences)
    if not size or any(sorted(row) != list(range(size)) for row in preferences):
        raise ValueError('Preferences must be complete strict orders')
    return tuple(tuple(row.index(i) for i in range(size)) for row in preferences)


def validate_stable_matching(matching, men_preferences, women_preferences):
    men, women = preference_ranks(men_preferences), preference_ranks(women_preferences)
    size = len(men)
    if len(women) != size or len(matching) != size or any(type(w) is not int for w in matching) or sorted(matching) != list(range(size)):
        raise ValueError('Matching is not a bijection')
    husbands = {w: m for m, w in enumerate(matching)}
    for m in range(size):
        for w in range(size):
            if men[m][w] < men[m][matching[m]] and women[w][m] < women[w][husbands[w]]:
                raise ValueError('Matching has a blocking pair')


def stable_matchings(men_preferences, women_preferences):
    """Enumerate bijections, pruning only blocking pairs whose partners are fixed."""
    men, women = preference_ranks(men_preferences), preference_ranks(women_preferences)
    if len(men) != len(women):
        raise ValueError('Matching populations differ')
    size, answers = len(men), set()

    def visit(matching, unused):
        m = len(matching)
        if m == size:
            answers.add(matching)
            return
        for w in unused:
            if any((men[j][w] < men[j][v] and women[w][j] < women[w][m])
                   or (men[m][v] < men[m][w] and women[v][m] < women[v][j])
                   for j, v in enumerate(matching)):
                continue
            visit(matching + (w,), unused - {w})

    visit((), set(range(size)))
    return answers


def topological_orders(size, edges):
    predecessors = [set() for _ in range(size)]
    for a, b in edges:
        if not 0 <= a < size or not 0 <= b < size:
            raise ValueError('Dependency vertex outside the graph')
        predecessors[b].add(a)
    answers = set()

    def visit(prefix, remaining):
        if not remaining:
            answers.add(prefix)
        for v in remaining:
            if not predecessors[v] & remaining:
                visit(prefix + (v,), remaining - {v})

    visit((), set(range(size)))
    return answers


def validate_golf_schedule(schedule, groups, players, weeks, symmetry=True):
    size = groups*players
    if len(schedule) != weeks or any(len(week) != groups for week in schedule):
        raise ValueError('Golf schedule dimensions changed')
    seen_pairs = set()
    for week in schedule:
        if any(len(group) != players for group in week):
            raise ValueError('Golf group size changed')
        people = [p for group in week for p in group]
        if any(type(p) is not int for p in people) or sorted(people) != list(range(1, size+1)):
            raise ValueError('Golfers are missing or repeated within a week')
        if symmetry and (any(list(group) != sorted(group) for group in week)
                         or [g[0] for g in week] != sorted(g[0] for g in week)):
            raise ValueError('Golf seat or group symmetry order changed')
        for group in week:
            pairs = set(combinations(sorted(group), 2))
            if pairs & seen_pairs:
                raise ValueError('A golfer pair meets more than once')
            seen_pairs |= pairs
    if symmetry:
        second = [week[0][1] for week in schedule]
        if second != sorted(set(second)):
            raise ValueError('Golf week symmetry order changed')
    return tuple(tuple(sorted(tuple(sorted(group)) for group in week)) for week in schedule)


def small_golf_schedules(groups, players, weeks, symmetry=True):
    """Complete partition search for small verification cases, independent of slots."""
    size = groups*players
    if size > 8 or players < 2:
        raise ValueError('Complete independent golfer enumeration is limited to eight golfers')
    if weeks*(players-1) > size-1:
        return set()

    def partitions(remaining):
        if not remaining:
            yield ()
            return
        first, *rest = remaining
        for others in combinations(rest, players-1):
            group = (first, *others)
            for suffix in partitions(tuple(p for p in rest if p not in others)):
                yield (group, *suffix)

    candidates = [(week, frozenset(pair for group in week for pair in combinations(group, 2)))
                  for week in partitions(tuple(range(1, size+1)))]
    answers = set()

    def visit(schedule, used):
        if len(schedule) == weeks:
            answers.add(schedule)
            return
        for week, pairs in candidates:
            if pairs & used or (symmetry and schedule and week[0][1] <= schedule[-1][0][1]):
                continue
            visit(schedule + (week,), used | pairs)

    visit((), frozenset())
    return answers


# The book's ten-register allocation, indexed by its ordered register palette.
REGISTER_WITNESS = (0, 1, 2, 3, 6, 7, 9, 4, 7, 6, 8, 8, 4, 5, 8, 5)
CIRCUIT_INPUTS = ('x1', 'x2', 'y1', 'y2', 'y3')
CIRCUIT_OUTPUTS = ('z1', 'z2', 'z3', 'z4', 'z5', 'a2', 'a3', 'b1', 'b2', 'b3', 'c1', 'c2', 'p', 'q', 's')
CIRCUIT_GATES = (
    ('z1', 'and', 'y1', 'x1'), ('b1', 'and', 'y1', 'x2'),
    ('a2', 'and', 'x1', 'y2'), ('b2', 'and', 'y2', 'x2'),
    ('a3', 'and', 'x1', 'y3'), ('b3', 'and', 'y3', 'x2'),
    ('p', 'and', 'a3', 'b2'), ('s', 'xor', 'a3', 'b2'),
    ('c1', 'and', 'a2', 'b1'), ('z2', 'xor', 'a2', 'b1'),
    ('q', 'and', 's', 'c1'), ('z3', 'xor', 's', 'c1'),
    ('c2', 'or', 'p', 'q'), ('z5', 'and', 'b3', 'c2'), ('z4', 'xor', 'b3', 'c2'),
)


def circuit_signals(index, stuck=None):
    if type(index) is not int or not 0 <= index < 32:
        raise ValueError('Invalid circuit input')
    if stuck is not None and (stuck[0] not in CIRCUIT_OUTPUTS or stuck[1] not in (0, 1)):
        raise ValueError('Invalid gate-output fault')
    values = {name: bool(index & (1 << bit)) for bit, name in enumerate(CIRCUIT_INPUTS)}
    for output, op, a, b in CIRCUIT_GATES:
        value = {'and': values[a] and values[b], 'or': values[a] or values[b], 'xor': values[a] != values[b]}[op]
        values[output] = bool(stuck[1]) if stuck is not None and output == stuck[0] else value
    return values


@lru_cache(maxsize=None)
def circuit_coverage(observable=False):
    masks = []
    for index in range(32):
        correct = circuit_signals(index)
        mask = 0
        for i, gate in enumerate(CIRCUIT_OUTPUTS):
            for stuck in (0, 1):
                if observable:
                    faulty = circuit_signals(index, (gate, stuck))
                    covered = any(correct[name] != faulty[name] for name in CIRCUIT_OUTPUTS[:5])
                else:
                    covered = correct[gate] != bool(stuck)
                if covered:
                    mask |= 1 << (2*i + stuck)
        masks.append(mask)
    return tuple(masks)


@lru_cache(maxsize=None)
def minimum_circuit_suites(observable=False):
    masks = circuit_coverage(observable)
    full = (1 << (2*len(CIRCUIT_OUTPUTS))) - 1
    union = 0
    for mask in masks:
        union |= mask
    if union != full:
        raise ValueError('Some modeled circuit faults are unobservable')
    for size in range(1, 33):
        answers = set()
        for chosen in combinations(range(32), size):
            covered = 0
            for i in chosen:
                covered |= masks[i]
            if covered == full:
                answers.add(chosen)
        if answers:
            return frozenset(answers)


def validate_register_assignment(assignment, colors, live_sets):
    if (len(assignment) != 16 or tuple(assignment[:4]) != (0, 1, 2, 3)
            or any(type(v) is not int or not 0 <= v < colors for v in assignment)):
        raise ValueError('Invalid allocation domain or argument register')
    for live in live_sets:
        if len(set(live)) != len(live) or any(type(v) is not int or not 1 <= v <= 16 for v in live):
            raise ValueError('Invalid live set')
        if len({assignment[v-1] for v in live}) != len(live):
            raise ValueError('Simultaneous variables share a register')


def register_minimum(live_sets):
    """A supplied clique is a lower bound; a checked coloring meets that bound."""
    lower = max(map(len, live_sets))
    validate_register_assignment(REGISTER_WITNESS, lower, live_sets)
    return lower


def validate_balanced_groups(groups, conflicts):
    if len(groups) != 4 or any(len(g) != 4 for g in groups):
        raise ValueError('Groups must each contain four people')
    people = [p for g in groups for p in g]
    if any(type(p) is not int for p in people) or sorted(people) != list(range(16)):
        raise ValueError('People are missing or repeated')
    assignment = {p: i for i, g in enumerate(groups) for p in g}
    if any(assignment[a] == assignment[b] for a, b in conflicts):
        raise ValueError('Incompatible people share a group')
    return tuple(sorted(tuple(sorted(g)) for g in groups))


def jump_layout(sizes):
    starts, end = [], 0
    for body, size in zip(JUMP_BODIES, sizes):
        starts.append(end)
        end += body + size
    offsets = tuple(starts[target] - starts[i] - JUMP_BODIES[i] - sizes[i]
                    for i, target in enumerate(JUMP_TARGETS))
    return tuple(starts), offsets


def jump_solutions(source=False):
    answers = set()
    for sizes in product((2, 5), repeat=5):
        starts, offsets = jump_layout(sizes)
        if source:
            distances = [offset if JUMP_TARGETS[i] > i else -offset-sizes[i]
                         for i, offset in enumerate(offsets)]
            valid = all(size == (2 if d <= 128 else 5) for size, d in zip(sizes, distances))
        else:
            valid = all(size == 5 or -128 <= offset <= 127 for size, offset in zip(sizes, offsets))
        if valid:
            answers.add(sizes)
    return answers


@lru_cache(maxsize=None)
def expression_counts(labels=tuple(range(1, 10))):
    """Count every ordered tree/operator assignment by value, without a solver."""
    if len(labels) == 1:
        return Counter({labels[0]: 1})
    counts = Counter()
    for split in range(1, len(labels)):
        for a, n in expression_counts(labels[:split]).items():
            for b, m in expression_counts(labels[split:]).items():
                for value in (a+b, a-b, a*b):
                    counts[value] += n*m
    return counts


@lru_cache(maxsize=None)
def expression_solutions(target, labels=tuple(range(1, 10))):
    """Reconstruct all syntax trees for a target, retaining associative variants."""
    if len(labels) == 1:
        return frozenset({labels[0]}) if labels[0] == target else frozenset()
    answers = set()
    for split in range(1, len(labels)):
        left, right = labels[:split], labels[split:]
        right_values = expression_counts(right)
        for a in expression_counts(left):
            pairs = [('+', target-a), ('-', a-target)]
            if a and target % a == 0:
                pairs.append(('*', target//a))
            elif a == target == 0:
                pairs.extend(('*', b) for b in right_values)
            for op, b in pairs:
                if b in right_values:
                    answers.update((op, x, y) for x in expression_solutions(a, left)
                                   for y in expression_solutions(b, right))
    return frozenset(answers)


def expression_value(tree):
    if type(tree) is int:
        return tree
    op, left, right = tree
    a, b = expression_value(left), expression_value(right)
    return {'+': lambda: a+b, '-': lambda: a-b, '*': lambda: a*b}[op]()


def expression_leaves(tree):
    return (tree,) if type(tree) is int else expression_leaves(tree[1]) + expression_leaves(tree[2])


def expression_text(tree):
    return str(tree) if type(tree) is int else f'({expression_text(tree[1])} {tree[0]} {expression_text(tree[2])})'


def expression_shape(tree):
    return tree if type(tree) is int else (expression_shape(tree[1]), expression_shape(tree[2]))


def shape_leaves(shape):
    return (shape,) if type(shape) is int else shape_leaves(shape[0]) + shape_leaves(shape[1])


@lru_cache(maxsize=None)
def expression_shapes(labels=tuple(range(1, 10))):
    if len(labels) == 1:
        return (labels[0],)
    return tuple((left, right) for split in range(1, len(labels))
                 for left in expression_shapes(labels[:split]) for right in expression_shapes(labels[split:]))


def multiple_choice_answers():
    def meanings(answers):
        return (all(answers[1:]), not any(answers[2:]), all(answers[:2]),
                sum(answers[:3]) == 1, not any(answers[:4]), not any(answers[:5]))
    return {a for a in product((False, True), repeat=6) if a == meanings(a)}


def keypad_rectangles(strict=False):
    keypad = ('789', '456', '123')
    answers = set()
    for top, left, bottom, right in product(range(3), repeat=4):
        if not (top <= bottom and left <= right) or (strict and (top == bottom or left == right)):
            continue
        word = keypad[top][left] + keypad[top][right] + keypad[bottom][right] + keypad[bottom][left]
        rotations = tuple(int(word[i:] + word[:i]) for i in range(4))
        answers.add((top, left, bottom, right, *rotations))
    return answers


def dorm_score(interests, rooms):
    return sum((interests[a] & interests[b]).bit_count()
               for room in rooms for a, b in combinations(room, 2))


@lru_cache(maxsize=None)
def optimal_dorm_partitions(interests, omitted_count=0):
    """Exact triple-partition dynamic programming, independent of solver positions."""
    if omitted_count not in (0, 1) or (len(interests)-omitted_count) % 3:
        raise ValueError('Expected triples with at most one omitted student')

    @lru_cache(maxsize=None)
    def best(remaining):
        if not remaining:
            return 0, frozenset({()})
        first, *rest = remaining
        optimum, answers = -1, set()
        for pair in combinations(rest, 2):
            room = (first, *pair)
            score, suffixes = best(tuple(i for i in rest if i not in pair))
            score += dorm_score(interests, (room,))
            if score > optimum:
                optimum, answers = score, set()
            if score == optimum:
                answers.update((room, *suffix) for suffix in suffixes)
        return optimum, frozenset(answers)

    candidates = [best(tuple(i for i in range(len(interests)) if i != omitted))
                  for omitted in (range(len(interests)) if omitted_count else (None,))]
    optimum = max(score for score, _ in candidates)
    return optimum, frozenset().union(*(answers for score, answers in candidates if score == optimum))


def vessel_dimensions():
    # Independently enumerate positive integer radii and obtain heights directly
    # from the volume interval. No rounded floating-point arithmetic is used.
    return {(radius, height) for radius in range(1, 60)
            for height in range((10000 + 3*radius*radius-1) // (3*radius*radius),
                                10500 // (3*radius*radius) + 1)}


def vessel_surface(dimensions, bases):
    radius, height = dimensions
    return 6*radius*height + bases*3*radius*radius


@lru_cache(maxsize=1)
def polite_transactions():
    """Match bounded wallet payments and register change by their numeric totals."""
    payments = defaultdict(list)
    for counts in product(*(range(n+1) for n in WALLET_NOTES)):
        payments[sum(n*v for n, v in zip(counts, NOTE_VALUES))].append(counts)
    feasible = set()
    for change in product(*(range(n+1) for n in REGISTER_NOTES)):
        total = sum(n*v for n, v in zip(change, NOTE_VALUES))
        for payment in payments[2135 + total]:
            feasible.add((*change, *payment))
    return frozenset(feasible)


def polite_penalty(transaction):
    return sum(n*w for n, w in zip(transaction[:7], REGISTER_PENALTIES))


def weighing_solutions(weights=(1, 3, 9)):
    answers = set()
    for positions in product(range(3), repeat=len(weights)):
        left = sum(w for w, p in zip(weights, positions) if p == 1)
        right = sum(w for w, p in zip(weights, positions) if p == 2)
        if left != right:
            answers.add((*positions, 1 if right > left else 2, abs(right - left)))
    return answers


def bachet_weight_sets():
    # Four weights have at most 40 positive signed differences. Covering all
    # 1..40 therefore leaves no extra outcomes, so their sum must be 40.
    return {weights for weights in combinations(range(1, 41), 4)
            if sum(weights) == 40
            and {s[-1] for s in weighing_solutions(weights)} == set(range(1, 41))}


@lru_cache(maxsize=None)
def run_limited_words(length=10, limit=3):
    return frozenset(bits for bits in product((False, True), repeat=length)
                     if all(sum(1 for _ in run) <= limit for _, run in groupby(bits)))


def recurrence_solutions():
    # Independent enumeration of the first three terms, then direct recurrence.
    # x4*(x4+1) <= 144 gives x4 <= 11; x3 >= 1 then gives x1+x2 <= 11.
    answers = set()
    for initial in product(range(12), range(12), range(1, 9)):
        values = list(initial)
        for _ in range(4):
            values.append(values[-1] * (values[-2] + values[-3]))
        if values[5] == 144:
            answers.add(tuple(values))
    return answers


def reversed_digit_numbers(source_smt=False):
    answers = set()
    for number in range(100, 1000):
        text = str(number)
        if text[-1] == '0':
            continue
        a, b, c = map(int, text)
        if source_smt:
            # Reproduce the published b*0 term and 8-bit unsigned arithmetic.
            forward = (100*a + 0*b + c) & 255
            reverse = (100*c + 0*b + a) & 255
        else:
            forward, reverse = number, int(text[::-1])
        if forward % 4 == reverse % 4 == 0:
            answers.add((a, b, c))
    return answers


def menu_orders():
    # Positive prices bound each count independently of the other items.
    return {counts for counts in product(*(range(1505 // p + 1) for p in MENU_PRICES))
            if sum(q * p for q, p in zip(counts, MENU_PRICES)) == 1505}


def workshop_plans():
    plans = set()
    for a in range(800 // 3 + 1):
        for b in range(400 // 6 + 1):
            c = 800 - 3 * a - 2 * b
            remainder = 400 - a - 6 * b - 9 * c
            if c >= 0 and remainder >= 0 and remainder % 13 == 0:
                plans.add((a, b, c, remainder // 13))
    return plans


def animal_weights():
    # Exhaust the unsigned 16-bit rabbit values; the first two sums determine
    # cat and dog uniquely modulo 2^16. Check the remaining equation.
    modulus = 1 << 16
    return {(dog, cat, rabbit) for rabbit in range(modulus)
            for cat in ((10 - rabbit) % modulus,)
            for dog in ((20 - rabbit) % modulus,)
            if (dog + cat) % modulus == 24}


def nonattacking(columns):
    return (len(columns) == 8 and set(columns) == set(range(8))
            and all(abs(i - j) != abs(columns[i] - columns[j])
                    for i, j in combinations(range(8), 2)))


def queen_boards():
    return {columns for columns in permutations(range(8)) if nonattacking(columns)}


def queen_orbit(columns):
    """Canonical representative under the book's rotations and reflections."""
    points = set(enumerate(columns))
    variants = []
    for _ in range(4):
        variants.append(tuple(c for r, c in sorted(points)))
        variants.append(tuple(c for r, c in sorted((r, 7 - c) for r, c in points)))
        points = {(c, 7 - r) for r, c in points}
    return min(variants)


def committee_schedules(hours=3):
    conflicts = [(i, j) for i, j in combinations(range(len(COMMITTEES)), 2)
                 if set(COMMITTEES[i]) & set(COMMITTEES[j])]
    return {schedule for schedule in product(range(hours), repeat=len(COMMITTEES))
            if all(schedule[i] != schedule[j] for i, j in conflicts)}


ASSIGNMENT_COSTS = ((250, 400, 350), (400, 600, 350), (200, 400, 250))


def fred_verdicts():
    answers = set()
    for ed, fred, ted in product((False, True), repeat=3):
        statements = (fred and not ted, not ed or ted, not ted and (fred or ed))
        if all(truth == (not guilty) for truth, guilty in zip(statements, (ed, fred, ted))):
            answers.add((ed, fred, ted))
    return answers


@lru_cache(maxsize=1)
def alphametic_solutions():
    # Exhaust all assignments of eight distinct decimal digits, without carries
    # or any assumed restriction on the leading digits.
    return frozenset((d, e, m, n, o, r, s, y)
                     for d, e, m, n, o, r, s, y in permutations(range(10), 8)
                     if 1000*s + 100*e + 10*n + d + 1000*m + 100*o + 10*r + e
                     == 10000*m + 1000*o + 100*n + 10*e + y)


def assignment_solutions():
    return set(permutations(range(3)))


def assignment_cost(choices):
    return sum(ASSIGNMENT_COSTS[i][choice] for i, choice in enumerate(choices))


def maximum_cliques(vertices, edges):
    """Bron–Kerbosch maximal-clique search, followed by maximum-size selection."""
    neighbors = {v: set() for v in range(1, vertices + 1)}
    for a, b in edges:
        if a == b or a not in neighbors or b not in neighbors:
            raise ValueError('Invalid graph edge')
        neighbors[a].add(b)
        neighbors[b].add(a)
    maximal = set()

    def visit(chosen, candidates, excluded):
        if not candidates and not excluded:
            maximal.add(tuple(sorted(chosen)))
            return
        pivot = max(candidates | excluded, key=lambda v: len(candidates & neighbors[v]))
        for v in sorted(candidates - neighbors[pivot]):
            visit(chosen | {v}, candidates & neighbors[v], excluded & neighbors[v])
            candidates.remove(v)
            excluded.add(v)

    visit(set(), set(neighbors), set())
    size = max(map(len, maximal))
    return {clique for clique in maximal if len(clique) == size}


def minimum_backup_selections(storages, files, required):
    """Exhaust storage subsets; pack sorted files by memoized residual capacity."""
    sizes = tuple(sorted(files, reverse=True))

    @lru_cache(maxsize=None)
    def fits(index, capacities):
        if index == len(sizes):
            return True
        previous = None
        for i, capacity in enumerate(capacities):
            if capacity < sizes[index] or capacity == previous:
                continue
            previous = capacity
            residual = list(capacities)
            residual[i] -= sizes[index]
            if fits(index + 1, tuple(sorted(residual, reverse=True))):
                return True
        return False

    for count in range(1, len(storages) + 1):
        feasible = {picked for picked in combinations(range(len(storages)), count)
                    if required in picked and sum(storages[i] for i in picked) >= sum(files)
                    and fits(0, tuple(sorted((storages[i] for i in picked), reverse=True)))}
        if feasible:
            return feasible
    return set()


@lru_cache(maxsize=None)
def feasible_vm_selections(servers, vms):
    """Exhaust server subsets; pack VMs in two dimensions by residual capacity."""
    demands = tuple(sorted(vms, key=lambda vm: (vm[1], vm[0]), reverse=True))
    totals = tuple(sum(vm[d] for vm in demands) for d in range(2))

    @lru_cache(maxsize=None)
    def fits(index, capacities):
        if index == len(demands):
            return True
        ram, disk = demands[index]
        tried = set()
        for i, (free_ram, free_disk) in enumerate(capacities):
            if (free_ram, free_disk) in tried or free_ram < ram or free_disk < disk:
                continue
            tried.add((free_ram, free_disk))
            residual = list(capacities)
            residual[i] = (free_ram - ram, free_disk - disk)
            if fits(index + 1, tuple(sorted(residual))):
                return True
        return False

    return frozenset(picked for n in range(len(servers) + 1)
                     for picked in combinations(range(len(servers)), n)
                     if all(sum(servers[i][d] for i in picked) >= totals[d] for d in range(2))
                     and fits(0, tuple(sorted(servers[i] for i in picked))))


def vm_objectives(servers, picked):
    return (len(picked), *(sum(servers[i][d] for i in picked) for d in range(2)))


def pareto_vm_selections(servers, feasible):
    scores = {picked: vm_objectives(servers, picked) for picked in feasible}
    return {picked for picked, score in scores.items()
            if not any(other != score and all(a <= b for a, b in zip(other, score))
                       for other in scores.values())}


def minimum_cover(clauses):
    """Exact hitting-set search over required lines and their candidate tests."""
    unique = set(map(frozenset, clauses))
    if frozenset() in unique:
        raise ValueError('An uncovered requirement has no candidate test')
    # A smaller set of alternative tests implies any superset constraint.
    minimal = tuple(sorted((c for c in unique if not any(d < c for d in unique)),
                           key=lambda c: (len(c), tuple(sorted(c)))))

    @lru_cache(maxsize=None)
    def solve(remaining):
        if not remaining:
            return frozenset()
        # Every cover must pick a test from the first remaining requirement.
        # Equal residual problems need be solved only once.
        branches = {}
        for test in sorted(remaining[0]):
            branches.setdefault(tuple(c for c in remaining if test not in c), test)
        return min((solve(branch) | {test} for branch, test in branches.items()),
                   key=lambda chosen: (len(chosen), tuple(sorted(chosen))))

    return solve(minimal)


def quantified_boolean(prefix):
    """Evaluate the three-variable Boolean game with its specified move order."""
    if len(prefix) != 3 or any(q not in 'AE' for q in prefix):
        raise ValueError('Expected three universal/existential quantifiers')

    def evaluate(assignment):
        if len(assignment) == 3:
            x, y, z = assignment
            return (x or y) and (not x or z) and (y or not z)
        outcomes = [evaluate((*assignment, value)) for value in (False, True)]
        return (all if prefix[len(assignment)] == 'A' else any)(outcomes)

    return evaluate(())


def boolean_identity_values():
    # Count parity, independently of the solver's xor operator.
    parity = lambda *values: bool(sum(values) % 2)
    a = [(parity(x, y) or z) == parity(x or z, y or z)
         for x, y, z in product((False, True), repeat=3)]
    b = [(parity(w, x, y) or z) == parity(w or z, x or z, y or z)
         for x, y, z, w in product((False, True), repeat=4)]
    c = [(parity(x, y) or parity(y, z)) == (parity(x, z) or parity(y, z))
         for x, y, z in product((False, True), repeat=3)]
    return dict(zip('abc', map(all, (a, b, c))))


def winning_boolean_strategies(prefix):
    """Complete strategy trees, represented by their Boolean leaf assignments."""
    def solve(values):
        if len(values) == 3:
            x, y, z = values
            return {(values,)} if (x or y) and (not x or z) and (y or not z) else set()
        left = solve((*values, False))
        right = solve((*values, True))
        if prefix[len(values)] == 'E':
            return left | right
        return {tuple(sorted(a + b)) for a in left for b in right}
    return solve(())


def boolean_identity_counterexamples(case):
    parity = lambda *values: bool(sum(values) % 2)
    failures = set()
    for values in product((False, True), repeat=4 if case == 'b' else 3):
        x, y, z = values[-3:]
        if case == 'a':
            holds = (parity(x, y) or z) == parity(x or z, y or z)
        elif case == 'b':
            w = values[0]
            holds = (parity(w, x, y) or z) == parity(w or z, x or z, y or z)
        else:
            holds = (parity(x, y) or parity(y, z)) == (parity(x, z) or parity(y, z))
        if not holds:
            failures.add(values)
    return failures


POUR_CAPACITIES = (8, 5, 3)
POUR_START = (8, 0, 0)
POUR_GOAL = (4, 4, 0)

REGEX_PATTERNS = {
    'color': r'colou?r',
    'bsd': r'(Net|Open|Free)BSD',
    'steven': r'(s|S)t(even|ephen|eve|evie)',
    'colors': r'(dark|light)?(red|green|blue)(ish)?',
}


def finite_regex_languages():
    return {
        'color': {'color', 'colour'},
        'bsd': {prefix + 'BSD' for prefix in ('Net', 'Open', 'Free')},
        'steven': {first + 't' + ending for first in ('s', 'S')
                   for ending in ('even', 'ephen', 'eve', 'evie')},
        'colors': {shade + color + suffix for shade in ('', 'dark', 'light')
                   for color in ('red', 'green', 'blue') for suffix in ('', 'ish')},
    }


def fruit_assignments(variant):
    likes = ((2, 3), (0, 2), (1, 2), (0, 1, 3) if variant == 'prose' else (0, 2, 3))
    return {p for p in permutations(range(4)) if all(v in allowed for v, allowed in zip(p, likes))}


def run_lengths(bits):
    lengths, current = [], 0
    for bit in bits:
        if bit:
            current += 1
        elif current:
            lengths.append(current)
            current = 0
    if current:
        lengths.append(current)
    return tuple(lengths)


def line_patterns(width, clues):
    """All bit rows with exactly these runs, separated by at least one zero."""
    clues = tuple(clues)
    if not clues:
        return {0}
    length = clues[0]
    needed = sum(clues[1:]) + len(clues) - 1
    patterns = set()
    for start in range(width - length - needed + 1):
        head = ((1 << length) - 1) << start
        if len(clues) == 1:
            patterns.add(head)
        else:
            offset = start + length + 1
            patterns.update(head | (tail << offset) for tail in line_patterns(width - offset, clues[1:]))
    return patterns


def nonogram_solutions(rows, cols):
    """Enumerate row patterns and propagate cell agreement before branching."""
    row_domains = [line_patterns(len(cols), clue) for clue in rows]
    col_domains = [line_patterns(len(rows), clue) for clue in cols]
    answers = set()

    def consensus(domains, width):
        must, may = [], []
        for domain in domains:
            common, possible = (1 << width) - 1, 0
            for pattern in domain:
                common &= pattern
                possible |= pattern
            must.append(common)
            may.append(possible)
        return must, may

    def filter_transpose(source, destination, width):
        must, may = consensus(source, width)
        result = []
        for position, domain in enumerate(destination):
            required = sum(((v >> position) & 1) << i for i, v in enumerate(must))
            allowed = sum(((v >> position) & 1) << i for i, v in enumerate(may))
            result.append({v for v in domain if v & required == required and v & ~allowed == 0})
        return result

    def search(rd, cd):
        while True:
            if any(not d for d in rd + cd):
                return
            new_cd = filter_transpose(rd, cd, len(cols))
            if any(not d for d in new_cd):
                return
            new_rd = filter_transpose(new_cd, rd, len(rows))
            if new_rd == rd and new_cd == cd:
                break
            rd, cd = new_rd, new_cd
        choices = [(len(d), axis, i) for axis, domains in enumerate((rd, cd))
                   for i, d in enumerate(domains) if len(d) > 1]
        if not choices:
            answers.add(tuple(next(iter(d)) for d in rd))
            return
        _, axis, index = min(choices)
        for pattern in (rd, cd)[axis][index]:
            copies = [rd.copy(), cd.copy()]
            copies[axis][index] = {pattern}
            search(*copies)

    search(row_domains, col_domains)
    return answers


def pour_successors(state):
    for source, destination in permutations(range(3), 2):
        amount = min(state[source], POUR_CAPACITIES[destination] - state[destination])
        if amount > 0:
            following = list(state)
            following[source] -= amount
            following[destination] += amount
            yield tuple(following)


def shortest_pour_paths():
    """Breadth-first search of physical jug states, retaining all shortest paths."""
    queue = deque([(POUR_START,)])
    distance = {POUR_START: 0}
    answers = set()
    shortest = None
    while queue:
        path = queue.popleft()
        steps = len(path) - 1
        if shortest is not None and steps > shortest:
            break
        if path[-1] == POUR_GOAL:
            shortest = steps
            answers.add(path)
            continue
        for following in pour_successors(path[-1]):
            if distance.get(following, steps + 1) >= steps + 1:
                distance[following] = steps + 1
                queue.append((*path, following))
    return answers
