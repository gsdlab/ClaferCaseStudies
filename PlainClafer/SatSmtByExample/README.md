# SAT/SMT by Example in Clafer

Clafer encodings of problems from Dennis Yurichev's **SAT/SMT by Example**,
edition **April 21, 2026**, checked with **Clafer Java `0.7.0`** (`release-0-6-2`,
using native `bv<N>` bitvectors, compile-time indexed sequences, index folds &
parameterized abstractions, filtered `sum`/`count` comprehensions, and relational
`inverse`/`closure`/`rclosure`) across Choco-solver, Z3, and Alloy.
Each example documents its constraints, source correspondence, and correctness
checks. See [FINDINGS.md](FINDINGS.md) for the full synthesis report, refreshed
zero-contention 3-way idiomatic vs. solver-tuned vs. native benchmarks, profiled
bottlenecks, merged upstream tool fixes, and updated Clafer roadmap
(`gsdlab/chocosolver` issues `#187`–`#198`, `#292`–`#380`), and
[`lib/README.md`](lib/README.md) for the shared `--import` library modules
(`lib/bits.cfr`, `lib/graph.cfr`, `lib/domains.cfr`) reused across 8 topic
directories.

> **Versions.** Clafer 0.7.0 was developed under the version number 0.6.2, on the branch
> `release-0-6-2`. Builds recorded here and in the JSON files as `0.6.2-dev`, `0.6.2+<commit>`
> or `0.6.2@<commit>` are development builds of 0.7.0; there is no 0.6.2 release.

Book: [SAT/SMT by Example](https://smt.st/).
Original programs: [source tree](https://smt.st/current_tree/).
The current online book and source tree can change independently of the edition
used here. Section numbers and printed pages below refer to the April edition.

## Coverage and traceability

[`traceability.json`](traceability.json) inventories every outline entry in the
April edition. It is an index for continued review, **not a claim that every
problem or embedded listing has been identified**. Outline entries retain their original
PDF destination IDs, parent sections, titles, PDF pages and printed pages.
Reviewed embedded problems have IDs beneath their parent section and are marked
`embedded-problem`; Bachet's forty-mass extension is one example.
Printed page numbers in this edition are PDF page numbers minus two.

[`encodings.json`](encodings.json) maps concrete Clafer encodings to those
sections and exact native source links. A family can have several encodings;
adding an encoding does not increase the number of covered problems. A checked
pilot instance does not mark its entire parent chapter complete.

- `pending-review`: inspect the section and enumerate its problems and variants.
- `reviewed-pending`: the source and instance are identified; Clafer modeling or validation remains outstanding.
- `container`: track the child entries separately.
- `reference-only`: reviewed explanation or references without a separate supplied modeling instance.
- `scope-review`: establish the scope of the exercise before selecting it.
- `awaiting-source-data`: a required input is absent from the inspected source
  distribution; reproducing the published instance needs that data.
- `pilot-checked`: at least one linked concrete encoding has passed its recorded
  checks. Consult the encoding manifest for incomplete alternatives and backend
  limitations; other cases in the section can remain outstanding.

Follow-up work should add a concrete encoding entry before modeling, retain the
book/source correspondence, and update only the status justified by completed
checks. New embedded exercises can receive IDs beneath their existing section.
Keep unsupported language features, backend restrictions, implementation defects,
modeling mistakes and resource-limited trials distinct.

## Models

| Problem | Clafer entry point | Semantics and checks |
| --- | --- | --- |
| Linear school equations, §2.2.1, p.19 | [exact reals](school-equations/linear-real.cfr), [scaled integers](school-equations/linear-scaled.cfr) | Exact rational elimination establishes the unique solution. Integer scaling preserves this instance because its unique real solution is integral. |
| Circle, square and triangle, §2.2.2, pp.20–21 | [unbounded integers](school-equations/ordinary-int.cfr), [bounded comparison](school-equations/ordinary-bounded.cfr) | Preserve the ordinary integer equations; the unique solution is `(5, 2, 1)`. |
| Two-bit adder, §2.3.2, pp.32–37 | [optional gates](two-bit-adder/gates.cfr), [integer arithmetic](two-bit-adder/integers.cfr), [target-three query](two-bit-adder/gates-three.cfr) | Compare the complete truth table and the book’s output constraint. Validate the original CNF and reject wrong carry and overflow behavior. |
| Calculator, §3.1, p.45 | [integer addition](calculator/book.cfr) | The unique integer assignment `x=2, y=3, z=5`. |
| XKCD 287, §3.2, p.47 | [menu ordering](menu/book.cfr) | Nonnegative item counts totaling 1505 cents. Compare both orders with exhaustive enumeration. |
| Wood workshop, §3.3, p.51 | [production](workshop/production.cfr), [optimization](workshop/optimize.cfr) | Exact production of 800 A and 400 B rectangles from the four supplied cut patterns. Compare all feasible plans and the minimum of 275 workpieces. |
| Animal weights, §3.4, p.54 | [16-bit sums](animals/modular.cfr), [small weights](animals/small-weights.cfr) | Preserve both unsigned 16-bit solutions; check the small-weight refinement separately. |
| Subset sum, §3.5, p.55 | [set selection](subset-sum/selection.cfr), [integer indicators](subset-sum/indicators.cfr) | Select a nonempty subset of the five distinct input values. Both encodings are compared with the complete independently enumerated solution set. |
| Reciprocal sum, §3.6, p.56 | [exact witness](reciprocals/witness.cfr), [property](reciprocals/property.cfr) | Exact positive reals satisfying `x+y=4xy`. Check `(1,1/3)` and prove that the reciprocal sum is 4. |
| School equations through KLEE, §3.8, pp.58–61 | [first query](school-equations/klee-q0-bits.cfr), [square query](school-equations/klee-q1-columns.cfr), [square and triangle query](school-equations/klee-q2-columns.cfr) | Retain the three independently scoped exported queries and their selected word projections. The log already fixes circle to 5. |
| School equations through CBMC, §3.9, pp.61–63 | [unsigned words](school-equations/unsigned-columns.cfr), [signed words](school-equations/signed-columns.cfr), [nonnegative signed words](school-equations/nonnegative-columns.cfr), [explicit modulo](school-equations/unsigned-int.cfr) | Preserve the full 32-bit domains and distinguish wrapping arithmetic from the ordinary integer puzzle. Native exported constraints have four unsigned solutions; signed nonnegative guards retain one. |
| Minesweeper, §3.10, pp.64–82 | [mine presence](minesweeper/board1-presence.cfr), [integer indicators](minesweeper/board1-integers.cfr), [sorting network](minesweeper/board1-network.cfr), [introductory fragment](minesweeper/fragment-presence.cfr) | Preserve all four successive boards. Check consistency before classifying hidden cells, compare complete layouts, and retain the inconsistent introductory fragment. The Knuth exercise remains separately tracked. |
| Population count, §3.10.2, pp.71–74 | [two of eight](minesweeper/two-of-eight.cfr), [exclude one answer](minesweeper/two-of-eight-blocked.cfr) | Optional subclasses supply the counted set. Complete results agree with both original CNF fixtures and their blocking clause. |
| Discrete tomography, §3.12, pp.88–92 | [four angles](tomography/angles-4.cfr), [three angles](tomography/angles-3.cfr), [alternative image](tomography/angles-3-alternative.cfr) | Optional pixels and cardinalities reproduce the source detector readings. Distinguish uniqueness in the observed interior from the source's unconstrained boundary pixels. |
| Consecutive sums, §3.13, pp.92–93 | [arithmetic parameters](consecutive-sums/arithmetic-1050.cfr), [set of terms](consecutive-sums/set-1050.cfr), [source driver](consecutive-sums/source-1050.cfr) | Compare every positive consecutive representation of 1050 and the introductory 15 example. Preserve the distinction between the prose's one-term answer and the source driver's omission. |
| Coin sums, §3.14, pp.93–95 | [integer counts](coin-sums/counts.cfr), [coin multiplicities](coin-sums/multiplicity.cfr) | Retain the eight denominations and 200-pence target. Choco-solver's complete count-vector enumeration agrees with independent recursion and dynamic programming; the structural encoding is checked as a witness workload. |
| de Bruijn magic word, §3.16, pp.96–98 | [weighted windows](de-bruijn/weighted.cfr), [recursive windows](de-bruijn/recursive.cfr), [printed word](de-bruijn/weighted-witness.cfr), [equivalence query](de-bruijn/equivalence.cfr) | Optional bits belong to positions linked by a fixed successor chain. Preserve all 64 source positions, zero-padded shifts, and the cleared sign bit. Distinct window values support the source's bit-position lookup. |
| Sorting networks, §4.8, pp.117–120 | [four-input presence](sorting-networks/presence-4.cfr), [bounded integers](sorting-networks/bounded-4.cfr), [32-input presence](sorting-networks/presence-32-local.cfr), [unbounded integer query](sorting-networks/integers-32-local-counterexample.cfr) | Retain both published networks. Compare complete small input domains, validate every comparator, search for unsorted outputs, and test deliberately omitted comparators. Compare shared and separately declared gate outputs. |
| Floor and ceiling, §4.14, pp.126–129 | [exact rounding relation](floor-ceiling/rounded.cfr), [sum](floor-ceiling/additivity.cfr), [inequality counterexample](floor-ceiling/inequality-d-counterexample.cfr), [integer parity](floor-ceiling/halves-parity.cfr) | Model mathematical floor and ceiling with exact reals and integer bounds. Distinguish the printed statements from the source programs' modular Q8.8 arithmetic and inconsistent guards. |
| Q8.8 floor and ceiling, §4.14, pp.126–129 | [bytewise sum](fixed-point/add.cfr), [signed division](fixed-point/equation-2.cfr), [compact classifier](fixed-point/equation-3-compact.cfr), [equivalence query](fixed-point/equation-3-equivalence.cfr) | Preserve all original 16-bit inputs, wrapping arithmetic and truncation toward zero. Check derived classifiers against complete independent word arithmetic and the original native relations. |
| XML-digit function equivalence, §4.15, pp.130–133 | [presence control flow](xml-digits/c-base.cfr), [literal SMT points](xml-digits/smt-base.cfr), [C equivalence](xml-digits/c-equivalence.cfr), [SMT mutation](xml-digits/smt-mutation.cfr) | Retain the complete C unsigned 32-bit and SMT 16-bit domains. Compare outputs and distinguish the source point equations from actual early-return reachability. Enumerate both supplied mutations separately. |
| Integer overflow verification, §5.1, pp.134–141 | [signed add](verification/int-overflow/add-overflow-min.cfr), [add mul (PR #178)](verification/int-overflow/add-overflow-mul-min.cfr), [mean overflow](verification/int-overflow/mean-overflow-min.cfr), [Dietz 32-bit](verification/int-overflow/mean-dietz-equiv-floor.cfr), [chunks `a*1024`](verification/int-overflow/chunks-alloc-min.cfr), [`abs` Z3](verification/int-overflow/abs-intmin-z3.cfr), [`abs` bits](verification/int-overflow/abs-intmin-bits.cfr) | Minimize positive 32-bit signed addition/mean/chunk overflows, prove LLVM `__addvsi3` guard and Dietz `floor((a+b)/2)` across all `2^64` pairs (distinguishing Dietz `floor` from C/Z3 truncating `SDiv`), and prove `INT_MIN` is the unique `abs()` counterexample. |
| Population count verification, §5.2, pp.142–152 | [64-bit `a==b`](verification/popcount/popcount64-a-vs-b-equiv.cfr), [64-bit `b==c`](verification/popcount/popcount64-b-vs-c-equiv.cfr), [64-bit `a==table`](verification/popcount/popcount64-a-vs-table-equiv.cfr), [16-bit `a==naive`](verification/popcount/popcount16-a-vs-naive-equiv.cfr), [HAKMEM `% 63`](verification/popcount/popcount32-hakmem-equiv.cfr), [Kernighan 8-bit](verification/popcount/popcount-kernighan-8-equiv.cfr), [Kernighan temporal](verification/popcount/popcount-kernighan-temporal-equiv.cfr) | Native `bv64`/`bv32`/`bv16`/`bv8` proofs over all `2^64` SWAR/table words, 16-bit equivalence, direct end-to-end 32-bit HAKMEM casting-out-63 (`urem 63`), and unrolled + temporal (`--tl 10`) Kernighan loops with mutation counterexamples on Z3. |
| KMP string search verification, §5.3, pp.152–163 | [`ok`](verification/kmp/kmp-ok-equiv.cfr), [`eel`](verification/kmp/kmp-eel-fixed-len10.cfr), [`cocos` 4-stage](verification/kmp/kmp-cocos-fixed-len10.cfr), [`cocos` temporal](verification/kmp/kmp-cocos-temporal-equiv.cfr), [DFA-less `KMP_restarts.c`](verification/kmp/kmp-restarts-eel-equiv.cfr), [`KMP_restarts` temporal](verification/kmp/kmp-restarts-temporal.cfr) | Exact alphabet bisimulations reproduce every CBMC counterexample (`"eeel"`, `"ccocos"`, `"cococos"`, `"coccocos"`), prove fixed `LEN=10` DFA equivalence and bounded DFA-less restart-table equivalence (`T=[-1,0,1,0]`, `[-1,0,0,1,2,0]`) on all 3 backends, and verify both `"cocos"` and `"eex eel"` temporally. |
| Boyer-Moore string search, §5.4, pp.165–170 | [`BM_cat_v1`](verification/boyer-moore/bm-cat-v1-equiv.cfr), [`BM_cat_v2`](verification/boyer-moore/bm-cat-v2-equiv.cfr) | Bounded `LEN=10` verification with exact `read_ops` tracking (`cacat`: brute=7, v1=5, v2=4), equivalence UNSAT on all 3 backends, and buggy-skip (`char3=='a' -> skip=2`) mutation counterexample. |
| Regular expressions, §§6.1–6.2.18, pp.171–203 | [color/colour](regular-expressions/color.cfr), [BSD](regular-expressions/bsd.cfr), [Steven](regular-expressions/steven.cfr), [colors](regular-expressions/colors.cfr), [KLEE div-3](regular-expressions/klee-odd-9bit-00.cfr), [months & dates](regular-expressions/date-either-optdash.cfr), [div-3 DFA & temporal](regular-expressions/div3-dfa-8bit-equiv.cfr), [CBMC 4-stage config](regular-expressions/config-cbmc-stage4-equiv.cfr), [CSV DFA](regular-expressions/csv-az-len5.cfr) | Complete finite languages, bounded whitespace/CSV DFAs, 8-bit & `--tl 5` temporal div-3 DFA equivalence, 4-stage CBMC parser verification (`1.c`..`4.c` vs `libfsm` `config.c`), and proof of the §6.1 KLEE `^(1(01*0)*1)*$` vs `(0|(1(01*0)*1))*` even-multiple discrepancy. |
| Balanced Gray code, §§7.1–7.2, pp.204–211 | [3-bit complete](gray-code/gray-3-all.cfr), [4-bit balanced](gray-code/gray-4-balanced.cfr), [4-bit minimax](gray-code/gray-4-optimize.cfr), [16-state temporal FSM](gray-code/gray-4-balanced-temporal.cfr), [16-state temporal let](gray-code/gray-4-balanced-temporal-let.cfr), [5-bit bitwise](gray-code/gray-5-balanced-bitwise.cfr), [5-bit values](gray-code/gray-5-balanced-values.cfr), [6-bit balanced](gray-code/gray-6-balanced.cfr) | Compare complete 3-bit cyclic Gray codes (12 starting at 0), 4-bit balanced synthesis and exact printed pp. 206–207 witness, 16-state temporal lassos (`--tl 16`), 5-bit bitwise vs integer-value encodings, and 6-bit 64-row synthesis (matching `5.txt`/`6.txt`). Minimax `<< minimize maxChanges >>` corrects the §7.2 `gray_MaxSAT.py` discrepancy. |
| Sudoku variants, §§8.1.1–8.1.6, pp.212–228 | [fixed coordinates](sudoku/book.cfr), [array source vs fixed](sudoku/array-source.cfr), [Greater-Than](sudoku/greater-than.cfr), [Killer](sudoku/killer.cfr), [KLEE `0x3FE` bitmask](sudoku/klee-bitmask.cfr), [SAT one-hot](sudoku/sat-onehot.cfr) | Exact Inkala, Greater-Than (48 unique inequalities; Choco-solver 0.97s; preserves `sudoku_GT.py`'s duplicated `(4,0)<(5,0)` and reversed `cells[3][6]>cells[4][6]`, yielding 69 solutions vs. unique when corrected to `<`), and Killer (25 cages covering 77/81 cells, unique) puzzles; preserves the `sudoku_array.smt` `#x84=9` typo profile (4 solutions) alongside the comment-consistent Inkala profile. |
| Zebra puzzle, §§8.2.1–8.2.4, pp.229–238 | [SMT integers](zebra/smt.cfr), [KLEE guards](zebra/klee.cfr), [CBMC `House` classes](zebra/cbmc-houses.cfr), [SAT one-hot](zebra/sat-onehot.cfr) | Certifies the unique solution across all four paradigms on Choco-solver, Z3, and Alloy, plus sensitivity check relaxing clue 15. |
| Pipe puzzle, §§8.3.1–8.3.2, pp.239–254 | [4×4 no-dangling invariant](pipe/gen-4x4.cfr), [8×16 solver](pipe/solve-8x16.cfr) | Models `gen_pipe_puzzle.c`'s post-`remove_danglings()` invariant and enumerates both exact 8×16 solutions across all three backends. |
| Eight queens variants, §§8.4.1–8.4.4, pp.255–261 | [fixed rows](queens/book.cfr), [`popcnt1` one-hot](queens/one-hot.cfr), [SAT 64-cell](queens/sat-grid.cfr), [bijection 92](queens/bijection-92.cfr), [$D_4$ fundamental 12](queens/fundamental-12.cfr) | Compares integer, SAT, and bijection encodings (all 92 boards) plus declarative $D_4$ lexicographic symmetry breaking enumerating the exact 12 fundamental solutions (which exposed the Choco-solver `DuplicateConstraints` bug fixed in PR #180). |
| Rubik's Cube 2×2×2 & 3×3×3 one-face, §§8.5–8.7, pp.262–272 | [2×2×2 `rdur` SMT](rubik/pocket-rdur-4.cfr), [2×2×2 SAT](rubik/pocket-rdur-sat4.cfr), [2×2×2 temporal](rubik/pocket-rdur-temporal.cfr), [3×3×3 one-face 8-step](rubik/cube3-8step.cfr), [3×3×3 temporal](rubik/cube3-temporal.cfr) | Exact 18-turn facelet permutations: proves 3-turn `rdur` UNSAT, enumerates both commuting 4-turn `rdur` solutions statically and temporally (`--tl 5`), and solves the book's exact 8-step 3×3×3 one-face scramble on Z3 and Alloy. |
| Numberlink / Flow Free, §§8.8.1–8.8.2, pp.272–277 | [7×7 Z3](numberlink/z3-7x7.cfr), [4×4 PCB closure](numberlink/pcb-small-closure.cfr), [4×4 PCB MaxSAT](numberlink/pcb-small-maxsat.cfr), [10×10 PCB SAT](numberlink/pcb-10x10-sat.cfr), [10×10 PCB MaxSAT](numberlink/pcb-10x10-maxsat.cfr) | Certifies the unique 7×7 solution, proves both `<< maximize #EmptyCell >>` and a 17-LOC pure-relational `inverse`/`closure`/`rclosure` model eliminate spurious disconnected SAT loops on 4×4 (without MaxSAT), and checks 10×10 PCB routing SAT feasibility (while tracking 10×10 optimization honestly as `inconclusive`). |
| Europe map coloring MaxSMT, §9.1.1, p.318 | [max/min red](map-coloring/europe-max-red.cfr), [decision bounds](map-coloring/europe-red-ge22.cfr) | 45-country Europe 4-coloring optimizing `#RedMark`: certifies exact max = 22 red and min = 3 red on both Choco-solver and Z3, plus exact `>=23`/`<=2` UNSAT bounds. |
| Popsicles SMT-LIB 2.x, §10.1.1, p.328 | [zero-extended 16-bit](popsicles/smtlib-bv16.cfr), [16-bit wrap contrast](popsicles/smtlib-bv16-wrap.cfr) | Certifies the unique zero-extended optimum `(0, 1, 2) -> 13` and demonstrates why `popsicles.smt` zero-extends to 32 bits to block modular wraparound (`box3=32772 -> 65544 == 8 mod 2^16`). |
| Three mutually orthogonal Latin squares, §12.2.4, p.345 | [3-MOLS(3..8)](orthogonal-latin/mols3-4.cfr) | Proves 3-MOLS(3) UNSAT, enumerates both normalized 3-MOLS(4) triples, synthesizes 3-MOLS(5), and validates the book's published `3-MOLS7.txt` and `3-MOLS8.txt` witnesses on Choco-solver and Z3. |
| Two-pan weighing, §8.9, pp.277–279 | [three weights](weighing/three.cfr), [object on the left](weighing/object-left.cfr), [four weights](weighing/four.cfr) | Distinct weight references on disjoint pans. Compare complete arrangements, mirror pairs and the masses they can weigh. |
| SEND+MORE=MONEY, §8.10, p.279 | [positional arithmetic](alphametics/positional.cfr), [column carries](alphametics/carries.cfr), [nonzero leading digits](alphametics/nonzero-leading.cfr) | Both equivalent encodings retain all 25 source solutions. The conventional refinement has one. |
| Run-limited strings, §8.11, p.284 | [presence along a sequence](run-limited/book.cfr) | A fixed successor chain of optional A features; absence means B. Compare all 548 strings and reject four equal letters at either end. |
| Fred puzzle, §8.12, p.285 | [verdict choices](fred/book.cfr) | Exclusive guilty/innocent states and truth equivalences agree with an exhaustive truth table. |
| Multiple-choice logic, §8.13, p.289 | [answer presence](multiple-choice/presence.cfr) | Optional features express sentence truth; `one` and `no` describe preceding answers. Complete truth-table and native Python/SMT checks establish that only answer E is true. |
| Nonlinear recurrence, §8.14, pp.293–295 | [nonnegative source](recurrence/nonnegative.cfr), [positive prose](recurrence/positive.cfr) | Derived finite bounds preserve the unbounded integer problem. Both variants have two sequences, ending in 3456. |
| Reversed digits, §8.15, pp.295–297 | [full numbers](reverse-digits/full.cfr), [last two digits](reverse-digits/last-two.cfr), [printed SMT variant](reverse-digits/source-smt.cfr) | Complete digit assignments, with equivalent encodings distinguished from the source's different middle-digit coefficient. |
| Keypad rectangles, §8.16, pp.297–299 | [source rectangles](keypad/source.cfr), [strict rectangles](keypad/strict.cfr), [compact geometry](keypad/compact.cfr) | Corner coordinates and derived digits generate four clockwise rotations. Separate degenerate rectangles and distinguish the true divisibility property from the prose and native proof query. |
| Crossword generation, §8.17, pp.300–304 | [string cells](crossword/british.cfr), [integer characters](crossword/british-ascii.cfr), [published fill](crossword/british-witness.cfr) | Retain the full dictionary and all three source grids. Shared cells enforce crossings, and distinct words prevent reuse. Separate synthesis from supplied-fill validation and consult the manifest for backend outcomes. |
| Missing operators, §8.18, pp.304–307 | [symbolic tree](missing-operators/target-0.cfr), [fixed-shape example](missing-operators/fixed-5432.cfr), [family generator](missing-operators/generate.py) | Independent operation features, interval-constrained tree references and local `let` expressions. Preserve all parenthesizations and distinguish a defect in the native operator bindings from the intended problem. |
| Nonogram, §8.19, p.308 | [integer intervals](nonogram/book.cfr) | Preserve the active 20-by-30 puzzle. Complete bitmap agreement with independent pattern search and the native bit-vector model. |
| Feed the kids, §8.20, p.311 | [prose/Python preferences](feed-the-kids/prose.cfr), [SMT preferences](feed-the-kids/smt.cfr) | Distinct fruit references constrained by preference sets. Preserve both source variants and compare complete assignments. |
| Water pouring, §8.21, p.314 | [seven pours](water-pouring/seven-pours.cfr), [six pours](water-pouring/six-pours.cfr), [temporal model](water-pouring/temporal.cfr) | Independent breadth-first search establishes the unique shortest plan. Check state transitions, conservation, and the temporal terminal loop. |
| Committee scheduling, §9.2, p.319 | [membership relations](committees/book.cfr) | Compare all schedules over three labeled hours and prove that two hours cannot suffice. |
| Balanced groups, §9.3, pp.321–323 | [group membership](balanced-groups/membership.cfr) | Four references per group and complete population coverage ensure a partition. Set intersection excludes incompatible pairs; each returned witness is independently validated. |
| Register allocation, §9.4, pp.323–325 | [ten-register palette](register-allocation/palette-10.cfr), [minimum palette](register-allocation/optimize.cfr) | Register presence controls availability; variable references and cardinality of distinct targets enforce the supplied interference sets and argument precolors. |
| Popsicles, §10.1, p.327 | [all feasible purchases](popsicles/purchase.cfr), [optimization](popsicles/optimize.cfr) | Spend exactly $8, matching the native source. Exhaustively check feasible count vectors and the unique maximum of 13 popsicles. |
| Backups, §10.2, p.329 | [placements](backup/feasible.cfr), [optimization](backup/optimize.cfr) | Preserve all source files, capacities, and the required first storage. Validate an optimal placement; independently check every minimum storage selection. |
| VM packing, §10.3, p.332 | [minimum servers](vm-packing/minimum-servers.cfr), [Pareto objectives](vm-packing/pareto.cfr) | References assign each VM to a selected server; separate RAM and storage constraints validate every placement. Preserve the native objective and distinguish the additional resource tradeoff. |
| Social golfer, ch.11, pp.334–336 | [small complete case](social-golfer/2-2-3.cfr), [unrestricted labels](social-golfer/2-2-3-free.cfr), [twenty golfers](social-golfer/5-4-5.cfr), [published schedule](social-golfer/7-3-9-witness.cfr), [53-case table generator](social-golfer/generate_table.py) | Weeks own groups, seats reference golfers, and intersections prevent repeated pairs. Covers all 56 book table entries: Choco-solver validates all 40 `results.tar` schedules plus 9 algebraic affine-plane $AG(2,q)$ / Kirkman $KTS(21)$ / cyclic $\mathbb{Z}_W$ schedules (`7-7-7`, `7-7-8`, `8-8-9`, `9-9-10`, `7-3-10`, `6-4-7`, `8-3-11`, `7-4-9`, `8-4-9`, where Kissat timed out at 24h) and solves 14 additional cases via free synthesis (including `5-3-7`, `5-5-6`, and `9-9-3`); only the 2 Tarry-UNSAT (`6-6-4`, `6-6-7`) and 2 open (`8-4-10`, `9-4-11`) cases remain `inconclusive`. |
| Latin squares, §12.1, pp.337–341 | [integer cells](latin-squares/integers-8.cfr), [shared cube symbols](latin-squares/cube-8.cfr), [column declarations](latin-squares/cube-columns-8.cfr), [reduced square](latin-squares/integers-4-reduced.cfr), [printed order-six square](latin-squares/cube-columns-6-witness.cfr) | Compare integer target sets with exclusive symbol features and one-hot constraints on all three cube axes. Keep unrestricted and reduced squares separate; distinguish complete small cases, the printed witness and source-default order-eight synthesis. |
| Orthogonal Latin pairs, §12.2.1, pp.341–342 | [integer pair codes](orthogonal-latin/arithmetic-8.cfr), [pair objects](orthogonal-latin/references-type-8.cfr), [explicit target union](orthogonal-latin/references-8.cfr), [published witness](orthogonal-latin/arithmetic-10-witness.cfr) | Each ordered symbol pair occurs once. Preserve asymmetric normalization and distinguish small complete sets, free synthesis and exact published witnesses. |
| Knuth's fixed-square mates, §§12.2.2–3, pp.342–344 | [original square (a)](knuth-mates/a-original.cfr), [driver-normalized square (a)](knuth-mates/a-normalized.cfr), [no-mate square (b)](knuth-mates/b-original.cfr), [published mate of (e)](knuth-mates/e-original-witness.cfr) | Distinct mate symbols in each fixed-symbol class express orthogonality. Preserve the published and current-driver coordinate conventions, and separate witness checking from complete search. |
| Mates via transversals, §12.3, pp.345–348 | [candidate features](transversal-mates/a-options.cfr), [exact cover](transversal-mates/a.cfr), [order-8 driver](transversal-mates/driver8-cover.cfr), [sequential 3-MOLS](transversal-mates/seq3-order8-stage3.cfr) | Select $n$ optional features from complete precomputed transversal sets; passes across Choco-solver, Z3, and Alloy on the order-8 driver (70 transversals) and full 3-stage sequential 3-MOLS (`MOLS.py --MOLS3`, orders 3 UNSAT, 4, 5, 7, 8), and Z3 completes all four order-10 Knuth transversal exact-cover proofs (`a`–`d`, including both UNSAT proofs) on Clafer `0.7.0`. |
| Larger published Latin pairs, §12.3, p.348 | [order eleven](orthogonal-latin/arithmetic-11-witness.cfr), [order twelve](orthogonal-latin/references-type-12-witness.cfr), [order thirteen](orthogonal-latin/references-type-13-witness.cfr) | Reproduce every cell of the supplied pairs with arithmetic and reference encodings. These checks validate witnesses; they do not reproduce unrestricted synthesis. |
| Experimental schedules, §12.4, pp.350–351 | [one varying parameter](latin-schedules/1-normalized.cfr), [two parameters](latin-schedules/2-normalized.cfr), [three parameters](latin-schedules/3-normalized.cfr), [printed schedule](latin-schedules/3-witness.cfr) | Days contain computer runs; references select parameter levels. Quantified constraints prevent repeated pairs. Compare complete normalized schedules and distinguish pairwise coverage from all triples. |
| CRC-64-ECMA preimage & fixed points, §§13.1–2, pp.353–360 | [buffer patch #1](crc/crc64/crc64-alter-1-free.cfr), [self fixed point #2](crc/crc64/crc64-alter-2-free.cfr), [recover `undisciplined`](crc/crc64/crc64-undisciplined-unique.cfr), [`CRC64==0` 14-lower](crc/crc64/crc64-zero-14lower-free.cfr), [16-hex suffix](crc/crc64/crc64-zero-16hex-suffix.cfr) | Native `bv64`/`bv8` + indexed sequence CRC-64-ECMA models (`9–41` LOC) solve all KLEE/CBMC cases on Z3 (proving `undisciplined` unique over `26^13` strings and synthesizing a 46-byte self-referential fixed point); full free 16-hex search stays honestly `inconclusive` at 120s (CBMC+Z3 took 8m 30s). |
| CRC parameter recovery, §13.3, pp.361–364 | [CRC-16 tied](crc/cracker/crc-cracker-16-tied.cfr), [CRC-16 source untied](crc/cracker/crc-cracker-16-source-untied.cfr), [CRC-16 temporal](crc/cracker/crc-cracker-16-temporal.cfr), [CRC-16 Modbus](crc/cracker/crc-cracker-16-modbus.cfr), [CRC-32](crc/cracker/crc-cracker-32.cfr), [CRC-64-ISO 1-sample](crc/cracker/crc-cracker-64-iso-1sample.cfr) | Complete native `bv16`/`bv32`/`bv64` Z3 enumeration (including all 21 CRC-64-ISO solutions and a 25-LOC `--tl 18` temporal `abstract final Crc16Lane` LFSR model), isolating the `CRC_cracker.py` untied-sample bug behind the 8 spurious p. 363 CRC-16 solutions. |
| Minimum test suites, §14.2, p.367 | [source lines](test-suite/source-lines-optimize.cfr), [source lines and entries](test-suite/source-lines-and-entries-optimize.cfr), [all recorded lines](test-suite/full-lines-optimize.cfr), [all lines and entries](test-suite/full-lines-and-entries-optimize.cfr) | Optional coverage profiles retain all recorded tests and expand to original test identifiers. Separate the source parser's interpretation from complete executed-line coverage. Consult the manifest for backend outcomes. |
| Circuit tests, §14.3, pp.373–377 | [three symbolic trials](circuit-tests/symbolic-3.cfr), [candidate selection](circuit-tests/activation-optimize.cfr), [observable faults](circuit-tests/observable-optimize.cfr) | Every signal uses optional-feature presence. Minimize input tests under two explicit coverage definitions; compare complete minimum suites and independently simulate each modeled fault. |
| Assignment, §14.5, p.379 | [feasible assignments](assignment/feasible.cfr), [optimization](assignment/optimize.cfr) | Distinct task references, conditional costs, and aggregation. Compare all six assignments and the unique minimum cost of 950. |
| Maximum clique, §14.6, p.383 | [vertex membership](clique/feasible.cfr), [optimization](clique/optimize.cfr) | Retain vertex labels; compare all 25 maximum cliques of size six with independent graph search. |
| Polite customer, §14.7, p.385 | [preserve small notes](polite-customer/preserve-small-notes.cfr), [fewest exchanged notes](polite-customer/fewest-notes.cfr) | Bounded inventory counts, per-denomination contributions and aggregation preserve both source objectives. Compare complete optimal transaction sets. |
| Dorm rooms, §14.8, p.388 | [statement](dorm/prose-optimize.cfr), [dummy population](dorm/dummy-optimize.cfr), [literal native lookup](dorm/source-optimize.cfr) | Roommate references and cardinalities of shared-interest intersections. Separate the source's dummy student and bit-order discrepancy; compare canonical optimal partitions. |
| Can and jar dimensions, §14.9, pp.391–393 | [closed can](vessels/can-optimize.cfr), [open jar](vessels/jar-optimize.cfr) | Nonlinear integer arithmetic with derived bounds preserves the source's no-overflow products, approximate pi and volume interval. Compare complete feasible and optimal dimension sets. |
| Short and long jumps, §14.10, pp.393–395 | [source equations](jumps/source-optimize.cfr), [relative layout](jumps/relative-optimize.cfr), [range boundaries](jumps/boundary.cfr) | Optional short forms, block references and address arithmetic. Preserve the source simplification and separately model signed displacement from the following instruction. |
| Logic circuit synthesis, §§15.1.1–2, pp.396–414 | [4-NAND XOR](synthesis/logic/xor-nand-4.cfr), [3-NOR3 AND](synthesis/logic/and-nor3-3.cfr), [4-gate MAJ3](synthesis/logic/maj3-4.cfr), [5-gate full adder](synthesis/logic/full-adder-5.cfr), [5-NAND XNOR](synthesis/logic/xnor-nand-5.cfr), [2-ANDN AND](synthesis/logic/andn-and-2.cfr) | Wire-index references and truth-table evaluation synthesize minimal circuits over `{NAND}`, Apollo `{NOR3}`, `{AND,OR,XOR,NOT}`, and `{ANDN}`, proving `(k-1)`-gate UNSAT minimality for every target. |
| Program & bit-trick synthesis, §§15.2.1, 15.2.3, pp.415–428 | [mult 12](synthesis/program/mult-12-3.cfr), [mult 123](synthesis/program/mult-123-4.cfr), [UTF-8 AShr](synthesis/program/utf8-ashr.cfr), [UTF-8 LShR](synthesis/program/utf8-lshr.cfr) | Shift-add-sub program synthesis with UNSAT step minimality (`12` in 3 ops, `123` in 4 ops) and TAOCP 7.1.3 Ex 198 22-bit UTF-8 sketching enumerating all 8 `AShr` solutions while proving unsigned `LShR` UNSAT. |
| DFA synthesis, §§15.3.1–2, pp.433–443 | [`001` complete](synthesis/dfa/dfa-001-4.cfr), [`001` source](synthesis/dfa/dfa-001-source-4.cfr), [div-3 split](synthesis/dfa/dfa-div3-4-split.cfr), [div-3 shared](synthesis/dfa/dfa-div3-3-shared.cfr), [div-5 shared](synthesis/dfa/dfa-div5-5-shared.cfr) | Prefix-trie `State` object references synthesize minimal DFAs with `(n-1)`-state UNSAT proofs and independent verification on strings/integers `0..1023`, preserving the `DFA/1.py` leading-zero `"01"` false-acceptance discrepancy. |
| Degree-sequence graph realization, §15.4.1, pp.444–448 | [Pearls unlabeled](synthesis/degree-sequence/pearls-3211111-iso.cfr), [Pearls labeled](synthesis/degree-sequence/pearls-3211111-labeled.cfr), [Wikipedia unlabeled](synthesis/degree-sequence/wiki-32222111-iso.cfr), [non-graphic](synthesis/degree-sequence/nongraphic-66664330.cfr), [default 12-vertex](synthesis/degree-sequence/se-12.cfr) | Unlabeled degree-class `Vertex` references enumerate exact non-isomorphic graph sets on both Choco-solver (`#373`/`#378`/`#380`) and Z3 (2 for `(3,2,1,1,1,1,1)`, 12 for Wikipedia `(3,2,2,2,2,1,1,1)`), alongside all 40 labeled realizations, non-graphic UNSAT, and the 12-vertex `seq.py` default. |
| Toy decompiler reductions & proofs, §§16.3–6, pp.452–475 | [Fahr–Celsius](toy-decompiler/simple/fahr-inverse-100.cfr), [`align2grain`](toy-decompiler/simple/align2grain-equiv.cfr), [`mul31`/opts](toy-decompiler/opts/opt-mul31-gcc.cfr), [64-bit `div_by_mult`](toy-decompiler/div-mult/div-mult-17-equiv.cfr), [deobf/`aha!`](toy-decompiler/deobf/deobf-aha-nop-and-add2.cfr), [rewrite temporal](toy-decompiler/deobf/rewrite-temporal-equiv.cfr), [`t5_obf`](toy-decompiler/tests-equiv/t5-obf-bits32-equiv.cfr), [`aha!` boundary](toy-decompiler/tests-equiv/aha-boundary-neg16.cfr) | Proves 16/32-bit compiler optimization and `aha!` deobfuscation rules on Z3 & Alloy (plus `--tl 4` temporal rewrite invariance), solves full 64-bit unsigned division-by-multiplication (`/10`, `/17` [Z3 #514], `/1234`) in ~5.2s on Z3 LIA (with `div-mult-10-source-smt-bug.cfr` illustrating the `div_by_mult*.s.smt` shift-by-64 truncation bug by hardcoding `q_trunc = 0` at `x = 10`), and isolates the 2 boundary counterexamples `{0, 0x8000}` of `(-x == x)`. |
| Symbolic execution, §§17.1.1–8, pp.479–497 | [XOR swap](symbolic/xor-swap/xor-swap-equiv.cfr), [XOR temporal](symbolic/xor-swap/xor-swap-temporal-equiv.cfr), [endian swap](symbolic/endian-swap/endian-swap-equiv.cfr), [FFT-4/8 real](symbolic/fft/fft8-equiv.cfr), [CRC-32 table](symbolic/crc32-sym/crc32-sym-diff-equiv.cfr), [LCG seed](symbolic/lcg/lcg-3outputs.cfr), [TGIF paths](symbolic/tgif/tgif2-party-min.cfr), [div-by-zero](symbolic/div-by-zero/div-by-zero-bounded.cfr), [merge sort](symbolic/merge-sort/merge-sort-sorted-equiv.cfr) | Verifies static & `--tl 4` temporal XOR swap (plus aliasing bug), 32-bit x86 endianness swap, exact algebraic-real 4- and 8-point radix-2 FFT == DFT over `C^4`/`R^8`, all 256 entries of `4_CRC/1byte_tbl.txt` across all 3 backends, OpenWatcom 31-bit LCG seed recovery (exposing the 2-output collision `{11223344, 1874369009}` and bit-31 unobservability), TGIF 3-path constraints (noting `path.tex` line 321's duplicate `TGIF_CBMC1.c` listing), division-by-zero inputs of death, and 6-element stable merge sort. |
| RGB representation, §18.2, pp.499–501 | [nibble decomposition](html-color/nibbles.cfr), [divisibility](html-color/divisibility.cfr) | Preserve all byte triples, the source's four recognized names and their priority over short hexadecimal form. Separate printed witnesses, branch witnesses and full-domain mismatch queries. |
| Custom string comparison, §18.3, pp.502–503 | [bounded source driver](c-strcmp/source.cfr) | Preserve one lowercase letter followed by NUL in each input. Compare all input pairs and the custom function's exact return value; broader strings are outside this driver. |
| Inverse Base64 decoder, §18.5, pp.508–509 | [named suffix bytes](base64-decoder/named.cfr), [indexed bag references](base64-decoder/indexed.cfr), [output capacity](base64-decoder/capacity.cfr) | Preserve the entire 32-byte input, noncanonical discarded bits, arbitrary stopping byte and unread suffix. Separate full-input synthesis, literal fixtures, complete projected-prefix diagnostics and write-capacity classification. |
| UNIX date/time, §18.4, pp.503–508 | [ordinal epoch day](unix-time/calendar.cfr), [split epoch day](unix-time/split-calendar.cfr), [inverse date](unix-time/day.cfr), [inverse instant](unix-time/instant.cfr) | Preserve every unsigned 32-bit timestamp. Distinguish the faulty month calculation from the correction, stop at the first invalid table read, and retain free clock values in the date-only query. |
| Source calculator, §18.8 | [binary expressions](calculator/binary.cfr), [division errors](calculator/division.cfr), [remainder errors](calculator/remainder.cfr), [full 4-byte LL(1) parser](calculator/general.cfr) | Complete three-token binary sublanguage plus faithful full 4-byte `calc.c` scanner/parser verified on Choco-solver and Z3 against compiled C: unary minus, parentheses, whitespace, dead trailing-junk acceptance, `^` ADD_OP infinite loop, missing `')'` error, signed-char `isdigit(ch<-1)` UB, and `--d` UNSAT. |
| Inverse LZSS decompression, §18.6 | [stream semantics](lzss/stream.cfr), [15-byte source](lzss/input-15.cfr), [16-byte source](lzss/input-16.cfr), [14-byte attempt](lzss/input-14.cfr), [memory-error faults](lzss/memory-errors.cfr) | Preserve flags, token boundaries, initialized ring reads and incomplete tails (64 and 32 inverse inputs, minimum safe size 15), plus exact 14-token memory-error model synthesizing line-36 literal OOB, line-46 copy OOB, and line-45 uninitialized `text_buf[4078..4095]` reads on both 15-byte and 16-byte (`input[11]=='u'`) drivers. |
| Truncated `strtodx` power table & conversion, §18.7 | [ASCII parser](strtodx/parser.cfr), [entry-6/7/8 faults](strtodx/fault-6.cfr), [power-table classifier](strtodx/access.cfr), [exact rational conversion](strtodx/conversion.cfr), [IEEE 754 `double` spot-checks](strtodx/conversion-double.cfr) | Preserve the full seven-byte NUL-terminated radix-ten driver up to `powersOf10[6..8]` faults, exhaustively classify exponents `0..307`, verify in-bounds parser conversion (`|exp|<=63`) via Z3 `real` synthesis (`conversion.cfr`), and run 5 constant IEEE 754 binary64 `double` scaling/overflow spot-checks (`conversion-double.cfr`) against compiled `strtodx.c` (non-standard `S/s/F/f/D/d/L/l` markers, fractional truncation toward zero, and `main()` int32 overflow UB). |
| Boolean quantifiers, §20.1, p.536 | [presence strategies](quantified-logic/presence-aee.cfr), [explicit truth domain](quantified-logic/prefix-aee.cfr) | Both encodings cover all eight universal/existential prefixes; compare with exhaustive quantifier evaluation and complete winning strategies. |
| Boolean identities, §20.2, p.537 | [presence counterexamples](quantified-logic/counterexamples-a.cfr), [universal identity](quantified-logic/identity-a.cfr) | Optional variables test counterexamples; an explicit truth domain supports direct universal quantification. The first identity is false; the other two hold. |
| Game of Life reversal and Garden of Eden, §21.1.1, pp.539–545 | [diamond static](cellular-automata/gol-reverse-diamond.cfr), [diamond temporal](cellular-automata/gol-reverse-diamond-temporal.cfr), [Space Invader](cellular-automata/gol-reverse-invader.cfr), [Eden source](cellular-automata/gol-eden-source.cfr), [Eden infinite](cellular-automata/gol-eden-infinite.cfr) | Optional cell features and neighbor cardinalities model B3/S23. Compare all 6 diamond predecessors (static and two-state temporal), synthesize a 10×13 Space Invader predecessor, and prove the 9×11 Steven Eker Garden of Eden UNSAT (both source zero-border and unconstrained 11×13 outer ring) after checking consistency targets. |
| Game of Life still lifes, §21.1.2, pp.545–554 | [3×3 all](cellular-automata/gol-still-3x3.cfr), [4×4 all](cellular-automata/gol-still-4x4.cfr), [4×4 max density](cellular-automata/gol-still-max-4x4.cfr), [5×5 max density](cellular-automata/gol-still-max-5x5.cfr) | Enumerate all 12 labeled 3×3 still lifes (5 D4 orbits matching the 5 printed RLE outputs) and all 83 4×4 still lifes; optimize maximum live cells (`8` on 4×4, `16` on 5×5) and reject higher counts. |
| 1D cellular automata, §21.2, pp.554–556 | [Rule 90 static](cellular-automata/ca1d-rule90-p3-static.cfr), [Rule 90 temporal](cellular-automata/ca1d-rule90-p3-temporal.cfr), [Rule 30 source shift-1](cellular-automata/ca1d-rule30-source-shift1.cfr), [Rule 110 source vs Wolfram](cellular-automata/ca1d-rule110-source-p3-temporal.cfr) | Static unrolled and cyclic-tick temporal lasso (`--tl 3`) encodings over 15 wrapped cells. Preserve the source bit-reversal discrepancy (`rules = rules[::-1]`, so `RULE=110` runs Wolfram 118 and `RULE=30` runs Wolfram 120) alongside standard Wolfram rules. |
| Ménage seating, §22.3, pp.576–577 | [three couples](menage/3.cfr), [four](menage/4.cfr), [five](menage/5.cfr), [either sex first](menage/both-3.cfr) | A circular successor relation excludes spouses on both sides. Distinct references preserve every participant; an optional sex-swap feature distinguishes the book's two counting conventions. |
| Dependency order, §22.4, pp.577–580 | [prerequisite references](dependency-order/order.cfr) | Refinements specify each task's prerequisites; distinct positions order the tasks. Compare every topological order with the native assertions and an independent search. |
| Stable marriage, §22.6, pp.596–598 | [pair presence](stable-marriage/presence.cfr), [spouse references](stable-marriage/references.cfr) | Compare exclusive pair choices with reciprocal references and derived ranks. Both preserve the source preferences and exclude every blocking pair. |
| Toy-level SAT/SMT solvers, §§23.1–3, pp.605–627 | [`POPCNT4` CNF](solvers/popcnt4/popcnt4-cnf.cfr), [8-bit factor](solvers/sat-wl/factor8-221.cfr), [MK85 4-bit adder](solvers/mk85/adder4-bvadd4.cfr), [MK85 GCD](solvers/mk85/gcd-optimize.cfr), [MK85 barrel shifter](solvers/mk85/shifter-shl-masked.cfr), [Poor Man's MaxSMT](solvers/mk85/maxsmt-step-b0-final.cfr), [`binsearch` temporal](solvers/mk85/binsearch-temporal-equiv.cfr) | Complete multi-backend enumeration of all 70 `POPCNT4.cnf` models (vs `4..4` group cardinality), 8-bit factorization (`221`, all 7 pairs of `210`, prime `251` UNSAT), Tseitin 4-bit adder (all 16 models), `GCD[861,3969,840] = 21`, MK85 32-bit barrel shifter (proving SMT `bvshl` unique `(0x02468acf, 3)` while prose `a>>b` is UNSAT), bit-by-bit MaxSMT popsicles steps, and `--tl 6` temporal `binsearch.c` verification over all 32 sorted indices. |
| Chapter 4 Proofs, §§4.1–7, §§4.9–13, pp.102–125 | [64-bit bizarre XOR](proofs/xor/bizarre-64-equiv.cfr), [8-bit mul miter](proofs/xor/mul8-equiv.cfr), [quantified 4-bit](proofs/xor/quantified-4bit-valid.cfr), [64-bit unsigned Dietz](proofs/dietz/unsigned-64-equiv.cfr), [ADD/SUB swap](proofs/swap/addsub-bv32-equiv.cfr), [simplify](proofs/simplify/hexrays-int-equiv.cfr), [64-bit bitrev](proofs/bitrev/bitrev64-involutory.cfr), [ITE](proofs/ite/ite-equiv.cfr), [branchless `abs`](proofs/abs/abs32-equiv.cfr), [branchless `min`/`max`](proofs/minmax/minmax32-signed-equiv.cfr), [`haszero`](proofs/haszero/haszero32-converse-dir.cfr), [`bvashr`](proofs/bvashr/bvashr32-equiv.cfr) | Complete 32/64-bit equivalence proofs on Z3 (14/14, including 10 native `bv<N>` proofs and 1 `real` proof) plus the non-`bv` integer/Boolean subset on Choco-solver (4) and Alloy (2), exposing four source bugs/subtleties: `XOR_SAT` prose sign typo, `Dietz_EN.tex` Aha! `>>s` vs `LShR`, `xor_swap_Z3_check.py`'s weak XOR invariant, and `nozerobytes.smt`'s omitted soundness converse (plus a real-domain companion to `simplify.py` showing why `6 < x < 7` requires integer `x`). |
| MaxSAT/MaxSMT remaining, §§14.3–4, pp.377–379 | [fanout fault optimize](circuit-tests/fanout-optimize.cfr), [`s->q=1` undetectable](circuit-tests/fanout-sq1-undetectable.cfr), [GCD(14,8)](gcd-lcm/gcd-14-8-optimize.cfr), [GCD(300,333,900)](gcd-lcm/gcd-300-optimize.cfr), [LCM(4,6)](gcd-lcm/lcm-4-6-optimize.cfr) | Full 50-wire/branch single-stuck-at fault model of Knuth TAOCP 7.2.2.2 Fig. 40 symbolically proving `(s->q=1)` undetectable (masked by `p=1`) and certifying Knuth's exact minimum of 5 test vectors, plus GCD and LCM MaxSMT objectives. |
| Equations remaining, §§3.2–18, pp.49–100 | [XKCD BV16](menu/smt-bv16.cfr), [16/32-bit `modinv`](modinv/modinv-16-true-inv3.cfr), [KLEE C paths](school-equations/klee-eq1-paths.cfr), [Knuth 114(a)](minesweeper/knuth114a-stage3.cfr), [spreadsheet & unsat core](spreadsheet/circular-diag-one.cfr), [Black Box 4×4 & 8×8](tomography/black-box-4x4.cfr), [TAOCP Ex 15](taocp-ex15/ex15-4bit.cfr), [32-bit `LZCNT`](de-bruijn/leading32-lookup-equiv.cfr), [Chekhov cloth](chekhov-cloth/cloth.cfr) | Completes every eligible Chapter 3 problem: exposes `modinv.smt`'s MSB-mask bug selecting `0x2AAB` (`3*0x2AAB == 0x8001 != 1`) over true inverse `0xAAAB`, reproduces Knuth 114(a)'s exact 3-stage deduction (`28 -> 8 -> 1`) without fake borders, adds Eric Solomon Black Box ray-tracing reconstruction & 8×8 temporal physics, all 128 TAOCP 7.1.3 Ex 15 pairs, full 32-bit `LZCNT` on Z3 (using native `bv32`), and Chekhov's cloth problem `(63, 75)`. |
| Everything Else remaining, §§22.1–8, pp.570–610 | [Knuth MUS/MCS](mus/muser2-8-unsat.cfr), [regex backrefs & factorization](regex-sat/factor-15.cfr), [MK85 4-bit `tsort`](dependency-order/mk85-4bit-unsigned.cfr), [Z3 & feature-model pkg mgr](package-manager/fm-p1-p7-opt.cfr), [SAT `mux` pkg mgr](package-manager/sat-test1-opt.cfr), [pentomino 8×8 & mutilated board](tiling/pentomino-8x8-hole.cfr), [Kangaroo 5-part packing](tiling/kangaroo-5-7x8-sat.cfr), [Job-Shop 3×3 & 10×10 SAS](job-shop/jobshop-10x10-m842.cfr) | Completes Chapter 22 across Z3, Alloy, and Choco-solver: proves MUSer2's 8-clause MUS irreducible + all 7 single-clause MCSs, models `^(11+?)\1+$` regex factorization across all 3 backends (`15`, `91`, prime `17` UNSAT), resolves MK85's 4-bit unsigned comparison semantics, exposes `dependency.py`'s `999`-sentinel flaw via an idiomatic optional-feature Clafer model, factors 12-pentomino exact cover, and solves the 100-task 10×10 SAS job-shop on Z3 in 2.17s. |
| Surd, CPU/shellcode synthesis & hash cryptanalysis, §§3.17, 15.2.2, 15.2.5, 19.2, 19.2.7 | [surd `x^y=19487171`](surd/surd-19487171.cfr), [Rockey 4-reg CPU](synthesis/rockey/rockey-3step.cfr), [universal ASCII const load](synthesis/ascii-load/load-0badf00d-4step.cfr), [`megahash` collision & rank](crypto/megahash/megahash-4round-collision.cfr), [64-bit simple hash](crypto/simple-hash/hash-preimage-all16.cfr) | Proves `(11,7)` unique under `bvmul_no_overflow` vs spurious modular `2^32` cube root; synthesizes Rockey 3-step program + 2-step UNSAT + 4/5/6-step witnesses; models `{AND,XOR,SUB}` ASCII constant loaders in a sound 32-bit known-bit abstract domain (synthesizing universal loaders over all `2^32` initial `EAX` values and rejecting the book's p. 432 8-step alphabetic sequence for `0x0`, which returns `0x40404040` on `EAX=0`); proves `crypto/1.c` `megahash` has GF(2) rank 87/128 (9-LOC `bv32`, book target UNSAT; synthesizes 128-bit collision); and enumerates all 16 exact 64-bit preimages of `crypto/hash/3.py` plus `4.py`/`5.py` via a 9-LOC native `bv64` model in `0.75s` on Z3. |

The encoding manifest links the exact source files for every model. These
programs are references, and the independent checks guard against
incorrect translations and source/edition drift. Original source files remain
external to this collection.

The known subset is `{-3,-2,5}`. The optimal purchase is no single popsicles, one
three-pack and two five-packs. The Sudoku source and the independent search agree
on the same unique board. These are results for these concrete instances, not
proofs of arbitrary-size families.

## What the encodings teach

**de Bruijn magic word.** The [original program](https://smt.st/current_tree/equations/de_bruijn_SMT/64.py)
requires 64 distinct six-bit windows of a 64-bit word, with bit 63 absent.
Its arithmetic right shifts therefore insert zeros. The final windows are
shorter fragments padded with zeros; replacing them with circular windows
would change the constraints.

Each Clafer position owns an optional `bit` and an integer `window`, and its
`successor` reference points to the next more significant position. The final
position has no successor. The weighted encoding counts feature presence at
six successive positions. The recursive encoding uses the successor window's
low five bits and inserts the current bit. Cardinality of `Position.window.dref`
requires every value from 0 to 63 exactly once.

The decoder checks the complete successor chain and every window using
independent integer shifts. It also checks the source lookup for all 64
single-bit arguments. Free synthesis and validation of the printed word
`0x79c52dd0991abf60` are separate workloads; neither is complete enumeration.
The equivalence query leaves all input bits free and asks whether the two
window definitions can disagree, after checking consistent boundary inputs.
Choco-solver checks both synthesis encodings and both printed-word witnesses; the
corresponding Z3 and Alloy workloads are resource-limited. The full-input
Clafer equivalence query remains inconclusive on every backend.

Mathematically, if `W[i]` is the six-bit window at position `i`, then
`W[i] = bit[i] + 2*(W[i+1] mod 32)`, with `W[63] = bit[63]`.
Induction from the last position establishes the two window formulas' equality.
The native solver separately proves that the original signed shifts agree with
zero-extended extraction under the source's sign-bit guard. These arguments
remain distinct from the unfinished Clafer proof query.

**Latin squares.** An integer cell references one symbol in `0..order-1`.
Each row and column must contain `order` distinct targets. In the incidence
cube, an exclusive group chooses one optional symbol feature per cell;
additional `one` constraints require each symbol exactly once in every row
and column. This directly expresses the three one-hot axes in the
[source constraints](https://smt.st/current_tree/latin/latin_utils.py).

The two cube layouts use different declaration structures. One inherits all
symbol features from a shared `Cell`; the other declares them within each
column of `Row`. Both decode to the same square. The shared layout exposes
many internal identity variants in Alloy's order-four enumeration. Reaching
the instance cap does not establish completeness, even when all decoded
instances are valid. The column layout completes both order-four enumerations
and duplicate-symbol rejection checks on all three backends. The checker
compares decoded sets and still requires conclusive enumeration below the cap.

Reduction fixes the first row and column to ascending symbols. It selects a
proper subset of the labeled squares, so reduced models are explicit imports
with additional constraints. Independent permutation search supplies the
complete small solution sets. The printed order-six square and the source
driver's order-eight default have separate witness and synthesis checks.
Every decoded instance is checked for missing cells, invalid symbol choices,
and row or column repetitions.

Native checks execute the original CNF-generating library and solve its
clauses with Z3. The library stores bit vectors most-significant-bit first,
so its cube index and decoded symbol number have reversed order. The checker
preserves that convention when comparing symbols and normalization. The
original external SAT executables and randomized driver modes have not been
run. The supplied order-180 square passes independent row/column validation;
its Clafer reproduction remains separately pending.

**Orthogonal Latin pairs.** The arithmetic encoding assigns each coordinate
the code `order * first + mate`; all codes must be distinct. Explicit symbol
bounds and an integer range containing every pair code avoid overflow. The
reference encoding instead lets each cell choose a fixed ordered-pair object.
Rows and columns project its two symbol references separately. The `Symbol`
enum represents the square's multi-valued alphabet; it does not encode a Boolean.

The full target set can be written as `Cell.dref` or as the union of every
coordinate's target. Both forms are retained. Long explicit unions expose the
release frontend defect addressed by [PR #161](https://github.com/gsdlab/chocosolver/pull/161);
these compilation failures are recorded separately from solver resource limits.
Complete order-three checks
agree on 72 unrestricted pairs and one normalized pair. Larger profiles
separate free synthesis from validation of the exact published squares.
Every emitted instance is checked for both Latin properties, ordered-pair
coverage, auxiliary values and reference targets.

The [source driver](https://smt.st/current_tree/latin/MOLS_naive/MOLS2_par.py)
normalizes a freely chosen first square by fixing its first row and column;
only the mate's first column is fixed. Reducing both squares would change
the problem. For a supplied first square, the current driver permutes its
rows and columns before search. The published Knuth outputs retain the
original square instead. Separate models preserve these two conventions.
Applying the same permutations to the mate, then relabeling its symbols by
its first column, gives a checked reversible correspondence.

**Fixed-square mates and transversals.** When the first square is known,
orthogonality says that its cells carrying any one symbol contain every mate
symbol once. The integer models express these distinct-value constraints
directly. Independent exact-cover search confirms two canonical mates for
Knuth (a), none for (b), six for (c), and none for (d). These independent
results do not turn an unfinished Clafer search into a proof. The published
mates also have separate checks that bind each witness completely. The
claimed total for (e) is not reproduced; its supplied witnesses and synthesis
profiles remain distinct from full enumeration.

The [transversal formulation](https://smt.st/current_tree/latin/MOLS_transv/main_EN.tex)
first enumerates every set of cells containing one cell per row, column and
first-square symbol. A `10..10` group selects ten such candidates by presence;
`one` constraints cover each cell exactly once. The candidate lists are
preprocessing, and the native checker compares them with the original
enumerator before comparing exact-cover solutions.

Each symbol class of a mate is a transversal. Conversely, a partition into
transversals gives a mate: label a transversal by the row where it meets
column zero. This fixes the mate's first column and gives a bijection between
exact covers and canonical mates, provided the candidate list is complete.
The checker validates the selection base before accepting an empty result
and reconstructs every returned mate from the selected cells. Native UNSAT
proof-certificate validation remains separately pending.

This formulation exposed a separate Alloy structural-count defect:
integer wraparound allowed a `10..10` group to contain 42 children.
[PR #172](https://github.com/gsdlab/chocosolver/pull/172) bounds the count using
all scoped direct and inherited children. Successful reproduction of the
selection base with that fix does not establish completion of the full
exact-cover search; patched outcomes remain separate in the manifest.

**Experimental schedules.** The [source tables](https://smt.st/current_tree/latin/practice.tex)
assign four computers to four fixed compilers. A day contains one run on
each computer, with references choosing optimization, framework and system
levels. Within-day distinctness and pairwise comparisons between runs express
the Latin and orthogonality requirements. Complete normalized solution sets
contain four schedules for one varying parameter, two for two parameters,
and two for three parameters. Printed schedules are also checked separately.

The source's claim that sixteen runs test every compiler/optimization/framework
triple is incorrect: there are 64 such triples and the table contains sixteen.
The models preserve the printed schedules and establish pairwise coverage,
including day and compiler. The source checker reads both the LaTeX grids
and the final schedule tables and compares every value with the retained
fixtures. Pairwise coverage alone does not establish the best combination
when performance depends on higher-order interactions.

**C unit examples.** The [color classifier](https://smt.st/current_tree/KLEE/color.c)
returns four distinct codes for its recognized names, then prefers abbreviated
hexadecimal form whenever each byte has equal nibbles. It falls back to full
hexadecimal form otherwise. The models preserve those four source labels and
codes; they do not implement a complete CSS color-name catalogue.

The nibble model decomposes every byte as `16 * hi + lo`, with both parts in
`0..15`. The alternative tests divisibility by 17. These characterize the same
repeated-nibble bytes. Optional features carry these predicates and an exclusive
group chooses the representation. The branch guards cover every byte triple,
and decomposition gives each byte exactly one pair of nibbles. Printed-witness,
branch-witness and full-domain return-code mismatch checks remain separate.
The native checker compiles the original C function and checks every byte triple
against the divisibility formula. Its eight semantic branch classes are not a
rerun of KLEE's LLVM path enumeration.

The [custom comparison driver](https://smt.st/current_tree/KLEE/strcmp.c) restricts
each input to a lowercase letter and a NUL terminator. The model retains those
buffers, the unsigned-byte difference and its normalized sign. Independent
byte-string comparison and execution of the original C function agree on all
allowed inputs. The source's custom function returns exactly `-1`, `0` or `1`;
the [general `strcmp` contract](https://man.openbsd.org/strcmp) concerns the sign. Longer strings and arbitrary
byte buffers remain outside this profile.

**UNIX date/time.** The [original driver](https://smt.st/current_tree/KLEE/klee_time1.c)
accepts every unsigned 32-bit timestamp. Both encodings retain that full domain,
ending at `2106-02-07 06:28:15 UTC`. They separate the epoch day from the clock;
the independent checker reconstructs the timestamp. Gregorian year boundaries
replace the source year loop with an exact count of preceding leap days, and
a shared month catalogue replaces the month loop with interval selection.

The ordinal encoding uses an epoch-day attribute. The split encoding instead
uses a quotient and remainder in base 365, carries leap days across those
blocks, and stores the year as an offset from 1900. The radix does not change
the calendar. Its smaller integer domain avoids the translation-capacity error
that Alloy reports for the ordinal encoding. Every intermediate expression
fits the selected integer bit width; the independent oracle checks both
representations against every UTC day in the source range.

The faulty source subtracts 1900 before the month loop tests for a leap year.
It treats 2000 as an ordinary year: dates from February 29 shift forward,
and December 31 reaches month index 12. The next month-length lookup is
already out of range, before either the assertion or the month-name lookup
described in the book. `invalidMonth` represents that first invalid read.
It makes no claim about subsequent undefined C behavior. The switch and
array variants share this same boundary. Separate configurations apply
the corrected leap test.

The inverse queries follow the actual source:
[February 22, 2022](https://smt.st/current_tree/KLEE/klee_time3.c) and
[February 22, 2022 at 22:22:22](https://smt.st/current_tree/KLEE/klee_time4.c).
The prose's February 2 is inconsistent with its code and printed result.
The date-only query leaves all 86,400 clock values available; its printed
timestamp is one witness. The precise-time query has the unique timestamp
`1645568542`. Checks separate literal witnesses, the complete projected set
of faulty days, corrected-model safety and inverse queries. They do not
enumerate all `2^32` full timestamps.

Native checks observe the corrected source's printed fields at every UTC
day boundary, with additional clock and range-boundary cases. Both faulty
sources receive a guard that reports the first invalid read. In the inverse
sources, terminal assertions report a hit; all clock values on the target
day are executed. These adaptations preserve the arithmetic and predicates;
they do not rerun KLEE or execute an invalid table access.
Both representations pass all workloads on Choco-solver and Z3. Alloy cannot translate
the ordinal integer scope. The split representation translates but reaches the
query limit in each workload; its exact-instant enumeration and printed-witness
steps finish before later negative checks reach that limit.

**Inverse LZSS decompression.** The two source drivers request the exact
23-byte text `Buffalo buffalo Buffalo`, using
[15 input bytes](https://smt.st/current_tree/KLEE/klee_lzss1.c) or
[16 input bytes with byte 11 fixed to `u`](https://smt.st/current_tree/KLEE/klee_lzss2.c).
The model covers fully initialized, in-bounds executions producing the entire
target. The source ignores the decoder's return value; paths that leave output
uninitialized or access invalid memory remain separate from this profile.

Input bytes have unique positions and may repeat values. Tokens reference
their controlling flag and data bytes; predecessor links determine the input
and output cursors. Each flag controls eight tokens, least significant bit
first. A token is either a literal or a copy of three through eighteen bytes.
Unused flag bits remain free. The final choice also preserves input exhaustion
after a new flag or the first byte of an incomplete copy, which emits no output.

The ring starts with spaces in slots `0..4077`; its final eighteen slots are
uninitialized. Writes start at slot 4078 and wrap after slot 4095. For each
copied byte, the model finds an earlier write to that slot, including a write
earlier in the same copy. Otherwise the read must come from the initialized
space region. With only 23 output bytes, each ring slot is written at most
once. Ring addresses use a high nibble and a low byte, keeping the model's
integer scope small while preserving wraparound.

The [copy-range alternative](lzss/table-stream.cfr) keeps the same stream
structure but replaces the ring-read quantifiers with all matching copy
ranges for this fixed target. Generation considers every offset and length;
a separate mutable-ring simulation checks the ranges, including overlapping
copies. This specialization preserves the compressed-input domain.

The independent oracle examines every ring offset and legal copy length at
each target position. Dynamic programming accounts for the flag byte needed
every eight tokens, proving a minimum of fifteen bytes. Enumerating all bounded
plans, unused flag bits and legal incomplete tails gives 64 inputs for the
first driver and 32 for the second. The source's comment that its fourteen-byte
attempt failed is distinct from this exhaustive oracle proof. Clafer checks
separate synthesis, exact printed witnesses, complete instance sets and the
fourteen-byte no-input query; the latter first requires a valid consistency
witness from the fifteen-byte model.

Choco-solver completes all seven ring-model checks, including both exact
input sets and the fourteen-byte impossibility query, and also completes all
seven copy-range checks (the fourteen-byte impossibility query passes in `73s`
on `0.7.0`). Z3 validates the printed 15- and 16-byte ring witnesses via merged
PR #177 while negative UNSAT scenarios and full synthesis exceed the timeout;
Alloy remains resource-limited across both variants.

The [book's raw fifteen-byte witness](https://smt.st/current_tree/KLEE/LZSS_EN.tex)
ends in `0xf4`, while its later formatted C string ends in `0xf5`. The raw input
produces the target. The formatted variant writes an extra trailing space,
exceeding the source's 23-byte destination. Both remain distinct fixtures,
and the safe-input model must reject the formatted variant.

Native checks replay the complete oracle sets through the unchanged decoder,
after independently verifying that every ring read is initialized. A larger
destination makes the formatted variant's extra write observable without an
overflow. An additional unconstrained sixteen-byte diagnostic covers legal
incomplete-copy tails; it explicitly omits the second driver's `u` constraint.
No KLEE execution or behavior after invalid accesses is claimed.

**Truncated `strtodx` power table.** The [source driver](https://smt.st/current_tree/KLEE/strtodx.c)
passes a seven-byte NUL-terminated buffer to `strtodx(buf, NULL, 10)`. Its
`powersOf10[]` array comments out `1e64`, `1e128` and `1e256`, leaving only
indices `0..5`. After whitespace, optional sign, mantissa digits with at most
one decimal point, and an optional exponent introduced by any of `EeSsFfDdLl`,
the clamped magnitude `0..307` selects table entries by set bits; the first
out-of-bounds read can be index `6`, `7` or `8`.

Because the seven-byte driver holds at most six fractional digits and four
exponent digits, saturating the raw decimal exponent accumulator at `313`
preserves `min(abs(-fractional ± raw_exp), 307)` identically across all
`7 * 2 * 10,000` combinations (checked exhaustively in `tests/test_strtodx.py`).
The [ASCII parser](strtodx/parser.cfr) keeps all seven bytes, models parsing up
to the first invalid read (stopping before undefined array access, floating-point
arithmetic and `main()`'s double-to-int cast), and uses distinct names
(`mantissaStop`, `exponentStop`, `expValue`, `expNegative`, `expPositive`) to
avoid name shadowing in `claferc -m clafer`. The separate
[power-table classifier](strtodx/access.cfr) isolates and exhaustively enumerates
all 308 clamped exponents `0..307`.

Choco-solver and Z3 pass all 14 exact fixtures (including the
published KLEE witness `.0f-79\0`, which reaches `powersOf10[6]` with clamped
magnitude 80), synthesize valid seven-byte fault inputs for each missing index
`6`, `7` and `8` (in ~1.7–2.0s each, versus 3m23s reported for KLEE), reject
negative scenarios, and complete the 308-case table classification. Alloy
exhausts Java heap on the 13-bit parser scope (`--maxint=4000`) and times out on
308-model 10-bit table enumeration. Native replay compiles the unchanged
`strtodx()` parser with `cc`, guarding `powTab[i]` before any out-of-bounds read
at `i >= 6`, and confirms exact `endPosition` and `invalidRead` agreement across
351 inputs covering all 308 magnitudes, all 10 exponent markers and high-bit
bytes (0.19s). Separate `strtodx/conversion.cfr` (Z3 `real` parser model) and
`strtodx/conversion-double.cfr` (5 constant IEEE 754 binary64 `double` scaling
and int32-range arithmetic spot-checks, with no free inputs) check in-bounds
conversion outcomes against compiled C.

**Source calculator.** The [source interpreter](https://smt.st/current_tree/KLEE/calc.c)
uses integer arithmetic, despite its introductory floating-point comment.
The driver provides four bytes and fixes the last to NUL. The binary model
covers exactly `digit operator digit NUL`, with `+`, `-`, `*`, `/` and `%`:
500 expressions, including twenty explicit zero-divisor outcomes. Optional
operator features and an `xor` outcome distinguish a numeric result from
an error without assigning a value to undefined arithmetic.

An implication does not make a partial arithmetic term defined. The result
constraints therefore use a denominator that substitutes one when the source
right operand is zero; the explicit outcome rules still forbid returning a
division or remainder result in that case. Complete instance sets, printed
`5/0` and `5%0` witnesses and negative scenarios pass all three backends.

Every defined execution reaching division or remainder by zero in this driver
fits the binary fault model: two operands and an operator need at least three
characters. With only three content bytes, each operand must be one digit,
the operator must be `/` or `%`, and the right digit must be zero. Unary signs,
whitespace, parentheses or additional digits cannot fit that failing path.
There are ten inputs for each error. An instrumented native checker confirms
these families over every possible driver buffer and checks all 500 binary
results. It traps exits, stops before undefined operations or invalid accesses,
and detects the source's nonadvancing caret loop; it does not execute KLEE.

The binary model is a proper sublanguage of the source parser; the separate
[full 4-byte LL(1) parser](calculator/general.cfr) models unary minus,
parenthesized expressions, whitespace, and every scanner/parser path. The source
returns before its trailing-junk check, recognizes `^` without advancing the
evaluation loop, and can pass negative `char` values outside the permitted
`isdigit` argument domain. These observations are retained without treating them
as ordinary arithmetic results.

**Inverse Base64 decoding.** The [source driver](https://smt.st/current_tree/KLEE/klee_base64.c)
requires a returned length of sixteen and output bytes `0..15`. Its 32-byte
input has a NUL at position 31. The decoder scans to the first non-alphabet
byte; its length calculation returns sixteen exactly when that scan finds
22 alphabet bytes. Modeling this accepted-input shape therefore preserves
every successful, defined execution of the driver.

Five complete quartets and one final pair compute the sixteen output bytes.
Division and remainder preserve the source's unsigned-byte casts without
requiring oversized intermediate products. The outputs fix the first 21
alphabet symbols; the final symbol has sixteen possibilities because four
low bits are discarded. Position 22 can hold any of the 192 non-alphabet
bytes. Positions 23–30 are unread and remain independently free; position
31 retains the driver's NUL constraint. This gives `16 * 192 * 256^8` accepted
raw inputs by the source correspondence argument, not by exhaustive solving.

The named model gives each unread byte a declaration. The indexed alternative
uses eight bag references with distinct positions: equal byte values are legal,
so a set reference would impose the wrong constraint. The checker reconstructs
all 32 bytes and validates every sextet, character mapping and output byte.
Projected-prefix checks fix the stopping byte and unread suffix to zero and
block each returned final symbol until all sixteen prefixes are exhausted;
they do not enumerate the unrestricted input family or internal object identities.

The [printed input](https://smt.st/current_tree/KLEE/base64_EN.tex) ends its
alphabet prefix with `D+`, while canonical encoding ends with `Dw==`.
Both discard the same low bits in this decoder. The original raw input,
the book's manually padded form and the canonical padded form are distinct
fixtures. Native checks execute the unchanged C decoder with its original
output capacity for all final-symbol/stopping-byte combinations and all
uniform suffix values. Mixed suffixes rely on the unchanged source read
footprint; they are not exhaustively executed.

The separate capacity model covers every prefix length `n` from zero through
31. The source writes `floor(3*n/4)` decoded bytes and a terminating NUL,
so lengths 23–31 exceed the driver's 17-byte output capacity. A separate
native check observes the unchanged function's writes using a safe 24-byte
destination at each prefix length. It then compares those footprints with
the original capacity. This checks the source buffer-size error without
executing an overflowing driver call or rerunning KLEE's path enumeration.
Both input representations pass synthesis, fixture and complete projected-prefix
checks on Choco-solver and Z3; Alloy reaches the query limit. The complete capacity
classification passes on all three backends.

**Sorting networks.** The source supplies a
[four-input network](https://smt.st/current_tree/proofs/sorting_network/4.py)
with five comparisons in three layers, and a
[32-input network](https://smt.st/current_tree/proofs/sorting_network/32.py)
with 185 comparisons in fourteen layers. Both use ascending compare-and-swap.
Inputs may repeat. Every published comparator remains in the base models;
files named `broken` are explicitly separate diagnostic mutations.

An optional wire represents zero when absent and one when present. A comparator
defines `low` with AND and `high` with OR. The integer encoding defines the
same two outputs with conditional min/max expressions. It writes numeric
targets explicitly, such as `gate0.low.dref`: a conditional selecting the same
inherited reference declaration in both branches can otherwise make equality
compare reference instances. The documented
[implicit-reference comparison preference](https://github.com/gsdlab/clafer/blob/83085855355374e5c3769912b60ede83a4c9c7f3/doc/static-semantics-errata.md#L165-L173)
applies to two navigations, so the integer models state their value intent directly.

The bounded variants explicitly constrain every input to `[-2,2]`. Alloy's
integer scope alone does not specify that exact domain. Unbounded queries use
Z3 and import the unrestricted integer model. Their execution probes include
large signed values beyond 64 bits; arithmetic expressions preserve these
values despite the frontend's limit on single integer literals.

The decoder checks every intermediate comparator, the output wiring, sortedness
and preservation of the input multiset. Proof queries first require a valid
base instance. For four inputs, all three backends agree on all 16 Boolean
inputs and all 625 bounded integer inputs, and find no unsorted output. The
original native integer proof also succeeds. Omitting the last comparator
produces exactly two Boolean counterexamples and 140 bounded integer
counterexamples. A separate 32-input mutation fixes ones at inputs 0, 1, 2
and 4: without the final comparator, output 27 is one and output 28 is zero.

The Boolean proof extends to arbitrary totally ordered values by the zero-one
principle. If an output had adjacent values `a > b`, map every input to one
when it exceeds `b`, otherwise zero. This threshold map commutes with min and
max, so the same network would output adjacent one and zero, contradicting
the Boolean proof. Each comparator also preserves its two input values.
The argument allows repeated inputs and depends on using exactly these
compare-and-swap operations; selected input probes alone are not a proof.

The 32-input alternatives expose an important structural choice. A shared
abstract `Comparator` reuses `low` and `high`, giving each inherited declaration
a scope of 185. The `*-local.cfr` alternatives declare these outputs separately
inside each gate, with scope one per declaration. The wiring and comparison
operations are identical. With separate gate declarations, Choco-solver and Z3 prove
the Boolean counterexample query UNSAT, and all three backends pass the Boolean
and bounded-integer execution probes. Alloy does not complete the Boolean
proof, and the direct bounded and unbounded integer proofs remain inconclusive.
Shared declarations also leave some execution checks resource-limited. These
are correctness-check outcomes; no timing comparison is claimed. Individual
backend outcomes and resource limits are retained in the manifest. The native unbounded 32-input proof exceeds its check
limit; adding zero/one bounds to its original integer input symbols yields an
UNSAT counterexample query and independently confirms the Boolean proof route.

**Floor and ceiling.** A [rounded value](floor-ceiling/rounded.cfr) has an exact
real value and integer floor and ceiling. The constraints `f <= x < f+1` and
`c-1 < x <= c` define them uniquely, including for negative inputs. This uses
Z3's exact reals and unbounded integers; it needs no dedicated rounding operator.

The [sum model](floor-ceiling/additivity.cfr) finds values where both floor and
ceiling fail to distribute over addition. It reproduces the book's rational
witness and also permits negative inputs. For each of the two equation problems,
`ceiling((x-1)/k) = floor(x/k)` holds exactly on the intervals `[k*m, k*m+1]`,
where `m` ranges over all integers and `k` is 2 or 3. Counterexample queries
establish this characterization, including both directions, rather than
attempting to enumerate an infinite solution set.

For the inequality exercises, the first three printed equivalences hold. The
fourth, `floor(x) <= n` iff `x <= n`, is false: `x=1/2`, `n=0` is a
counterexample. Every auxiliary rounded value is checked against exact Python
rational arithmetic; the native reference uses Z3's integer-part operator.
Proof checks first establish that the unconstrained base has an instance.

The two integer half-step identities have direct models and a
[parity alternative](floor-ceiling/halves-parity.cfr). Optional `odd` presence
represents the remainder in `n=2*quotient+parity`; the quotient remains an
unbounded integer. The even and odd cases cover negative integers as well.
Both formulations pass fixed-input execution checks, including negative and
large values. Their Clafer proof queries remain inconclusive within the check
limits, also when restricted to even integers. The independent native exact-real
reference proves both identities by covering the two parity cases. These proof
and execution outcomes are recorded separately in the manifest.

The [original third program](https://smt.st/current_tree/proofs/floor_ceiling_3.py)
and [fourth program](https://smt.st/current_tree/proofs/floor_ceiling_4.py) have
inconsistent assumptions: their signed 16-bit comparisons require a value less
than `0x8000`, which denotes the minimum signed value, -32768. Their base
constraints are UNSAT before any property is asserted. The guard models
preserve that result without treating it as a proof of the mathematical
claims. The original programs for the first two exercises use wrapping Q8.8
arithmetic and signed division. Their separate bytewise models retain the
complete 16-bit domains and are described below.

Keep exact-real arithmetic explicit. A decimal literal such as `4.0` has the
model's fixed decimal scale: `-5 / 4.0` can evaluate to `-1.3` before assignment
to a real. This follows the documented
[primitive arithmetic rules](https://github.com/gsdlab/clafer/blob/83085855355374e5c3769912b60ede83a4c9c7f3/doc/static-semantics-errata.md#L215-L226).
The examples instead use relations such as `4 * x.value.dref = -5`, whose real
operand preserves the exact rational value.

**Original Q8.8 arithmetic.** The [word model](fixed-point/word.cfr) retains all
16 bits as an unsigned whole byte and fractional byte. Optional `fractional`
presence identifies a nonzero low byte. Floor clears that byte; ceiling adds
one to the high byte modulo 256. Thus ceiling of word `0xffff` is word zero,
as in the original program. None of these operations is replaced by rounding
an unbounded real number.

The [addition model](fixed-point/add.cfr) carries between the bytes and wraps
the high byte. Both original inequalities hold exactly when the two fractional
bytes sum to 256. The [compact model](fixed-point/add-compact.cfr) states this
condition directly. An equivalence query checks both directions over the full
pair of input words, after establishing that the base arithmetic has an instance.
The original native relation independently proves the same characterization.

For the two equation variants, subtracting Q8.8 one wraps the high byte before
[signed division](fixed-point/divide.cfr). Optional `negative` presence selects
two's-complement magnitude conversion. Base-256 long division computes the
quotient and remainder, and restores the sign with truncation toward zero.
The extra magnitude and byte-carry fields show the cost of expressing the
source's bit-vector division with Clafer integer operations. The independent
checker instead computes directly with full signed integers and validates every
intermediate field in each returned instance.

The [divisor-two](fixed-point/equation-2-compact.cfr) and
[divisor-three](fixed-point/equation-3-compact.cfr) classifiers describe all
accepted input words, including fractional truncation and the signed-boundary
exception. Independent arithmetic checks each classifier on every 16-bit word;
separate native queries prove that it matches the corresponding original
bit-vector relation. Clafer equivalence checks and backend resource limits are
recorded separately in the manifest. For example, word 257 represents
`1 + 1/256` in the source's unsigned display and satisfies its divisor-two
equation, although that exact real value does not satisfy the mathematical
equation. The distinction is intentional and remains visible in traceability.

**XML-digit function equivalence.** The [C profile](xml-digits/c-base.cfr)
retains the supplied historical ranges and a complete unsigned 32-bit input,
represented by four bytes. The original function is a disjunction of range
tests. The optimized function has optional `reached`, `returnTrue`,
`returnFalse` and `continued` features for each stage. Later stages are not
reached after either return. The `below` and `atMost` features express the
truth of each comparison, including at stages that are not reached.

The checker validates all intermediate control-flow features against an
independent procedural interpreter. The equivalence query first requires a
valid base execution, then asks whether the two function results differ.
All three backends prove the full-domain equivalence and agree on the complete
sets of 149 accepted values and ten inputs exposed by the supplied C mutation. The [mutated source](https://smt.st/current_tree/proofs/isXML/files/isXMLdigit_bug.c)
changes an upper bound from `0x09EF` to `0x09E0`, so its range is empty;
`0x09E6..0x09EF` are the resulting counterexamples. Native checks compile the
original, annotated and mutated C files, compare every 16-bit input and selected
larger unsigned values, and verify that their range constants match the retained
instance. The Clafer profile keeps the full 32-bit domain for its proof queries.

The [native SMT mutation](https://smt.st/current_tree/proofs/isXML/files/1_bug.smt)
is different: it changes a lower bound from `0x0ED0` to `0x0ED1` and has the
single counterexample `0x0ED0`. The SMT files also use 16-bit inputs and literal
point bookkeeping that can continue past an early false return. At input zero,
`f2_p1_2` and `f2_p2_1` are both true, although final return values agree.
The [literal SMT profile](xml-digits/smt-base.cfr) keeps every source Boolean as
an optional feature and preserves those equations. Its two-byte inputs retain
all 16 bits. All three backends validate boundary executions, enumerate the
accepted inputs, and reproduce the SMT mutation's unique counterexample.

Choco-solver and Z3 prove both source output equivalence and agreement with the C
results throughout this domain. A separate
[flow comparison](xml-digits/smt-c-flow-characterization.cfr) establishes that
the point flags differ from actual C reachability exactly for rejected inputs
below 3872. Independent exhaustive interpretation counts 3733 such inputs.
Alloy validates the fixed flow witness, but its full-domain proof queries
remain resource-limited. Native checks prove that the original SMT assertions
define exactly the independently derived flags for every input; the final
output agreement does not establish faithful intermediate control flow.

**Minesweeper.** The [source tests](https://smt.st/current_tree/equations/minesweeper/1_SMT/with_tests.py)
supply four successive 9-by-9 boards. A digit denotes a revealed, mine-free
cell and counts its eight surrounding cells; positions outside the board are
empty. Every hidden cell remains a choice, including cells outside every clue
neighborhood. The source does not constrain the total number of mines.
Clafer cell names and the instance data are zero-based; the original SMT/SAT
programs print one-based coordinates.

The presence encoding counts a union of neighboring optional features. The
integer encoding uses zero/one references and sums their values. The
sorting-network alternative retains eight wires per clue, including empty
border inputs, and represents every OR/AND comparator output as an optional
feature. Its thermometer output fixes the required count. Cardinality is much
shorter than the generated network, while the network exposes the Boolean
dataflow explicitly. The decoder checks every comparator output as well as
the final mine placement.

Finding one layout does not establish which cells are safe. The classification
workload first requires a consistent base board, then checks both possible
values at every hidden cell. A cell is safe when a mine is impossible, a
forced mine when an empty cell is impossible, and otherwise ambiguous. The
independent reference exhausts each connected clue component and retains all
free cells. Complete-layout checks also compare the Cartesian product of those
components with the solver results.

| Board | Valid layouts | Safe hidden cells | Forced mines | Ambiguous cells |
| --- | --- | --- | --- | --- |
| 1 | 3072 | 6 | 7 | 15 |
| 2 | 64 | 6 | 8 | 6 |
| 3 | 4 | 2 | 9 | 3 |
| 4 | 1 | 2 | 10 | 0 |

Choco-solver and Z3 agree on the complete layouts for both presence and integer
encodings, and on every cell classification. The sorting-network encoding
agrees on the initial board's classifications. Alloy exceeds the check limit
on several board workloads; individual outcomes remain explicit in the manifest.
The original SMT and generated-CNF programs independently reproduce the safe
cells and full classifications. CNF checks retain the generated clauses and
use Z3 as the solver; they do not claim execution of MiniSat or Kissat.
The saved [sample CNF](https://smt.st/current_tree/equations/minesweeper/2_SAT/sample.cnf)
contains the **fourth** board's constraints and a mine probe at row 9, column 7
in the source's coordinates.

The [introductory fragment](https://smt.st/current_tree/equations/minesweeper/1_SMT/main_EN.tex)
has a source inconsistency. Using `0` for its dots gives:

```text
???
?30
?10
```

The right-hand zero forces the upper-middle and upper-right cells to be empty.
The lower `1` requires one mine among the middle-left and lower-left cells.
The central `3` would therefore need two mines in the single upper-left cell.
The starting board is UNSAT, contrary to the prose's SAT claim. The models
retain this contradiction. No safe-cell claim is made from an inconsistent
base, even though probing any cell would also return UNSAT.

The [optimized SMT driver](https://smt.st/current_tree/equations/minesweeper/3_SMT_opt/minesweeper_Z3_with_tests.py)
keeps the same constraints and probes only a calculated frontier. Its boundary
helper uses Python negative indexing and treats the empty string as a substring
of the digit string. This produces extra probes on these boards, without
changing the answers. The unchanged [brute-force source](https://smt.st/current_tree/equations/minesweeper/6_brute/MS.py)
finishes boards 2–4; the initial board exceeds the check deadline.

The [population-count examples](minesweeper/two-of-eight.cfr) reproduce both
CNF fixtures: all two-bit selections, then the same set with the `b1/b8`
selection blocked. All three Clafer backends agree. Every generated native
population-count function from zero through eight is also checked on every
eight-bit input. The separate sorting-network library rejects a target of
eight for eight inputs; the supplied board uses smaller clues, so this source
helper limitation does not affect its checked results.

**Two-bit addition.** The [gate model](two-bit-adder/gates.cfr) uses optional
features for every input bit, output bit and intermediate signal. Boolean
constraints use presence directly: XOR produces each sum bit, and AND produces
the low-bit carry. Overflow beyond the two-bit result is discarded. The
[integer model](two-bit-adder/integers.cfr) expresses the same relation with
modulo four. Both reproduce the complete published truth table on Choco-solver, Z3
and Alloy, including `3 + 3 = 2 (mod 4)`.

The `*-three.cfr` wrappers require both output bits to be true, preserving the
book's actual query. Their complete input sets agree with the
[original CNF](https://smt.st/current_tree/basics/SAT/adder.cnf), loaded into Z3
and also evaluated directly on every input pair. The native check also reads
the [published truth table](https://smt.st/current_tree/basics/SAT/truth1.tex).
It does not rerun the book's individual SAT binaries or random-seed experiments.

**School equations and numeric domains.** The introductory
[linear system](https://smt.st/current_tree/basics/SMT/eq1.tex) uses exact reals.
Its fractional coefficient remains `0.5` in the Real encoding. A second
encoding multiplies that equation by two and uses bounded integers. Exact
rational Gaussian elimination proves a unique solution `(1, -2, -2)` inside
those bounds, so the comparison preserves this particular solution set.
It does not provide a general translation from real to integer constraints.
The original Python and SMT-LIB listings independently confirm uniqueness.

The [circle/square/triangle puzzle](https://smt.st/current_tree/basics/SMT/eq2.tex)
uses unbounded integers: its equations force circle to 5, square to 2 and
triangle to 1. Both the unbounded and explicitly bounded Clafer models retain
this solution. The bounded models choose scopes large enough for every
intermediate arithmetic expression, not just the final answers.

The later [CBMC export](https://smt.st/current_tree/equations/CBMC_eq/1.smt)
uses 32-bit wrapping arithmetic. It has these complete unsigned solutions:

| Circle | Square | Triangle |
| --- | --- | --- |
| 5 | 2 | 1 |
| 5 | 2147483650 | 2147483649 |
| 2147483653 | 2 | 1 |
| 2147483653 | 2147483650 | 2147483649 |

Signed interpretation subtracts `2^32` from each value with its high bit set.
The nonnegative guards in `eq2.c` retain only `(5, 2, 1)`. Declaring the inputs
unsigned, as in `eq3.c`, still leaves all four solutions. The native checker
loads the exported assertions unchanged and enumerates the three input words,
then separately checks the nonnegative guards. It does not rerun CBMC or claim
that signed overflow and uninitialized reads have defined ISO C behavior.

The [KLEE log](https://smt.st/current_tree/equations/KLEE_eq/eq2_solver-queries.smt2)
contains three queries with separate declarations and solver scopes. Their
selected projections are circle `{5}`, square `{2, 2147483650}`, and the two
square/triangle pairs `{(2, 1), (2147483650, 2147483649)}`. Each 32-bit word is
decoded from its four little-endian array bytes. Unconstrained array indices
are outside the projection. These exports already fix circle to 5; separate
path models (`school-equations/klee-eq1-paths.cfr`, `school-equations/klee-eq2-assume.cfr`)
reproduce the C path constraints directly.

The direct integer encodings use explicit modulo `2^32` and require Z3's
integer domain. The structural encodings give each word 32 optional bit
features. Multiplication forms partial products, counts each column, and
propagates carries; addition counts its two input bits and incoming carry.
The final carry is discarded. No input bits are removed and the published
small answer is not supplied to the full word models.

The [column model](school-equations/unsigned-columns.cfr) places partial
products beneath their column and counts their common abstract subtype.
The [flat alternative](school-equations/unsigned-bits.cfr) counts a union of
named optional products. On released 0.6.1, the long unions exhaust the
frontend heap through Boolean resolution alternatives, the defect addressed
by the separate [union-resolution fix](https://github.com/gsdlab/chocosolver/pull/161).
Backend outcomes and patched checks remain separate in the manifest.

Released Choco-solver and Z3 enumerate the complete column-model solution sets,
and the direct integer models agree on Z3. Alloy completes the first two KLEE
query projections, but the full three-word models and their separate negative
scenarios exceed the check limit. The introductory bounded integer models pass
on all three backends, and the exact-real model passes on Z3.

Independent word checking derives a finite candidate set from the equations:
`2*c = 10 (mod 2^32)` fixes two possible circles; the second equation fixes
square modulo `2^30`; the odd circle makes triangle equal square minus one
modulo `2^32`. Checking all these candidates against the original three
equations gives the four rows above. Every decoded bit-model instance also
checks every partial product, output bit and carry, including discarded
overflow carries, before comparing its projected input values.

**Menu ordering.** Integer cents preserve exact prices. Each quantity is bounded
by the budget divided by its price, so the reference domain `0..7` loses no
orders. Alloy additionally needs `--bitwidth 14`: intermediate costs can reach
8060 even though the stored quantities are small. The runner applies that option
from the manifest. This distinction between reference domains and arithmetic
representation matters when comparing backends.

**Workshop.** The model chooses counts of the four supplied cut patterns; it
does not search for new geometric cutting patterns. The
[Python source](https://smt.st/current_tree/equations/kantorovich/1.py) fixes both
output quantities exactly, whereas the book's SMT listing allows surplus.
These define different feasible sets and must remain separate variants. Among
the exact-output plans, 250 cuts of type A and 25 of type B uniquely minimize
the number of workpieces. All count bounds follow from the required outputs.

**Animal weights.** The
[source](https://smt.st/current_tree/equations/animals/animals.smt) uses 16-bit
addition, represented here by bounded integers and remainder modulo 65536.
In `(dog,cat,rabbit)` order, its solutions are `(17,7,3)` and
`(32785,32775,32771)`. Requiring weights at most 30 selects the first solution,
but changes the problem. The refinement is labeled accordingly.

**Subset sum.** A set reference naturally expresses choosing each input item at
most once. A positive multiplicity excludes the empty subset. The indicator
version follows the book's arithmetic encoding more directly. The checked input
has distinct weights; repeated-weight multiset cases need their own instances
and semantic checks before claiming coverage.

**Exact reals.** The
[reciprocal example](https://smt.st/current_tree/equations/2017_AMC_12A_Problem_2_EN.tex)
uses positive reals in its source, while its prose permits all nonzero reals.
The current model follows the source. Since `x*y` is nonzero, dividing
`x+y=4*x*y` by `x*y` establishes `1/x+1/y=4`. Z3 checks the corresponding
assertion without numeric bounds. The witness scenario fixes `x=1` and checks
`y=1/3` with exact rational arithmetic. The runner also checks an UNSAT
counterexample scenario and requires a valid counterexample to a false claim.
This case uses Z3; Choco-solver and Alloy do not support exact real arithmetic.

**Finite regular expressions.** Optional features express `?`, exclusive groups
express alternatives, and string concatenation builds each accepted word. The
four languages contain 2, 3, 8 and 18 words respectively. The source DFA graphs
are acyclic, so enumerating every accepting path establishes complete language
agreement. The original C matchers also accept every expected word and reject
tested mutations. C inputs are interpreted before the terminating NUL. These
examples do not establish support for arbitrary regular expressions or unbounded
repetition. Z3 checks all four encodings. Clafer 0.6.1 with Choco-solver fails on string-valued
conditionals; the separate [compiler fix](https://github.com/gsdlab/chocosolver/pull/162)
passes all language and negative checks. Alloy rejects string concatenation.

**Sudoku.** Rows own their cells, and cardinalities of digit sets express
uniqueness. Fixed cell names avoid asking the solver to assign row and column
identities as well as digits, but introduce repetitive coordinate declarations.
The alternative [symbolic-coordinate model](sudoku/symbolic-book.cfr) retains a
more uniform structure and remains unverified under the resource limit.
The fixed-coordinate model passed with Choco-solver and Z3;
its Alloy checks remain inconclusive under the resource limit. These are not
controlled performance comparisons or claims of semantic failure.

**Queens.** A queen owns its row and column; pairwise constraints exclude shared
columns and both diagonal directions. Rows are fixed, and rotations and
reflections remain distinct. The
[published CNF](https://smt.st/current_tree/puzzles/8queens/8queens.cnf) has the
same 92 boards. The
[Python enumerator](https://smt.st/current_tree/puzzles/8queens/8queens.py)
suppresses symmetric boards by default, leaving 12 classes. Its printed count
therefore cannot be compared directly with the full Clafer enumeration.

**Weighing.** Each pan is a set reference to available weights, and the two sets
are disjoint. The object is on exactly one pan. Its positive mass cannot exceed
the sum of the available weights, because it equals the difference between their
pan totals. The
[three-weight source](https://smt.st/current_tree/puzzles/1959_AHSME_Problems_19_EN.tex)
has 26 arrangements but only 13 different object masses. Fixing the object on the
left is a separately labeled symmetry refinement with 13 arrangements. Adding a
27-unit weight covers every integer mass from 1 through 40, in 80 oriented
arrangements.

The embedded Bachet question asks for the minimum number of weights. For any
three weights there are at most `3^3` signed placements. Removing the all-zero
placement and pairing each difference with its negative leaves at most 13
positive masses. Four weights are therefore necessary, and the verified
`1,3,9,27` construction suffices. This lower bound is independent of the chosen
weight magnitudes.

The [signed-sum encoding](weighing/signed-sums.cfr) synthesizes the weights. Four
weights supply at most 40 positive differences, so covering all required masses
uses every signed placement. In particular, their sum must be 40. All signed
sums then lie in `-40..40`; requiring the computed set to have 81 elements forces
coverage of that entire interval. Choco-solver and Z3 independently find the unique
sorted weights `1,3,9,27`, agreeing with exhaustive integer-partition search.
The model tests cardinality of computed integer sets, including negative values.

The [explicit-trial encoding](weighing/synthesize-fixed.cfr) instead constructs
a balance for each named target mass. Z3 supplies a complete coverage witness;
every trial is decoded and checked. The compact
[interchangeable-trial alternative](weighing/synthesize.cfr) asks the solver to
assign 40 distinct target values as well, and remains inconclusive under the
resource limit. These are different encodings of the same four-weight design
problem. A coverage witness does not claim enumeration of auxiliary trial
identities.

**Run-limited strings.** Every four consecutive positions must contain between
one and three A features. A mandatory successor chain fixes the ten positions;
the window constraint is guarded so it applies only where three successors
exist. The
[native bit-vector listing](https://smt.st/current_tree/puzzles/2015_AIME_II_Problems_12_EN.tex)
and an independent enumeration by run lengths agree on all 548 strings. The
check uses an explicit enumeration cap above the entire 1024-assignment Boolean
domain. This case checks full enumeration beyond the runner's usual small cap.

**Recurrence.** The
[listing](https://smt.st/current_tree/puzzles/Mock_AIME_2_2006-2007_Problem_8_EN.tex)
allows nonnegative terms, while the prose requires positivity. From `x6=144`
and the three preceding product equations, `x3`, `x4` and `x5` must be positive.
Also `x5 >= x4 >= x3`, so `x4*(x4+1) <= 144` gives `x4 <= 11`, and
`2*x3*x3 <= 144` gives `x3 <= 8`. Then `x1+x2=x4/x3 <= 11`, `x5 <= 72`, and
`x7=144*(x5+x4) <= 11952`. These bounds exclude no source solutions.

Both variants have initial triples `(7,1,1)` and `(2,1,2)`, and both end in
3456. Choco-solver, Z3 and the unchanged native constraints agree. The positive
refinement removes no solutions here. Alloy's 15-bit arithmetic can represent
the bounded expressions, but its translation exhausts the default stack; a
larger-stack trial timed out. Neither result establishes a semantic mismatch.

**Reversed digits.** The
[Python listing](https://smt.st/current_tree/puzzles/2012_AIME_I_Problems_1_EN.tex)
tests divisibility of `100*a+10*b+c` and `100*c+10*b+a`. Removing the hundreds
terms preserves divisibility by four and reduces intermediate values from 999
to 99. Both Clafer encodings match its 40 assignments on Choco-solver and Z3.

The printed SMT listing uses `0*b` in both expressions. Its 8-bit arithmetic is
modeled explicitly in the separate source variant. It also has 40 assignments,
but only 20 in common with the stated puzzle: for example, 212 satisfies the
stated puzzle, while 414 satisfies only the printed SMT variant. The source
check preserves its active assertions, removes the malformed continuation lines
of two already-commented alternatives, and replaces MK85's enumeration command
with Z3 enumeration. These adaptations are recorded; the original listing does
not load unchanged in Z3.

**Committees.** Set references express the members of each committee. An
intersection of their reference targets determines whether two meetings may
overlap, preserving the membership rule in the
[source](https://smt.st/current_tree/color/sched1.py). The six schedules differ
only by relabeling three hours. Committees 1, 2 and 3 share members pairwise,
which gives an independent lower bound of three hours; the two-hour scenario is
also checked as UNSAT.

**Balanced groups.** The [source](https://smt.st/current_tree/color/sched2.py)
places sixteen people in four groups of four, separating ten incompatible
pairs. Each Clafer group owns four distinct person references. Their union
covers the entire population, so the sixteen membership references cannot
repeat a person. The conflict relation stores each supplied pair in one
direction; intersecting the members with their incompatible people suffices
to reject either endpoint pair in the same group. Group identities are
interchangeable. The checker validates entire partitions; this is a
feasibility workload, without complete partition enumeration.
All three backends return valid partitions and reject a group containing an
incompatible pair. Choco-solver also rejects repeated membership across groups;
that separate query times out on Z3 and Alloy.

**Register allocation.** The
[source](https://smt.st/current_tree/color/reg_alloc/solver.py) supplies live
sets for sixteen variables and fixes the first four argument registers.
Optional register clafers form the same ordered palette prefix as the source.
Variables reference available registers. Each live point refines an abstract
set reference to its exact membership and requires as many distinct register
targets as live variables: `#live.dref.reg.dref = #live`.

One live set contains ten variables, establishing a lower bound of ten
registers. Independently checking the book's ten-register assignment meets
that bound. The unchanged native program agrees on feasibility for every
palette size from one through twelve. The native variables `v0` and `v17`
occur only in domain bounds; the Clafer projection retains `v1` through `v16`.
The problem scope is the supplied interference graph and argument precolors.
Witness checks validate every assignment, without claiming complete
enumeration of allocations. Per-backend results are recorded in the manifest.
Choco-solver and Z3 validate the ten-, eleven- and twelve-register witnesses and
the minimum objective. Choco-solver rejects nine registers; Z3 times out on that
query. Alloy's allocation queries time out. These outcomes are separate from
the independent lower-bound proof and native results.

**Popsicles.** The prose can be read as allowing spending up to $8, whereas the
provided optimizer requires spending exactly $8. This pilot preserves the latter
feasible set. Count upper bounds follow from nonnegative counts and the budget;
they exclude no feasible purchase. Nonnegativity is written in the model:
`--minint` alone is not a portable replacement for those constraints. Alloy's
integer settings select a representable bit width; Choco-solver and Z3 impose reference
domains. The explicit bounds and small arithmetic here prevent relevant Alloy
overflow. Alloy can check feasible purchases and rule out a better purchase; it
does not perform the objective optimization.

**Alphametics.** The [source](https://smt.st/current_tree/puzzles/alphametics/alpha.py)
requires distinct decimal digits but permits leading zeroes. Both the positional
equation and the carry model preserve all 25 assignments. Requiring `S` and `M`
to be nonzero is a separate refinement, giving `9567+1085=10652`. Carry variables
reduce the arithmetic range: Alloy needs six bits for that encoding, compared
with eighteen for positional arithmetic. The final carry `M` is explicitly
bounded to `0..1`, which follows from the ordinary integer equation and prevents
Alloy overflow in `10*M`. The eighteen-bit positional encoding exceeds Alloy's
translation capacity. The independent oracle exhausts digit permutations without
using carry equations.

**Fred puzzle.** Each suspect owns an exclusive verdict choice. Innocence is
equivalent to the truth of the suspect's statement, rather than just implying
it. This distinction enforces the rule that guilty suspects lie. The unique
assignment makes Ed and Ted guilty and Fred innocent.

**Nonogram.** Each clue becomes a run with a fixed positive length and a bounded
integer start. Consecutive runs are ordered with at least one empty cell between
them. Every coordinate must have the same coverage in its row and column.
The [source](https://smt.st/current_tree/puzzles/nonogram/nonogram_solver.py)
uses shifted bit vectors; the explicit bounds ensure that these intervals
describe the same cells without truncation. The original active puzzle has one
solution. Choco-solver and Z3 agree with complete native bitmap enumeration and an
independent search over possible line patterns. Alloy's enumeration timed out;
it remains inconclusive.

[The generator](nonogram/generate.py) expands the published clues into fixed
coordinates. This keeps the encoding mechanical but produces a long model.
The alternative [quantified model](nonogram/quantified.cfr) expresses each
cell's coverage as the existence of a run in that line's run union. It exposes
a 0.6.1 frontend navigation failure; the separate
[union-navigation fix](https://github.com/gsdlab/chocosolver/pull/163) restores
complete solution agreement on Choco-solver and Z3.
The commented alternative puzzles and colored nonograms remain unmodeled.

**Feed the kids.** Each child references one fruit and a set of liked fruits;
the four selected targets must be distinct. The
[Python source](https://smt.st/current_tree/puzzles/feed_the_kids/kids_Z3.py)
agrees with the prose: Hank likes apples, bananas and dates. The
[SMT source](https://smt.st/current_tree/puzzles/feed_the_kids/kids_MK85.smt)
instead gives him apples, cherries and dates. Both have three assignments, but
only two assignments in common. Keeping both variants demonstrates why comparing
solution counts alone is insufficient. All three Clafer backends agree with the
corresponding complete source results and independent permutation search.

**Water pouring.** States contain the amounts in jugs of capacity 8, 5 and 3.
Each transition pours until the source is empty or the destination is full.
The explicit-state encoding follows the
[source](https://smt.st/current_tree/puzzles/pour.py), including its prohibition
on repeated states. Independent breadth-first search finds one shortest plan,
with seven pours from `(8,0,0)` to `(4,4,0)`. Choco-solver, Z3 and Alloy agree and reject
the six-pour model. The source permits a nominal C-to-B no-op when B is full,
but its distinct-state constraint excludes that transition.

The temporal encoding uses mutable values, captured current-state values,
next-state constraints, eventual reachability and an absorbing goal. Its
terminal self-loop extends a finite plan into an infinite trace. Z3 checks all
traces at eight states and rejects the seven-state bound. The decoder checks
physical transitions, stable object identities and the terminal loop. Longer
traces may revisit states, so equivalence with the source is claimed only for
these shortest plans. Alloy's temporal checks timed out and remain inconclusive.

**Assignment.** Workers reference distinct tasks and own the cost of their
assignment. `sum Worker.cost` counts each worker's cost, including equal values:
one feasible assignment costs `250+600+250=1100`. The
[Python source](https://smt.st/current_tree/MaxSxT/assign_problem/1.py) and the
book's SMT-LIB variant differ in both a cost and the choice domain; they are not
interchangeable references.

**Backups.** Optional storage objects make the selection structural, while each
file references exactly one selected storage. The
[source](https://smt.st/current_tree/knapsack/backup/backup.py) requires storage 0.
The 3312 units of data exceed the combined capacity of the four largest storages
(3300), and a valid five-storage placement establishes the minimum. Independent
subset search and packing checks find seven feasible selections at that minimum.
The Clafer check validates one optimal placement; it does not enumerate all
placements. The two-copy source uses a different file list and remains a
separate variant.

**Maximum clique.** Optional membership on each vertex, with a constraint for
each absent edge, makes the objective a cardinality. The graph is exactly the
[source edge list](https://smt.st/current_tree/MaxSxT/clique_openwbo/edges.txt).
Independent Bron–Kerbosch search enumerates the maximal cliques and retains all
largest ones. The Open-WBO driver itself has not been executed. The alternative
[neighborhood encoding](clique/neighborhood-optimize.cfr), using set inclusion,
is blocked on 0.6.1 by excessive union-resolution alternatives; its status is
kept separate from the checked membership encoding. The separate
[resolver fix](https://github.com/gsdlab/chocosolver/pull/161) restores agreement
with the independent solution set on Choco-solver and Z3.

**VM packing.** The [source](https://smt.st/current_tree/knapsack/VM_packing/VM_pack.py)
minimizes server count and reports unused resources. It does not optimize the
reported RAM and storage totals. The VM demands total 85 GB of RAM; the four
largest servers together supply only 80 GB, so at least five are necessary.
Independent subset and two-dimensional packing search finds three feasible
five-server selections. The native program reports the same selections, and
every printed placement is checked.

The additional Pareto model minimizes count, total RAM and total storage
together. The independently established front contains `(5, 88, 27000)` and
`(6, 88, 25800)`. Since VM demands are fixed, minimizing selected resources is
equivalent to minimizing their unused amounts. Choco-solver and Z3 each provide a
valid optimal witness for both encodings and reject a placement dominating
either front point. These checks do not claim complete placement enumeration
or complete enumeration of the optimizer's Pareto output. Separate feasibility
scenarios supply a checked placement for every minimum server selection and
every selection on the independent front.

**Social golfer.** Each week owns groups whose seats reference golfers.
A set of member references equals the occupied seats; disjoint groups cover
the whole population, and groups in different weeks may intersect in at most
one golfer. The [generator](social-golfer/generate.py) preserves the
[native source](https://smt.st/current_tree/SGP/gen.py)'s ascending seats,
ascending group leaders and ordering of weeks by the second player of the first
group. The unrestricted-label variant omits those symmetry constraints.

For two groups of two over three weeks, all backends agree with independent
partition search and the original native CNF: one schedule with the source
symmetries, or six canonical schedules when week order remains significant.
Seat and group permutations are removed only when comparing decoded schedules.
Alloy reaches the raw enumeration cap, so its complete check instead witnesses
each expected partition and proves that excluding all of them leaves no model.
Each exclusion is a separate constraint. All backends reject a repeated player,
a repeated pair and the impossible fourth week.

Choco-solver finds a schedule for twenty golfers in five groups of four over five weeks.
Choco-solver and Z3 also validate a separate affine-construction witness. For the
[published 7-3-9 schedule](https://smt.st/current_tree/SGP/result.txt), there are
**21 golfers**, arranged in seven groups of three. Choco-solver validates that supplied
schedule against all generic constraints; free synthesis exceeded the deadline
on every backend. The manifest records the other backend limits separately.
Both supplied schedules pass independent checks and every clause generated by
the original CNF source. These checks do not run its external Kissat search. Every parameter triple in
the book table has its own traceability entry and generated encoding under
`social-golfer/table/`.

**Earlier coverage example (§14.1).** The
[published directory](https://smt.st/current_tree/MaxSxT/min_test_Z3/)
contains the compressor and set-cover program, but not their recorded per-test
coverage inputs or the referenced generation script. The reported minimum of
three tests therefore remains unverified. Generating fresh coverage would
produce a separate dataset; it would not establish that published result.
This input limitation is tracked separately from the following example.

**Test-suite coverage.** The
[archive](https://smt.st/current_tree/MaxSxT/min_test_OpenWBO/gcovs.tar.xz)
contains 12,532 original tests, with coverage of 889 executed lines and 301
instruction-table entries. The two native generators,
[line coverage](https://smt.st/current_tree/MaxSxT/min_test_OpenWBO/minimize_tests1.py)
and [line plus entry coverage](https://smt.st/current_tree/MaxSxT/min_test_OpenWBO/minimize_tests2.py),
require exactly two spaces before a line number. That recognizes only 301
executed lines; it omits the two- and four-digit line numbers in these files.
The source variants preserve this behavior. Separate full-coverage variants
parse the count and line-number columns independently of their padding.

Tests with identical obligations form a coverage profile. All original test
identifiers remain in the instance data. Any selected profile expands to one
of its original tests. Conversely, replacing selected original tests by their
profiles preserves coverage and never increases the count; a minimum suite
cannot contain two identical profiles. This establishes equality of the
minimum counts without asserting equality of labeled solution sets. Entry
coverage is part of the profile when that variant requires it.

The main encoding uses plain optional features and sums their cardinalities;
balanced parentheses keep generated expressions shallow. The alternative
`*-hierarchy.cfr` files use optional subclasses and `#Candidate`. They preserve
the same obligations but have substantially different compilation and search
behavior. The manifest retains their individual resource-limit outcomes.
Clafer 0.6.1 keeps invalid Boolean alternatives inside cardinalities, causing
heap exhaustion when many counts are added. The separate
[cardinality-resolution fix](https://github.com/gsdlab/chocosolver/pull/164)
removes that frontend failure. Solver outcomes with the fix remain separate
from release-baseline results.

An independent exact hitting-set search gives minima of 11 and 301 under the
native parser, and 64 and 312 under full coverage. Witness decoding checks
every requirement, including those merged into identical clauses. The native
check executes each original generator against unchanged archive members and
compares every emitted hard clause and unit test cost. It also checks both
stored interpretations against the archive. Open-WBO itself has not been run.
The generators' WCNF headers declare one fewer clause than they emit; this is
recorded separately from the checked clause semantics.

**Circuit tests.** Every input and gate output is an optional feature.
Biconditionals define the AND, OR and XOR gates directly. Independent evaluation
of all inputs also checks that the five primary output bits encode the product
of the two-bit and three-bit operands.

The [source](https://smt.st/current_tree/MaxSxT/fault_check/1.py) selects from
all 32 input patterns, requiring every gate output to take both values across
the suite. The candidate-selection model preserves that formulation.
The smaller [symbolic model](circuit-tests/symbolic-3.cfr) declares three trial
objects whose input features are free. All three backends enumerate the same
four minimum suites and reject the two-trial model. The candidate models also
agree on Choco-solver and Z3; Alloy times out with the larger candidate structure.

The separate observable-fault model covers each gate output stuck at zero or
one, with the fault affecting all outgoing branches of that node. A test
detects a fault when at least one primary output differs from the fault-free
circuit. Primary-input faults and individual fanout-branch faults are outside
this model. A separate bit-parallel evaluator checks every fault/input pair.
For this circuit, both coverage requirements admit exactly the same test
suites: even the set of all inputs that miss any one fault fails the source's
activation requirement. Thus activation implies detection here; detection
always requires activation under this fault model.

The four minimum suites, in the source's input-index notation, are
`(15,17,27)`, `(15,19,27)`, `(15,21,27)` and `(15,23,27)`. The unchanged native
program agrees, and its published suite is one of these. Each decoded Clafer trial is checked at every input and gate signal. The
broader 50-wire fanout-fault problem (Knuth TAOCP 7.2.2.2 Fig. 40) is modeled
separately in `circuit-tests/fanout-optimize.cfr` and
`circuit-tests/fanout-sq1-undetectable.cfr`.

**Polite customer.** Both sources retain the same inventories and checkout
amount, 2135. The [first objective](https://smt.st/current_tree/MaxSxT/polite/polite.py)
penalizes change using the source weights, with greater penalties for small
notes. Its minimum is 20, shared by 14 transactions. The
[second objective](https://smt.st/current_tree/MaxSxT/polite/polite2.py)
minimizes all notes exchanged: its unique optimum uses 25 notes, paying 2150
and receiving 15 in change. Its cashier penalty is 30, so the objectives
select different transactions. No additional rule forbids exchanging the
same denomination in both directions. Choco-solver, Z3 and the native assertions
agree on both complete optimum sets; independent bounded enumeration also
checks the payment balance and inventories.

**Multiple-choice logic.** Six optional features represent the truth of six
self-referential sentences. `one (a ++ b ++ c)` expresses "exactly one of the
above" directly; `no` expresses "none." The group allows any combination, and
the equations alone force E to be the sole true answer. Complete enumeration
agrees across Choco-solver, Z3, Alloy, both native sources and the independent truth
table. No Boolean enum or additional exclusive-choice assumption is needed.

**Keypad rectangles.** The [source](https://smt.st/current_tree/puzzles/keypad_EN.tex)
allows equal row or column coordinates, giving 36 rectangles including lines
and points. Requiring positive width and height leaves nine. Each corner has
bounded coordinates and a derived digit; four positional sums form the
clockwise rotations. Independent enumeration uses keypad lookup and string
rotation instead of the model's arithmetic formulas.

Every rotation is divisible by 11: opposite corner sums are equal, so the
alternating decimal-digit sum is zero. The prose's additional claim about 111 and
1111 is false: its example 4521 is divisible by neither. The native proof mode
conjoins all twelve failed-divisibility tests. Its UNSAT result says only that
at least one rotation passes at least one divisor test. The Clafer scenario
instead searches for any rotation not divisible by 11, checking the stronger
true property. The native checker runs both original modes with Python 3 print
syntax adaptation; the complete source enumeration agrees with the reference.
Backend outcomes are recorded separately in the manifest.

The compact encoding stores only coordinates and digits, with integer reference
values in `0..9`. Its projected rotations are identical to the source model's
stored four-digit values, but it avoids enlarging every integer reference's
domain to `0..9999`. Divisibility is checked using the rotation expressions
directly. Choco-solver and Z3 complete enumeration and the stronger property check for
this variant. Alloy enumerates the compact geometry at the small integer scope,
but its property check runs out of stack at the required 15-bit arithmetic
width. This is a useful example
of the difference between reference domains and intermediate arithmetic.

**Consecutive sums.** The prose explicitly includes a number as its own
one-term representation. The [source driver](https://smt.st/current_tree/equations/cribbage/cribbage.py)
starts at two terms. Separate models retain both interpretations: 1050 has
12 representations including the trivial one, while the source driver finds
11. For 15 the corresponding totals are four and three.

The arithmetic encoding uses a first term and length. The set encoding instead
uses a set reference to distinct integers: a nonempty set is consecutive when
its span equals its cardinality. Both require positive terms and the same sum.
Native checks call the original constraint-building function for every feasible
length; longer lengths are impossible because their minimum sum is
`length * (length + 1) / 2`. They also check length one for the prose variant.

Integer bounds preserve intermediate arithmetic, including Alloy's finite
integers. A positive run summing to `N` has `first <= N / length`; this redundant
guard bounds the doubled-sum expression by `2*N + length*(length-1)`.
In the set model, every term is at most `N / #terms + #terms - 1`, bounding the
sum by `N + #terms*(#terms-1)`. These bounds avoid relying on a potentially
wrapped final equality. Choco-solver and Z3 agree with complete independent enumeration
for both targets. The smaller target also passes on Alloy; see the manifest
for the larger target's translation failures.

**Coin sums.** The count encoding has one nonnegative integer for each supplied
denomination. The multiplicity encoding has actual coin instances, with no
stored integer counts. Each projects to the same denomination-count vector.
Choco-solver enumerates all 73,682 vectors, agreeing with independent remaining-amount
recursion and unbounded-change dynamic programming. All three backends return
valid multiplicity witnesses; this does not establish complete enumeration of
that encoding's object representations. Z3's complete count enumeration exceeds
the correctness-check deadline. Released Alloy overflows its CNF translation
stack on the count model, tracked separately in
[Alloy PR 361](https://github.com/AlloyTools/org.alloytools.alloy/pull/361).
With that fix, the full count model still exceeds the witness-check deadline;
no Alloy solution or complete count is claimed.

The [native check](https://smt.st/current_tree/equations/pe31/pe31.py) retains
the original assertions and proves their equivalence to the bounded integer
relation, including the derived per-denomination upper bounds. It validates
the published mixture and each single-denomination payment. It does not run
the original model-blocking enumeration loop.

**Discrete tomography.** An optional feature represents a black pixel; absence
represents white. Each detector constraint counts a union of these features.
The [source](https://smt.st/current_tree/equations/tomo/solve.py) rotates a raster
before summing its rows. The generated detector tables preserve its rounding,
truncation, overwriting collisions, upper clipping and Python negative indices.
These rotations are precomputed input; the Clafer models solve the resulting
finite reconstruction problem.

The rotation loop never visits the final row or column of its 11-by-11 input.
Those 21 pixels remain free in the Clafer models too. Consequently, the book's
four-angle result is unique only within the observed 10-by-10 interior.
The three-angle readings permit different interiors. Supplied-image and
flipped-boundary scenarios keep these distinctions explicit. Independent
validation recomputes rotations from decoded pixels rather than trusting the
generated detector tables. Native checks compare every table entry with the
original rotation and check the same uniqueness claims. All three Clafer
backends pass synthesis, supplied-image, alternative-interior and boundary
checks. Every returned image also satisfies the original native assertions.

The referenced `solve3.py` is absent from the inspected source directory.
The three-angle native check substitutes only the vectors printed in the
[book source](https://smt.st/current_tree/equations/tomo/main_EN.tex) into
`solve.py`; it does not claim to execute that missing file. The separate Black
Box ray-tracing exercise is modeled in `tomography/black-box-4x4.cfr` and
`tomography/black-box-8x8-temporal-base.cfr` (with scenario wrappers
`black-box-8x8-hit.cfr`, `black-box-8x8-deflect.cfr`, and `black-box-8x8-uturn.cfr`).

**Crossword generation.** The [source](https://smt.st/current_tree/puzzles/cross/cross_Z3.py)
contains an active 15-by-15 grid and two commented grids. All are retained with
the full [dictionary](https://smt.st/current_tree/puzzles/cross/words.txt),
including the literal `mr|mr` entry. Each open cell belongs to a horizontal or
vertical entry. The string encoding concatenates shared one-character cells
into words and requires distinct word values. Because the dictionary has no
duplicate values, this preserves the source's distinct dictionary indices.

The integer encoding instead gives each entry a table of character codes and
an index within the dictionary words of that length. Its character fields
equal the shared grid cells. Indices need only be distinct among entries of
the same length: words of different lengths cannot coincide. This retains all
source choices while avoiding a global index range for irrelevant word lengths.
The generated tables are substantially longer than the string membership rules.

The [published fill](crossword/british-witness.cfr) passes independent dictionary
and crossing checks and satisfies the original native assertions. Z3 validates
the string model with that fill. Choco-solver needs the separate
[string-reference concatenation fix](https://github.com/gsdlab/chocosolver/pull/166);
the corrected build validates the fill, solves both smaller source grids, and
rejects duplicate-word and inconsistent-crossing scenarios. Full active-grid
string synthesis exceeds the current correctness-check deadline on both
backends. Native checks also find valid fills for both smaller grids. No
complete crossword enumeration is claimed.

Z3 synthesizes a fill for the full active grid with the integer tables. That
decoded fill also satisfies the original native assertions. Choco-solver and Z3 solve
both smaller grids with these tables. Choco-solver reaches the deadline on the full
grid, including its supplied-fill check; Alloy reaches it on all three grids.
Z3 rejects all integer negative scenarios. These are correctness outcomes under
the recorded deadline, not timing benchmarks.

The source scanner omits a two-letter run ending at the right or bottom grid
edge. None of the three retained source grids has such a run. The generator
uses correct maximal runs, and native checks compare every selected slot with
the source before claiming correspondence.

**Missing operators.** The problem uses the leaves 1 through 9 in order, any
full binary parenthesization, and independent addition, subtraction or
multiplication at each internal node. The prose asks for target 0, the active
Python program uses 1234, and the discussion also covers 5430 and 5432.

The [source generator](https://smt.st/current_tree/puzzles/missing_op/missing_Z3.py)
visits all 1430 tree shapes but resets its operator index while retaining
previously generated subtrees. Consequently, 820 shapes reuse an operator
variable at distinct nodes. This excludes valid assignments. It also prints
only one assignment per satisfiable shape. Independent interval enumeration
separates those two effects:

| Target | Intended assignments | Assignments allowed by source bindings | Published examples |
| --- | ---: | ---: | ---: |
| 0 | 110653 | 40767 | 1391 |
| 1234 | 61 | 53 | 43 |
| 5430 | 10 | 6 | 6 |
| 5432 | 4 | 0 | 0 |

These counts retain distinct syntax trees, including associative variants.
The book's "no solutions" claim for 5432 is false. For example:

```text
(((1 + (2 * 3)) * 4) * (5 + (((6 + 7) + 8) * 9))) = 5432
```

All four such expressions require conflicting choices for a shared source
variable. The native checker audits the unchanged generator and symbolic
operator expressions, validates every published witness, and executes the
original default search. Its 43 printed expressions are valid for its aliased
bindings; they do not establish completeness for the intended problem.

The symbolic Clafer model identifies each branch by the gap where it splits a
contiguous leaf interval. Its children cover the two smaller intervals. The
full root interval therefore gives an acyclic tree using every leaf exactly
once, while operation features remain independent. Z3 finds a checked witness
for target 0; complete enumeration of the other targets remains inconclusive.

The alternative generator fixes each of the 1430 shapes in turn and leaves all
eight operators free. Nested `let` bindings reuse intermediate expressions
without storing integer-valued node attributes. Its representative models
agree completely on Choco-solver and Z3. Choco-solver also agrees with independent enumeration
for every shape in all four target families. Z3 checks every shape for target
5432, in addition to the representatives for the other targets. These complete
families include every unsatisfiable shape, and reproduce all the intended
assignment counts above. Their coverage is recorded separately from the
symbolic-tree and representative-model results.
The integer range covers every possible subexpression: independent enumeration
of every leaf interval establishes an absolute bound of 544320. This range
also supplies Choco-solver's multiplication bound. A small reference domain alone
would incorrectly constrain this arithmetic search.

Generate and verify the complete family with:

```sh
python3 PlainClafer/SatSmtByExample/missing-operators/generate.py --target 5432 --output generated-expressions
python3 PlainClafer/SatSmtByExample/verify_expressions.py --jar /path/to/clafersg.jar
```

The family checker compares complete decoded assignments for every shape,
including shapes with no solutions. It retains per-case results as it runs.
The separate seven-leaf 8-bit MK85 listing is modeled in
`missing-operators/mk85-7leaf-mod256.cfr` (`mk85-7leaf-z.cfr`) and
`missing-operators/mk85-wrap-mod256.cfr` (`mk85-wrap-z.cfr`).

**Dorm rooms.** Each room references three distinct students. Its score adds
the cardinalities of the three pairwise shared-interest intersections; a hobby
shared by all three contributes three points. Ordering student ranks within
rooms and first ranks between rooms removes seat and room permutations.

The [native program](https://smt.st/current_tree/MaxSxT/pack_students/1.py)
permutes 16 identifiers, including a dummy, but houses only 15. It can omit a
real student. There is also a bit-order discrepancy: the
[SAT helper](https://smt.st/current_tree/libs/SAT_lib.py) reads multiplexer
selectors least-significant bit first, while the program prints identifiers
most-significant bit first. It therefore optimizes interests indexed by the
four-bit reversal of the printed identifier. The result printer evaluates
direct interests instead.

The models distinguish all 15 real students with direct interests, the dummy
population with direct interests, and the literal native lookup. Independent
triple-partition search gives maximum score 16 in every variant, with 11, 14
and 14 canonical optimal partitions respectively. The published arrangement
scores 9 as printed but 16 under the encoded objective; it is a native optimum.
The native check executes the original clause generator and helper, solves
their weighted clauses with Z3, and compares all canonical optima. Open-WBO
and IPAMIR are not executed. Backend outcomes are recorded per encoding.

**Can and jar dimensions.** These models preserve the
[source's discrete approximation](https://smt.st/current_tree/MaxSxT/beer_can_optimal_size.tex):
positive integer dimensions, pi set to 3, and volume between 10000 and 10500.
They do not describe the continuous physical optimum. There are 271 feasible
dimension pairs. The closed can's minimum surface is 2574, attained by both
`(radius, height) = (11, 28)` and `(13, 20)`. The open jar's unique minimum is
2025 at `(15, 15)`.

The source uses unsigned 16-bit multiplication with overflow forbidden. Nonzero
volume implies positive radius and height, with radius at most 59 and height at
most 3500. The redundant constraint `height <= 10500 / baseArea` prevents a
wrapped product from masquerading as a valid volume. From `radius >= 1`, the
volume bound also gives wall area at most 21000 and surface at most 42000, so
the source's final addition cannot overflow. Choco-solver and Z3 agree with complete
independent enumeration. The native SMT check replaces each nonstandard
multiplication with a bit-vector product and a zero-high-half guard, and
reproduces the complete feasible sets; MK85 itself is not run. Alloy exceeds
its relational translation capacity at this integer width, so it establishes
no result for these models.

**Short and long jumps.** The [source equations](jumps/source.cfr) retain the
book's positive distances and its rule that a jump has two bytes if the
distance is at most 128, otherwise five. These equations already force the
unique size vector `(2, 2, 2, 5, 5)`, totaling 16 bytes, so optimization does
not further restrict this source instance. The original Python/Z3 program
agrees after adapting its print statements for Python 3.

The [relative-layout extension](jumps/relative.cfr) models unprefixed direct
`JMP rel8` and `JMP rel32` in one flat code region. According to the
[Intel instruction reference](https://intel.github.io/SDM/instruction/JMP.html),
the displacement is relative to the following instruction; a short jump
accepts signed offsets from −128 through 127. Long forms remain legal when
a short form fits. The resulting eight feasible size vectors have the same
unique minimum as the source, with offsets `(83, 69, −97, −218, −134)`.
They are different feasible sets, despite their shared optimum.

Choco-solver and Z3 agree with complete independent layout enumeration and reject a
smaller total. Alloy enumerates the same feasible layouts, but its separate
smaller-total query exceeded the limit. All three backends accept the two
short-range endpoints and reject the immediately adjacent offsets.

**Quantified Boolean formulas.** Use optional-feature presence for ordinary
Boolean variables: `x ?` declares the choice and `[ x ]` means `[ some x ]`.
No enumeration is needed for Boolean connectives. A two-member enumeration supplies an exact
Boolean domain. Nesting `all` and `some` preserves quantifier order: for the
source formula, only AEE, EEA and EEE hold. The identity examples use universal
quantification and XOR over the same domain. All three backends agree with
independent truth-table evaluation and the native SMT-LIB results. This checks
finite Boolean quantification, not unbounded first-order domains.

The enum is useful specifically as the domain of a variable bound by `all` or
`some`. In contrast, `all x : optionalFeature` quantifies over existing instances; it does
not evaluate a formula under both presence assignments.

The alternative [presence models](quantified-logic/presence-aee.cfr) encode the
quantifier game structurally. A universal stage has two children, exactly one
with its Boolean feature present; an existential stage has one child whose
feature is optional. Nesting gives later choices access only to their
ancestors. Every leaf must satisfy the formula. This exposes the winning
strategies and avoids equality tests against enum members, but duplicates
structure at universal stages. All eight prefixes have both encodings. The
independent checker compares complete strategy trees as Boolean leaf
assignments, ignoring auxiliary object identities.

For universal identities, the simpler [presence counterexample models](quantified-logic/counterexamples-a.cfr)
declare optional variables and constrain the identity to be false. An empty
solution set establishes the identity; a solution supplies a counterexample.
This reverses the SAT interpretation of the enum-based universal constraint.

**Verification (Chapter 5).** Twenty-two encodings verify all four families of
Chapter 5 (22/22 pass on Z3 on Clafer `0.7.0` with merged PR #178, plus the
non-`bv` string-search subset on Alloy 8/8 and Choco-solver 6/6, and 4/4 native
Z3Py/`cc` replays; after migrating §§5.1–5.2 to native `bv<N>`, those 14
bitvector encodings run on Z3 only):

- *Integer overflow (`§5.1`)*: Signed 32-bit vs 64-bit addition
  ([`1.py`](https://smt.st/current_tree/verif/int_over/1.py)), arithmetic mean,
  chunk allocation `a * 1024` ([`2.py`](https://smt.st/current_tree/verif/int_over/2.py)),
  and `abs()` ([`itoa_KR.c`](https://smt.st/current_tree/verif/int_over/itoa_KR.c)).
  Two semantic subtleties emerge from the original sources: (1) Dietz's
  overflow-free formula `((a ^ b) >> 1) + (a & b)` equals `floor((a + b) / 2)`
  (and 64-bit Dietz) across all `2^64` signed 32-bit pairs (proved UNSAT on Z3
  via native `bv32`/`bv64`, `2.19s` for the full `verif-mean-dietz` workload),
  whereas C/Z3
  `(a + b) / 2` truncates toward zero and therefore disagrees with Dietz on
  negative odd sums such as `(-1, -2)` (SAT counterexample) while agreeing on
  all nonnegative pairs (UNSAT); (2) `1.py` line 45 prints `m[out32]` instead
  of `m[out32_extended]` (yielding `+2147483648` rather than `-2147483648`).
  Meanwhile, `verif-add-overflow-mul` (`wrap * 4294967296` with
  `<< minimize Problem.a32 >>`) exposed a real Z3 optimization bug where
  `ExpressionEncoder.scalar()` wrapped constant `4294967296` in
  `(+ 0 (ite true 4294967296 0))`, causing `ParetoSearch.linear()` to disable
  native Z3 `Optimize` and fail with `Pareto improvement limit reached`; the
  branch-wrap encoding passes on `0.6.2-dev` (2.09s) and
  [PR #178](https://github.com/gsdlab/chocosolver/pull/178) fixes the
  multiplicative form (0.56s).
- *Population count (`§5.2`)*: Native `bv<N>` models prove full 64-bit bitwise
  equivalences on Z3 over all
  `2^64` inputs matching [`1.c`](https://smt.st/current_tree/verif/popcount/files/1.c):
  `popcount64a == popcount64b` (Z3 3.64s full workload),
  `popcount64b == popcount64c` (`(x * h01) >> 56`, Z3 6.17s full workload), and
  `popcount64a == popcount64_table` (16-nibble LUT, Z3 9.96s full workload), each
  with consistency and 1-bit/table mutation checks, alongside 16-bit SWAR vs
  bit-sum (`bv16`, Z3 1.67s). For HAKMEM 169
  (`% 63`, which took CBMC ~163s), native `bv32` enables a direct end-to-end
  32-bit proof (`popcount32-hakmem-equiv.cfr`, 7 LOC, `urem 63`, Z3 1.54s on
  `f5ea47c` / 4.21s full workload on `1069b85`) without splitting into separate
  compositional lemmas. Kernighan's `x &= x - 1` is verified on Z3 both as an
  8-bit unrolled `bv8` circuit (1.92s, reproducing the p. 146 truncated mutation
  failing uniquely on `0xFF`) and as a `--tl 10` temporal `bv8` lasso proving
  termination and count equality (1.62s). Choco-solver and Alloy do not currently
  support `bv<N>`.
- *KMP & Boyer-Moore string search (`§§5.3–5.4`)*: Exact alphabet bisimulations
  (matching `1.tex` p. 160) pass Choco-solver, Z3 and Alloy across `ok.c`,
  `kmp_eel2.c` (synthesizing unique `"eeel"`), all four CBMC stages of
  `kmp_cocos.c` (`"ccocos"`, `"cococos"`, `"coccocos"`, and fixed `LEN=10`
  UNSAT in 4.9–9.3s), a streaming `--tl 12` temporal `"cocos"` DFA (Z3 3.42s,
  Alloy 16.88s), and both `BM_cat_v1.c` and `BM_cat_v2.c` (`LEN=10`, tracking
  exact `read_ops` `7 vs 5 vs 4` on `"cacat"` plus a buggy-skip mutation).

**Balanced Gray code (Chapter 7).** The native Z3 script
[`gray.py`](https://smt.st/current_tree/gray_code/SMT/gray.py) (`§7.1`) encodes
`2^n` rows and their cyclic XOR transition flags in pure Boolean logic, solving
`BITS=5, CHANGES_MAX=8` in ~0.42s. In Clafer, this exposes a sharp solver
contrast: encoding row distinctness directly as bitwise XOR disjunctions
([`gray-5-balanced-bitwise.cfr`](gray-code/gray-5-balanced-bitwise.cfr)) keeps
Z3 in CDCL/SAT reasoning (5.72s for synthesis, exact `5.txt` validation, and two
negative checks; [`gray-6-balanced.cfr`](gray-code/gray-6-balanced.cfr) solves
all 64 rows and validates `6.txt` on Z3 in 54.94s), whereas encoding distinctness
via integer values (`all disj a; b : Row | a.val != b.val`,
[`gray-5-balanced-values.cfr`](gray-code/gray-5-balanced-values.cfr)) enables
Choco-solver's integer CP propagation (11.85s, alongside Z3 at 22.89s). Two 16-state
temporal lasso models (`--tl 16`, cyclic `xor tick` forcing `loop = 0`, and
`initially (F(...))` visiting all 16 words) demonstrate both pure finite-state
hierarchical per-bit counters
([`gray-4-balanced-temporal.cfr`](gray-code/gray-4-balanced-temporal.cfr),
passing both Z3 at 17.48s and Alloy at 84.68s) and `let`-captured integer
counters ([`gray-4-balanced-temporal-let.cfr`](gray-code/gray-4-balanced-temporal-let.cfr),
Z3 8.43s); using inline `xor c0..c3` rather than a shared `abstract xor Counter`
avoids scope-4 state identity replacement across frames. For `§7.2`,
[`gray_MaxSAT.py`](https://smt.st/current_tree/gray_code/MaxSAT/gray_MaxSAT.py)
places `EQ(ch, XOR)` inside a soft clause against `False` with `ch` otherwise
unconstrained (so penalty 0 is trivially achieved for every Gray code), and the
sum of all transitions is invariant (`2^n`) across every cyclic Gray code;
[`gray-4-optimize.cfr`](gray-code/gray-4-optimize.cfr) models the intended
minimax objective (`<< minimize maxChanges >>`, proving optimum `4` on Choco-solver and
Z3 in ~2.6–2.9s).

**Synthesis (Chapter 15).** Twenty encodings cover four synthesis families from
Chapter 15 (20/20 passed on Choco-solver, 20/20 on Z3, 15/20 on Alloy, plus 4/4 native
Z3Py replays), alongside dedicated models for §15.2.2 Rockey (`synthesis/rockey/`),
§15.2.4 64-bit MMIX MOR (`synthesis/mmix-mor/`), and §15.2.5 universal ASCII
constant loaders (`synthesis/ascii-load/`):

- *Logic circuits (`§§15.1.1–2`)*: Each gate references earlier signals (inputs
  or prior gates) and evaluates across every truth-table row using optional
  output features. All six targets — 4-NAND XOR, Apollo 3-NOR3 AND, 4-gate
  3-bit majority, 5-gate 3-bit full adder, TAOCP 7.1.1 Ex 4 5-NAND XNOR without
  constants, and Ex 5 2-ANDN AND — synthesize validated circuits AND prove
  `(k-1)`-gate minimality UNSAT on Choco-solver and Z3 (0.9–3.5s each; 5/6 also pass
  Alloy, with 5-gate full adder timing out on Alloy).
- *Program & sketching synthesis (`§§15.2.1, 15.2.3`)*: Shift-add-sub
  multiplication ([`mult.py`](https://smt.st/current_tree/synth/pgm/mult/mult.py))
  synthesizes minimal 3-step `×12` and 4-step `×123` programs with `(k-1)`-step
  UNSAT proofs on Choco-solver and Z3 (1.2–3.1s). For TAOCP 7.1.3 Ex 198 UTF-8
  sketching ([`198_v2.py`](https://smt.st/current_tree/synth/pgm/TAOCP_713_198/198_v2.py)),
  Z3 `BitVec >>` is signed arithmetic right shift (`AShr`), so the 22-bit
  constant `0x250000` (sign bit 21 = 1) sign-extends 1s at shift 22 for 4-byte
  UTF-8 prefixes; [`utf8-ashr.cfr`](synthesis/program/utf8-ashr.cfr) enumerates
  all 8 solutions on Choco-solver (4.56s) and Z3 (7.02s), while
  [`utf8-lshr.cfr`](synthesis/program/utf8-lshr.cfr) proves unsigned logical
  right shift (`LShR`) has 0 solutions (UNSAT on Choco-solver/Z3 after `AShr`
  consistency). Wide bit-vector sketching exceeds Alloy's 60s limit.
- *DFA synthesis (`§§15.3.1–2`)*: Modeling states as concrete `State` clafers
  with `on0`/`on1 -> State` references and a prefix trie of symbolic state
  assignments passes all 5 encodings on Choco-solver, Z3 **and** Alloy (1.2–2.1s on
  Choco-solver/Z3; 4.9–60.6s on Alloy). Auditing
  [`DFA/1.py`](https://smt.st/current_tree/synth/DFA/1.py) reveals a source
  discrepancy: training only on `bin(i)[2:]` (`i in 0..255`) omits every string
  of length `>= 2` with a leading `'0'`, allowing the synthesized 4-state DFA
  to falsely accept `"01"`, `"010"`, `"011"`, ... Separate profiles verify both
  the complete leading-zero-safe prefix trie
  ([`dfa-001-4.cfr`](synthesis/dfa/dfa-001-4.cfr)) and the literal `1.py`
  false-acceptance witness
  ([`dfa-001-source-4.cfr`](synthesis/dfa/dfa-001-source-4.cfr)). Divisibility
  models distinguish `2.py`'s split start/accept convention (`4` states for
  div-3) from the minimal shared-start/accept DFAs (`3` states for div-3, `5`
  states for div-5), each with `(n-1)`-state UNSAT minimality proofs and
  independent verification over `0..1023`.
- *Degree-sequence realization (`§15.4.1`)*: Addressing Yurichev's p. 445 note
  that raw Z3 `seq.py` cannot filter isomorphic graphs, modeling unlabeled
  degree-class `Vertex` instances with symmetric `adj -> Vertex *` lets both
  Clafer Choco-solver (`#373`/`#378`/`#380`) and Z3 (`InstanceIsomorphism`) enumerate
  the **exact non-isomorphic realizations**: all `2` non-isomorphic graphs for
  `(3,2,1,1,1,1,1)` (`1.17s` Choco-solver / `1.46s` Z3) and all `12` non-isomorphic
  graphs for Wikipedia `(3,2,2,2,2,1,1,1)` (`1.52s` Choco-solver / `3.34s` Z3),
  alongside all `40` labeled graphs, Havel-Hakimi non-graphic UNSAT for
  `(6,6,6,6,4,3,3,0)` (after checking graphical neighbor `(6,6,6,6,4,4,4,0)`),
  and the 12-vertex, 27-edge default of `seq.py` — all 5 passing on Choco-solver, Z3
  and Alloy.

**Cellular automata (Chapter 21).** In Conway's Game of Life (`§21.1`), each
cell is an optional feature (`c0 ?`, ...); neighbor counts use cardinality over
the union of adjacent cells (`#(nbs) = 3 || (cell && #(nbs) = 2)`). For the 3×3
diamond from [`reverse1.py`](https://smt.st/current_tree/CA/GoL/reverse1.py),
both the [static model](cellular-automata/gol-reverse-diamond.cfr) and the
two-state [temporal model](cellular-automata/gol-reverse-diamond-temporal.cfr)
(`--tl 2`, `phase.start --> phase.goal`) enumerate all 6 zero-border
predecessors on every supported backend (Choco-solver/Z3/Alloy static; Z3/Alloy
temporal). For the 10×13 Space Invader (`reverse2.py`), all three backends
synthesize a validated predecessor. For Steven Eker's 9×11 Garden of Eden
(`eden.py`), separate profiles preserve the source's zero-border finite box and
an unconstrained 11×13 (143-cell) predecessor ring; after checking satisfiable
consistency bases, Choco-solver, Z3 and Alloy all prove both profiles UNSAT (1.7–16.1s).
For still lifes (`SL1.py`, `SL_MaxSAT.py`), all three
backends enumerate all 12 labeled 3×3 boards (5 D4 orbits matching the five
printed RLE files) and all 83 labeled 4×4 boards, while Choco-solver and Z3 maximize
`#Live` to find all 3 optimal 4×4 boards (8 cells) and an optimal 5×5 board
(16 cells, rejecting `> 16`, in ~1.4–1.5s). Larger 20×20 `SL2.py`/`SL3.py`
still-life models (`gol-still-20x20-sl2.cfr`, `gol-still-20x20-sl3.cfr`)
are also included and checked on Z3 and Alloy.

In the 1D cellular automaton script
[`1D_CA.py`](https://smt.st/current_tree/CA/1D/1D_CA.py) (`§21.2`), building
`rules` LSB-first and reversing (`rules = rules[::-1]`) while mapping `(1,1,1)`
to `rules[7]` causes `RULE=r` to execute the 8-bit reversal `bitrev8(r)` of the
standard Wolfram rule: e.g., `RULE=110` executes Wolfram 118, `RULE=30`
executes Wolfram 120, and `RULE=128` executes Wolfram 1, while palindromic
`RULE=90` is unchanged. Both static unrolled models and cyclic-tick temporal
lasso models (`--tl 3`, forcing `loop = 0`) pass on every supported backend:
all 63 Rule 90 oscillators (static Choco-solver/Z3/Alloy and
temporal Z3/Alloy), all 15 source vs 5 Wolfram Rule 30 shift-1 spaceships, and
the Rule 110 contrast where literal source `RULE=110` (Wolfram 118) matches the
published `selected.txt` witness while standard Wolfram Rule 110 is proved
UNSAT on both static and temporal encodings. Native checks replay the unchanged
`GoL_SAT_utils.py`/`SL_common.py` CNF generators via Z3 (including an exhaustive
512-row truth-table check) and invoke `1D_CA._try()` directly.

**Ménage seating.** Each place assigns a man and a woman by their couple
references; its `following` reference closes the circular table. The woman must
belong to neither her left neighbor's couple nor her right neighbor's couple.
Cardinalities of reference targets ensure that each man and each woman appears
exactly once. Like the [native source](https://smt.st/current_tree/other/menage/menage.py),
the base models fix a man in the first labeled seat and retain rotations and
reflections as distinct arrangements.

All three backends, the native enumeration and independent circular placement
agree on all 6, 48 and 1,560 arrangements for three, four and five couples.
The book also counts both alternating-sex parities. The separate
[three-couple variant](menage/both-3.cfr) uses optional `womanFirst` presence to
swap the sexes of both rows during decoding; it has all 12 such arrangements.
This is a change in the represented seating convention, not an extra independent
choice in the original fixed-parity problem. All backends reject two couples,
repeated people and adjacent spouses, including the edge closing the ring.

**Dependency order.** Tasks own references to their prerequisites; each concrete
task refines the abstract relation to its exact source neighbors. Every
prerequisite must have a lower position. Eight distinct positions in `0..7`
form a permutation without introducing an explicit sequence datatype. All three
backends enumerate the same 150 orders as independent available-vertex recursion
and the [native Z3 assertions](https://smt.st/current_tree/other/tsort/tsort_Z3.py).
They also reject cyclic precedence and colliding positions. The separate MK85
four-bit implementation is modeled in `dependency-order/mk85-4bit-unsigned.cfr`
and `mk85-4bit-signed-unsat.cfr`.

**Stable marriage.** The [presence encoding](stable-marriage/presence.cfr) gives
each man an exclusive choice of partner and requires exactly one selected pair
for each woman. A blocking pair exists when both prefer one another to their
selected partners; constraints prohibit that conjunction of choices. The
[reference encoding](stable-marriage/references.cfr) instead stores reciprocal
spouse references and derives each partner's rank. The rank comparisons make
the blocking-pair rule shorter, while the presence version avoids stored
auxiliary ranks and equality tests against partner objects.

Both encodings preserve all ten men, ten women and strict preference lists from
the [source](https://smt.st/current_tree/other/stable_marriage/stable.py).
All three backends agree with independent complete matching search and all three
native programs on a unique matching. This instance's uniqueness is not a
property of stable marriage in general. Separate shared-spouse and
alternative-matching queries pass on all backends for the presence encoding;
the reference encoding's Alloy queries exceeded the deadline despite successful
complete enumeration of the base model.

**Chapter 4 Proofs, Chapter 14 remaining, and Chapter 3 remaining.** Completing the remaining sections of Chapters 4, 14, and 3 surfaced several subtle source properties and discrepancies:
- `proofs/nozerobytes.smt` asserts `HasZeroByte && out == 0` UNSAT (completeness only) and omits the converse `!HasZeroByte && out != 0` (soundness); our `proof-haszero-32` proves both directions on Z3 (using native `bv32`) and demonstrates that dropping `& ~v` still passes the source query while emitting false positives.
- `proofs/xor_swap_Z3_check.py` checks `init_X ^ init_Y != X ^ Y`, which a broken no-op swap also satisfies whenever `x1 != y1`; `proofs/XOR_SAT/main_EN.tex` has a prose sign typo `(x&y)*2 - (x+y)` (the negation `-(x^y)`); `proofs/Dietz_EN.tex` quotes Aha!'s arithmetic `>>s` output (from a signed `int` `userfun`) while proving unsigned `bvlshr`; and `proofs/simplify.py` itself is valid over `Int` (`Z^2`), while our real-domain companion illustrates that the prose rewrite `x < 6 || x > 7` → `x != 6 && x != 7` requires integer `x` (failing for `6 < x < 7`).
- In §14.3's broader fanout fault model (`section.14.3.fanout`), modeling all 50 wires (primary inputs, sub-stems, gate outputs, and 28 fanout branches) of Knuth TAOCP 7.2.2.2 Fig. 40 symbolically proves that `(s->q stuck at 1)` is locally activated yet always masked by `p=1` (undetectable), while covering the remaining 99 detectable faults certifies Knuth's exact minimum of 5 test vectors on Choco-solver and Z3.
- In §3.7 (`equations/modinv/modinv.smt`), picking an even multiple `0x1236 = 3 * 0x0612` loses bit 15 and forces `(m & 0x8000) == 0`, selecting `0x2AAB` where `3 * 0x2AAB ≡ 0x8001 ≠ 1 (mod 2^16)` instead of the true inverse `0xAAAB`. By contrast, the 32-bit Z3Py script uses odd `0x1234567`, uniquely isolating `0xAAAAAAAB`.
- In §3.10 Knuth Exercise 114(a), constraining only the 45 interior clues whose 8-neighborhoods lie strictly inside `1..9 × 21..30` reproduces the exact three-stage deduction (`28 -> 8 -> 1`) without inventing any artificial board boundary. In §3.11, `test_circular` is UNSAT over integers (with declarative minimal conflict core `{C0, C1}`) yet uniquely solvable over exact reals (`C0 = -123/122`, `C1 = -15129/122`). In §3.16 (`problem.3.16.leading32`), Z3 proves (using native `bv32`) the 5-step shift-OR saturation and `0x04BADF0D` multiply-and-table lookup over all `2^32` 32-bit inputs.

**Chapter 22 remaining (Everything Else).** Completing Chapter 22 (15/15 Z3, 9/9 Alloy, 14/15 Choco-solver) produced three especially instructive modeling lessons:
- In §22.5.1 (`other/dep/dependency.py`), using sentinel `999` to mean "not installed" lets an uninstalled library spuriously satisfy `libA >= 6 && libC >= 11` whenever `programA` does not pin `libA`. Replacing sentinels with Clafer optional features (`libA : InstalledLib ?`) fixes this bug structurally, while multi-objective Pareto optimization (`minimize #InstalledLib`, `maximize sum InstalledLib.ver`) cleanly exposes the two-point Pareto front `(3 libs, sum=17, no libD)` vs `(4 libs, sum=27, libD=10)`.
- In §22.7 (`tiling`), naive pairwise non-overlap over candidate placements generated ~450,000 constraints for Knuth's 12-pentomino 8×8 board (OOM on Choco-solver/Alloy, 40.7s on Z3). Factoring per-tile cell coverage booleans `cov_{tid}_{r}_{c}` reduces the model 70× (6,399 lines), allowing Z3 (2.64s), Choco-solver (4.88s), and Alloy (48.48s) to all pass cleanly.
- In §22.1 (`other/MUS/1.cnf`), preserving the verbatim CNF exposes comment-vs-clause typos on clauses #3 and #14, proves MUSer2's 8-clause subformula irreducibly minimal, and enumerates all 7 single-clause MCSs plus PicoMCS's 2-clause MCS `{4, 8}`. In §22.4 (`tsort_MK85.py`), 4-bit bitwise modeling proves unsigned `bvult` yields all 150 orders while signed `bvslt` (`<s 8 == -8`) is UNSAT.

## Run the checks

Install Java 21+ and obtain a `clafersg` (`0.7.0` or later) fat JAR from
[gsdlab/clafer-java](https://github.com/gsdlab/clafer-java), then run from the
repository root:

```sh
python3 PlainClafer/SatSmtByExample/verify.py --jar /path/to/clafersg.jar
python3 -m unittest discover -s PlainClafer/SatSmtByExample -p 'test*.py'
python3 PlainClafer/SatSmtByExample/study_status.py
```

You can also export `CLAFERSG_JAR=/path/to/clafersg.jar` instead of passing
`--jar` on each invocation. Internal problem oracles, strict decoders, and
native replay helpers live under `harness/problems/` and `harness/native/`, with
shared helpers in `harness/common.py` and schema tests under `tests/`. Both
`verify.py` and `check_native.py` record diagnostic wall-clock `elapsed_seconds`
for bottleneck triage alongside JAR hashes
(`study_status.py --verify-report ... --native-report ...`), writing JSON
reports to your system temp directory by default (override with `--report`).

The runner checks Choco-solver and Z3 by default (a full sequential run across all
693 encodings takes several hours, and a small subset of high-resource
encodings such as `transversal-mates-*`, `crossword-british`, and
`mols-arithmetic-7-normalized` requires raising `--timeout` above the 60-second
default; use `--filter` for targeted checks). Use `--backends choco,z3,alloy` to
include Alloy, `--timeout` to change the per-process deadline (automatically
forwarded in milliseconds to `clafersg --timeout` on Z3), `--heap` (default
`4g`) and `--stack` (default `16m`) to tune JVM memory, and `--z3-max-slots`
for large Z3 models. `--filter` selects check IDs with a regular expression.
Known implementation blockers are explicit report entries; `--retry-blocked`
retries them, for example with a patched `--jar`.
Recorded per-backend resource limits remain explicit inconclusive report entries;
`--retry-resource-limits` retries them. Enumeration caps can be set per encoding
and are always checked before a completeness claim.
For unrestricted-label golfer schedules, Alloy uses the manifest's
`golf-partition-cover` workload: a valid witness for each independent partition
and a conclusive UNSAT check excluding every partition. This proves the complete
projected solution set without enumerating symmetric object representations.
Checks use bounded process time and a Java heap limit. They are not timing benchmarks.
Minesweeper's `mine-classification` workload establishes base consistency and
checks both values of every hidden cell; separate complete-enumeration entries
compare entire mine layouts.

Every decoded witness is checked. Enumeration workloads compare complete
projected solution sets, so different auxiliary identities or solution orders
do not imply a mismatch. The manifest explicitly labels optimal-witness workloads:
these validate a placement against an independently established optimum and do
not claim complete enumeration.
Reaching the enumeration cap, a timeout, or an inconclusive solver result fails
the requested check; it cannot establish UNSAT or completeness. The independent
Sudoku search stops after two solutions when checking uniqueness. Negative cases
check impossible assignments, conflicting placements and schedules, and claimed
improvements over the independently computed optima. The oracle tests include
deliberately corrupted witnesses.

The report and diagnostic output stay in ignored build output. A deferred
encoding remains deferred even when the default pilot suite passes. The optional
Alloy run includes unresolved Sudoku, menu, nonogram and temporal checks that exceed resource limits.
Some digit and weight-synthesis encodings also have recorded resource limits.

To rerun the original programs, install Z3Py in a separate Python environment and
provide a source tree containing the files listed in `check_native.py` at their
original relative paths:

```sh
python3 PlainClafer/SatSmtByExample/check_native.py --sources /path/to/book/source
```

This helper performs no downloads. It executes the Python examples, loads the
original animal SMT-LIB assertions and queens DIMACS clauses into Z3, and checks
their results against the independent references. Embedded Python 2 listings
receive print-syntax adaptation only, in memory. Their constraints and
enumeration loops remain unchanged. Native
solver versions and source identities are recorded with the local results.
For the maximum-clique example this helper checks only the input graph, and
records that limitation. The quantified formulas are loaded from their original
SMT-LIB files. The water-pouring program is run unchanged. Regex checks enumerate
the published DFA graphs and compile the original C matchers with `cc`, which
must be installed. Complete-language claims come from DFA enumeration; matcher
probes cover accepted words and selected rejected inputs. `--filter` selects
source checks by name.
For the fruit puzzle, only the nonstandard MK85 enumeration command is replaced;
its assertions are unchanged. For the nonogram, execution stops before the
source's early exit, then the original constraints are used to enumerate all
distinct row bitmaps.
