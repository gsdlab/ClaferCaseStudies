# SAT/SMT by Example in Clafer — Study Findings, 3-Way Evaluation & Roadmap

This report synthesizes what we learned from auditing and modeling Dennis Yurichev's
*SAT/SMT by Example* (April 21, 2026 edition, 28 chapters, 636 pages) in **Clafer**
using the Java toolchain (`claferc` / `clafersg`) across all three backends (**Choco-solver**,
**Z3**, and **Alloy**), updated through **Clafer `0.7.0`** (`release-0-6-2@fec0782`,
including merged language and backend PRs `#172`–`#181`, `#214`, `#219`–`#225`, `#230`,
`#259`, `#268`, `#274`, `#277`, `#279`, `#288`–`#291`, `#293`, `#296`, `#297`, `#305`–`#311`,
`#314`, `#315`, `#317`, `#318`, `#325`, `#326`, `#328`–`#330`, `#332`, `#335`–`#340`,
`#355`, `#356`, `#358`–`#369`, `#372`–`#374`, `#376`–`#378`, and `#380`).

> **Versions.** Clafer 0.7.0 was developed under the version number 0.6.2, on the branch
> `release-0-6-2`. Builds recorded here and in the JSON files as `0.6.2-dev`, `0.6.2+<commit>`
> or `0.6.2@<commit>` are development builds of 0.7.0; there is no 0.6.2 release.

It separates **expressibility**, **solving success**, **compilation/encoding cost**, and
**backend portability**, documents the **upstream tool bugs/bottlenecks** (all resolved in
`0.6.2@fec0782` — including `#319`–`#321`, `#334`, `#350`–`#353`, Choco-solver non-isomorphic
cyclic-reference symmetry breaking `#373`/`#378`/`#380`, and Alloy Tseitin SAT elimination
`#377`, with `#354` closed as single-seed Z3 variance) and
**14 book/source discrepancies** discovered along the way, compares **before vs. after**
the `0.7.0` language additions (`bv<N>`, indexed sequences & parameterized abstractions,
compile-time index folds, filtered `sum`/`count` comprehensions, and relational
`inverse`/`closure`/`rclosure`) across a controlled zero-contention 3-way benchmark,
and tracks status against our **tiered Clafer roadmap**.

---

## 1. Executive Summary & Coverage Accounting

Every chapter (Chapters 1–28) of the April 21, 2026 edition has been audited against
the original book PDF and public source tree (`https://smt.st/current_tree/`):

| Inventory Metric (`traceability.json`, 538 entries) | Count | Meaning |
| --- | ---: | --- |
| `pilot-checked` | **322** | Modeled in Clafer and validated by at least one checked encoding + independent oracle (including all four Knuth order-10 transversal proofs `a`–`d`) |
| `reference-only` | **110** | Audited prose, bibliography, glossary, or commentary without a separate supplied modeling instance |
| `container` | **92** | Structural chapter/section headers whose child entries are tracked individually |
| `reviewed-pending` | **11** | Modeled/analyzed SAT/CP scale or DRAT-proof boundaries (4 Ch. 11 Social Golfer + 7 Ch. 12 MOLS) |
| `pilot-in-progress` | **1** | Order-8 free MOLS synthesis (`problem.12.2.1.default8`, where witness checking passes but free synthesis exceeds 600s) |
| `awaiting-source-data` | **2** | Required upstream data file missing from public source distribution (`§14.1`, `§3.10` Knuth `b`) |
| `pending-review` / `scope-review` / `not-modeled` | **0** | Zero unaudited sections and zero unmodeled eligible textbook problems remain |

| Encoding Manifest Metric (`encodings.json`, 693 encodings) | Count | Notes |
| --- | ---: | --- |
| `checked` | **639** | Verified on Clafer `0.7.0` (`release-0-6-2@fec0782`, with all `639/639` checked baselines on `0.6.2+fec0782`, full 2,287-check sweep `1,599` passed, `0` unexpected failures, and `0` legacy `0.6.1`/`0.6.2-dev` baselines remaining) |
| `inconclusive` | **54** | Compile cleanly; exceed solver time/search limits even under high-resource `300s–900s` WSL runs (large Ch. 11/12 Latin/Golfer searches, 32-input integer sorting proofs, 10×10 PCB MaxSAT, and free 16-hex CRC-64) |
| `blocked-implementation` | **0** | All 6 original tool bugs, all 11 follow-ups (`#292`–`#321`), and all 5 regression tickets (`#334`, `#350`–`#354`) are resolved in `release-0-6-2@fec0782` (`#353` fixed by merged Alloy BVE PR `#377`; `#354` closed as Z3 single-seed variance) |

**Artifact footprint**: `1,129` `.cfr` files totaling **`148,643` lines** (down from
`459,081` lines before adopting Clafer `0.7.0` native `bv<N>`, indexed sequences
`T[N]`/`T[R][C]` + parameterized abstractions `<N, T>`, compile-time index folds,
filtered `sum`/`count` comprehensions, and relational `inverse`/`closure`/`rclosure` —
**`-310,438` net `.cfr` lines, `-67.6%`** across the entire collection, completing
`ClaferCaseStudies#3` and `ClaferCaseStudies#4`), including 3 shared library modules
under [`lib/`](lib/README.md) imported by `23` `.cfr` files across `8` topic directories;
`179` `.py` files across `89` topic directories; and **230/230** passing unit tests
(strict JSON decoders compatible with JSON format 2 `#268`, negative/mutation rejection,
independent oracles, generator parity, library integrity, and schema invariants).

### Expressibility vs. Solving vs. Backend Portability (693 Registered Encodings)

Keeping expressibility, solving success, and backend portability distinct prevents
conflating language expressiveness with solver-theory limits:

| Backend | Checked & Passed | Resource-Limited | Unsupported (Feature) | Blocked (Bug) | Not Run / Inconclusive |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Z3** | **565** (+3) | 125 (-2) | **0** | **0** | 3\* |
| **Choco-solver** | **514** (+5 / -20 `bv`) | 68 (-15) | 108 (77 temporal/`real`/`double`/wide-int + 31 `bv<N>`\*\*) | **0** | 3\* |
| **Alloy** | **248** (+3 / -30 `bv`) | 277 (-7) | 164 (129 opt/`real`/`double`/string/wide-int + 35 `bv<N>`\*\*) | 3 (`Alloy#361`) | 1\* |

\*Includes `sudoku-symbolic` (`not-run`, though `sudoku/symbolic-book.cfr` finds a solution `-n 1` on Z3 in `25.48s` on `fec0782`; proving uniqueness `-n 2` takes longer) plus (for Z3 and Choco-solver) two Alloy-only decision companions (`maxsat-gcd-alloy`, `maxsat-lcm-alloy`) whose full optimization counterparts (`maxsat-gcd-14-8`, `maxsat-gcd-300`, `maxsat-lcm-4-6`) are checked on both Z3 and Choco-solver. Z3 supports **100%** of the Clafer features used across all 693 encodings (`0` feature gaps).

\*\*Deltas relative to `0.6.2+50058287` (with 7 legacy Alloy-timeout entries now explicitly tagged in `resource_limited.alloy` rather than untagged in `checks.alloy`, placing the true `50058287` Alloy baseline at `275` passed / `284` resource-limited): **9 previously resource-limited backend checks flipped to passing** on `0.6.2@fec0782` — `jobshop-10x10-sas` (`3.19s`) and `jobshop-10x10-idiomatic` (`3.92s`) on **Choco-solver** (PR `#311`), `vm-packing-hosted-minimum` (`0.77s`) and `backup-hosted-optimize` (`0.67s`) on **Choco-solver** (PR `#223`), `golf-5-4-5` (`2.01s`, PR `#277`) and `golf-5-4-5-idiomatic` (`1.42s`, PR `#222`) on **Z3**, and `sudoku-sat-onehot` (`2.39s`, PR `#297`), `sudoku-named` (`53.19s` base workload, indexed rewrite + PR `#377`; separate `sudoku-duplicate` negative probe still times out on Alloy), and `school-klee-q1-bits` (`75.39s`, PR `#377`) on **Alloy** — plus 1 new encoding (`numberlink-pcb-closure`, passing Choco-solver `0.83s` & Z3 `9.67s`). Simultaneously, `47` bitvector-heavy encodings were migrated to native `bv<N>` (`Z3`-only in `0.7.0`, replacing >260k LOC of generated Boolean bit-circuits), moving `31` Choco-solver and `35` Alloy entries into `Unsupported (Feature)`.

### High-Resource `0.7.0` Follow-Up (Removing Artificial Harness Caps)

Re-running blocked, `UNKNOWN: canceled`, OOM/stack-overflow, and `inconclusive` encodings
on **Clafer `0.7.0`** (`50058287`) with WSL resources (`AMD Ryzen 9 9950X3D2`, `-Xmx4g`–`14g`,
`-Xss32m`–`64m`, `300s`–`900s` timeouts, and `--timeout` forwarded to `clafersg` for Z3)
produced three concrete takeaways:

1. **Forwarding `--timeout` to Z3 eliminated the hidden 10s optimization cutoff**:
   `test-suite-source-lines` (`24.80s`), `test-suite-source-lines-hierarchy` (`22.73s`),
   `dorm-prose` (`155.36s`), `dorm-dummy` (`184.33s`), and `dorm-source` (`201.16s`) all
   **passed** on Z3 once `--timeout` overrode Z3's 10s default (now visibly reported via PR `#219`).
2. **Raising the deadline from 60s to 300s–600s flipped 10 `inconclusive` encodings to `checked`**:
   - **All four Knuth order-10 transversal exact-cover proofs** passed on Z3:
     `transversal-mates-a` (`182.86s`), `b` UNSAT (`196.25s`), `c` (`356.19s`), and `d` UNSAT (`181.91s`).
   - Full 15×15 **`crossword-british`** free string synthesis passed on Choco-solver (`166.27s`).
   - Free order-7 MOLS synthesis **`mols-arithmetic-7-normalized`** passed on Z3 (`242.55s`).
   - **`lzss-table-14-minimum`** passed on Choco-solver (`72.98s`), and order-7/9/10
     **`mols-references-{7,9,10}-witness`** passed on both Choco-solver (`6.0`–`6.4s`) and Z3 (`8.1`–`23.1s`).
3. **Higher heap/stack separated JVM crashes from solver-algorithmic limits**:
   `-Xss64m` eliminated frontend desugaring `StackOverflowError` on `test-suite-*-hierarchy`,
   and `-Xmx12g`/`14g -Xss64m` eliminated every `OutOfMemoryError` and `StackOverflowError`
   on Alloy (`menu-cents`, `workshop-exact`, `keypad-*`, `consecutive-set-1050`,
   `sorting-bounded-32`, `strtodx-*`, `recurrence-*`)—all ran cleanly until hitting the
   `300s` Kodkod bit-blasting search timeout. Meanwhile `crc64-zero-16hex-free` still timed
   out at `900s` (bit-blasted) and `120s` (native `bv64`, vs. `510s` native CBMC+Z3), and
   order-8+ free MOLS / Tarry-UNSAT / open Social Golfer cases remained `>600s`.

**Bottom line**: Clafer expressed **100% of eligible textbook problems across all 28
chapters**—configuration, scheduling, graph optimization, exact cover, combinatorial
design, regex/DFA synthesis, program synthesis, symbolic execution, IEEE 754 / exact
rational verification, cellular automata, and cryptanalysis. With Clafer `0.7.0`'s three
evidence-backed language additions (`bv<N>`, indexed sequences/templates, and filtered
comprehensions), total `.cfr` code shrank by **67.6% (`-310k` LOC)** while previously
intractable idiomatic models (`vm-packing/hosted`, `backup/hosted`, `golf-5-4-5-idiomatic`,
`jobshop-10x10-idiomatic`, `sudoku/sat-onehot`) now match or beat hand-tuned flat encodings.

---

## 2. What Worked Remarkably Well in Clafer

Clafer's small unified core—where a single construct (`clafer`) acts simultaneously as a
feature, class, association, attribute, or temporal state—consistently outperformed raw
SMT-LIB/SAT encodings in clarity whenever problems involved objects, choices, ownership,
or invariants:

1. **Optional features & `mux`/`xor` groups eliminate sentinel bugs by construction.**
   In §22.5.1 (`dependency.py`), encoding "not installed" as `999` introduced a real bug
   (`999 >= 6` falsely satisfies `libA >= 6`). In Clafer (`package-manager/fm-base.cfr`
   and pure feature model `package-manager/fm-xor-base.cfr`), optional clafers (`libA : InstalledLib ?`)
   and `mux` version groups make uninstalled packages structurally absent—and nesting
   dependency constraints inside each optional package eliminates explicit `some self`
   guards completely.
2. **Reciprocal references + parameterized templates turn combinatorial structures into one-line models.**
   - *4×4 Domino Tiling* (`tiling/domino-4x4-matching.cfr`, **1 line** importing 18-line `lib/graph.cfr`):
     `board : DominoGrid<4, 4>` instantiates a reusable 5-line `DominoGrid<R, C>` built on
     `MatchedNode` (`[ partner.partner = this ]`) with clamped 2D neighbor slices—replacing
     93 LOC of SAT placement exclusions and enumerating all 36 tilings in `0.60s` (Choco-solver) /
     `0.74s` (Z3) / `1.07s` (Alloy).
   - *Stable Marriage* (`stable-marriage/references.cfr`): `[ wife.husband = this ]` and
     `[ husband.wife = this ]` encode a perfect bipartite matching in two lines.
3. **Local context scoping & filtered comprehensions eliminate boilerplate without sacrificing Choco-solver speed.**
   - *Zebra Puzzle* (`zebra/cbmc-houses.cfr`, **56 LOC**): Every same-house clue is a
     zero-quantifier equivalence inside `abstract House` (`[ nation.Englishman <=> color.Red ]`),
     solving in `0.62s`–`0.93s` across all three backends.
   - *VM Packing & Backups* (`vm-packing/feasible.cfr`, `backup/feasible.cfr`): Clafer `0.7.0`'s
     `[ usedRam = (sum v : VM where v.host = this | v.ram) ]` (PR `#230`) encapsulates capacity
     invariants inside `abstract Server` / `abstract Storage` without 11–13-term `if-then-else`
     chains, solving in `0.72s`–`1.14s` on Choco-solver and Z3—while PR `#223` simultaneously fixed
     the Choco-solver blowup on the dual `hosted -> VM *` relation (`>60s` → **`0.64s`–`0.74s`**!).
   - *Register Allocation* (`register-allocation/allocation.cfr`): `[ #live.dref.reg.dref = #live ]`
     inside `abstract LivePoint` captures graph coloring over simultaneous live variables
     without writing pairwise `v_i.reg != v_j.reg` interference edges.
4. **Compile-time indexed sequences (`T[N]`, `T[R][C]`, slices, static `for`/`if`) erase codegen across grids and designs.**
   - *Sudoku* (`sudoku/grid.cfr`, **11 LOC** vs. 47 LOC), *SAT One-Hot Sudoku* (**20** LOC + 18-LOC
     `lib/graph.cfr` = 38 LOC total via `Grid<9, 9, Cell>` vs. `9,107` LOC), *20×20 GoL Still Life* (`15` LOC vs. `1,315` LOC),
     *6-bit Balanced Gray Code* (**12** LOC vs. `3,303` LOC), *Social Golfer* (`Week<NumGroups, Size>`
     `18–31` LOC vs. `66–109` LOC), and *Latin / MOLS / 3-MOLS* (`20–25` LOC per order) all
     compile purely in the frontend and remain **100% portable across Choco-solver, Z3, and Alloy**.
5. **Native `bv<N>` bitvectors (PR `#224` + `#274`) cut bit-level chapters by 50×–800×.**
   - *64-bit Simple Hash* (`5,810` → **9 LOC** `bv64`, enumerating all 16 preimages in `0.62s`),
     *4-round Megahash* (`~780` → **9 LOC** `bv32`), *64-bit Bizarre XOR & Dietz* (`1,644` → **4 LOC**),
     *31-bit OpenWatcom LCG* (`3,234` → **9 LOC** `bv31`), *CRC-64* (`15,531` → **41 LOC** `bv64`),
     and *direct end-to-end 32-bit HAKMEM `% 63`* (**7 LOC** `bv32`, eliminating the former
     compositional lemma split).
6. **Declarative temporal lassos (`--tl`, `-->`, `initially`, `let`) replace manual step unrolling.**
   - *Water Pouring* (`water-pouring/temporal.cfr`, **22 LOC**), *Balanced Gray Code*
     (`gray-4-balanced-temporal.cfr`, `--tl 16`), *KMP / Boyer-Moore / Kernighan / Binary Search*
     verification, *3×3×3 Rubik's Cube* (`rubik/cube3-temporal.cfr`), and *CRC-16 LFSR*
     (`crc-cracker-16-temporal.cfr`, **25 LOC** using `abstract final Crc16Lane` + `bv16`,
     uniqueness proved in **`1.53s`** on Z3).
7. **Multi-theory Z3 support (`bv<N>`, `real`, `double`, unbounded `integer`, `string`, Pareto `<< minimize >>`)**
   handled exact rational floor/ceiling proofs (`§4.14`), 8-point algebraic FFT == DFT
   (`§17.1.4`), 64-bit unsigned division-by-multiplication (`§16.4.1`), exact-rational
   `strtodx` parser conversion (`strtodx/conversion.cfr`, `§18.7`), and constant IEEE 754
   binary64 `double` scaling/overflow spot-checks (`strtodx/conversion-double.cfr`, checked
   against compiled C in `0.60s`).

---

## 3. Controlled 3-Way Comparison Study (Before vs. After Clafer `0.6.2@fec0782`)

To evaluate readability, compilation/encoding cost, and solving speed separately—and to
verify **both what `0.7.0`'s merged PRs fixed and what still remains slow or shows minor
heuristic tradeoffs**—we re-ran our zero-contention 53-row benchmark suite sequentially on
**`release-0-6-2@fec0782`** (30s timeout per backend, `-Xmx4g -Xss16m`; LOC counts
non-blank, non-comment lines including transitive `--import` files; `-n 0` measures JVM
startup ~`0.35s` + frontend + Z3 encoding without solving\*) and compared directly against
the earlier **`0.6.2-dev`** baseline from before PRs `#214`–`#380`, followed by a full
639-encoding + negative-probe verification sweep (`2,287` checks, **`1,599` passed**,
zero unexpected failures, and exact `fec0782` verification of the Choco-solver non-isomorphic
graph checks and PR `#377` Alloy wins):

| Family | Treatment / Model | LOC (Before → Now) | Z3 Encode (`-n 0`) | Choco-solver (Before → Now) | Z3 (Before → Now) | Alloy (Before → Now) | Native Ref. |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Job-Shop 3×3** (§22.8.2) | Flat (`jobshop-3x3-opt.cfr`) | 32 | `0.53s` | `0.52s` → `0.52s` | `0.55s` → `0.58s` | unsup. | `job_fix.py` (`5.58s` total) |
| | Idiomatic OO (`idiomatic-3x3-opt.cfr`) | 33 | `0.59s` | `0.58s` → `0.55s` | `0.65s` → `0.62s` | unsup. | |
| **Job-Shop 10×10** (§22.8.1) | Flat 450 pairs (`jobshop-10x10-m842.cfr`) | 743 | `0.93s` | `>30s` → **`3.32s`** | `1.85s` → `1.93s` | unsup. | `job_fix.py` (`5.58s` total) |
| | Idiomatic 1 quant (`idiomatic-10x10-m842.cfr`) | **229** (-69%) | `9.10s` → **`0.99s`** | `>30s` → **`3.70s`** | `9.99s` → **`2.28s`** | unsup. | |
| **Domino 4×4** (§22.7.2, 36 sols) | Flat SAT 68 excl (`domino-4x4.cfr`) | 93 | `0.52s` | `0.54s` → `0.56s` | `0.60s` → `0.60s` | `0.94s` → `0.93s` | `other-extra` (`0.20s`) |
| | Idiomatic `one(...)` (`domino-4x4-one.cfr`) | 41 | `0.51s` | `0.60s` → `0.59s` | `0.55s` → `0.55s` | `0.85s` → `0.87s` | |
| | `DominoGrid<4,4>` (`domino-4x4-matching.cfr`) | 35 → **19** (1 + lib) | `0.63s` | `0.53s` → `0.58s` | `0.63s` → `0.72s` | `1.43s` → **`1.06s`** | |
| **PCB 4×4 Router** (§8.8.2) | MaxSAT `#EmptyCell` (`pcb-small-maxsat.cfr`) | 123 | `0.65s` | `0.71s` | `0.68s` | unsup. | `numberlink_WBO.py` |
| | `#315` `inverse`/`closure`/`rclosure` (`pcb-small-closure`) | **17** (-86%) | **`9.32s`**†† | **`0.83s`** | `9.67s` (`0.35s` solve) | **`1.87s`**\*\* | |
| **VM Packing** (§10.3, opt 5) | `#230` Comprehension (`minimum-servers.cfr`) | 59 (clean `sum where`) | `0.69s` | `0.78s` → `0.88s` | `1.04s` → `1.21s` | unsup. | `VM_pack.py` (`0.27s`) |
| | Idiomatic `hosted*` (`hosted-minimum-servers.cfr`) | **55** | `0.67s` | `>30s` → **`0.74s`** | `2.32s` → **`1.87s`** | unsup. | |
| **Backups** (§10.2, opt 5) | `#230` Comprehension (`backup/optimize.cfr`) | 57 (clean `sum where`) | `0.63s` | `0.71s` → `0.72s` | `0.89s` → `0.97s` | unsup. | `backup.py` (`0.18s`) |
| | Idiomatic `stored*` (`hosted-optimize.cfr`) | **56** | `0.66s` | `>30s` → **`0.63s`** | `3.09s` → **`2.58s`** | unsup. | |
| **Social Golfer 5-4-5** (Ch. 11) | `Week<5,4>` (`5-4-5.cfr`, `#330` fixes `i+1`!) | 109 → **29** | `1.05s` | `2.54s` → `2.72s` | `>30s` → **`1.98s`** (`1.71s` `i+1`) | unsup. | `gen.py` (`0.16s`) |
| | Idiomatic `Group<4>` (`5-4-5-idiomatic.cfr`) | 59 → **17** | `0.73s` | `20.43s` → `20.26s` | `>30s` → **`1.35s`** | unsup. | |
| | Inverse `#308`+`#309`, restricted subspace† (`5-4-5-inverse.cfr`) | 66 → **13** | `0.73s` | `1.15s` → **`1.05s`** | `1.03s` → `1.03s` | unsup. | |
| **Package Mgr** (§22.5.1) | Flat `999`-sentinel (`z3-source-p1-p7-opt.cfr`) | 22 | `0.55s` | `0.49s` → `0.52s` | `0.54s` → `0.54s` | unsup. | `dependency.py` (`0.05s`) |
| | Idiomatic Optional (`fm-p1-p7-opt.cfr`) | 28 | `0.55s` | `0.54s` → `0.54s` | `0.54s` → `0.57s` | unsup. | |
| | Pure FM `mux` (`fm-xor-p1-p7.cfr`) | 42 | `0.51s` | `0.49s` → `0.50s` | `0.53s` → `0.56s` | `0.85s` → `0.80s` | |
| **Two-Bit Adder** (§2.3.2, 16 sols) | Flat Gates (`gates.cfr`) | 12 | `0.48s` | `0.44s` → `0.41s` | `0.51s` → `0.51s` | `0.69s` → `0.66s` | `adder.cnf` (`0.11s`) |
| | Modular `Word<2>` (`lib/bits` + `modular-gates`) | 30 → 49 (generic lib) | `0.52s` | `0.50s` → `0.50s` | `0.53s` → `0.56s` | `0.78s` → `0.81s` | |
| | Integer Arithmetic (`integers.cfr`) | **7** | `0.47s` | `0.40s` → `0.40s` | `0.51s` → `0.51s` | `0.69s` → `0.67s` | |
| **Sudoku Inkala** (§8.1.1) | Idiomatic Symbolic (`symbolic-book.cfr`) | 35 | `4.77s` → **`1.58s`** | `>30s` → `>30s` | **`25.48s`** (`-n 1`) | `>30s` → `>30s` | `sudoku.py` (`0.47s`) |
| | Indexed `Row + c[9]` (`book.cfr`) | 63 → **34** | `0.66s` | `2.09s` → **`1.75s`** | `1.05s` → `1.14s` | `>30s` (`53.19s` full) | |
| | `#297` `one(...)` Grid (`sat-onehot.cfr`) | 9,107 → **38** (20 + lib) | `2.82s` → **`0.96s`** | `2.85s` → **`1.99s`** | `2.67s` → **`1.07s`** | `>30s` → **`2.39s`** | |
| | Indexed KLEE Bitmask (`klee-bitmask.cfr`) | 350 → **38** (20 + lib) | `0.98s` | unsup. | `4.41s` | unsup. | |
| **Zebra Puzzle** (§8.2) | Idiomatic OO `House` (`cbmc-houses.cfr`) | **56** | `0.57s` | `0.60s` → `0.61s` | `0.59s` → `0.58s` | `1.25s` → **`0.86s`** | `zebra.py` (`0.09s`) |
| | Flat SMT Ints (`smt.cfr`) | 70 | `0.56s` | `0.55s` → `0.58s` | `0.59s` → `0.58s` | `0.97s` → `1.03s` | |
| | SAT One-Hot (`sat-onehot.cfr`) | 215 | `0.62s` | `0.73s` → `0.76s` | `0.64s` → `0.69s` | `1.58s` → `1.45s` | |
| **Water Pouring** (§8.21) | Static 7-step (`seven-pours.cfr`) | 36 | `1.04s` → **`0.71s`** | `0.94s` → **`0.68s`** | `0.88s` → **`0.71s`** | `4.91s` → **`2.71s`** | BFS/Z3 (`0.20s`) |
| | Temporal `--tl 8` (`temporal.cfr`) | **22** | `0.32s`\* | unsup. | `0.92s` → `0.88s` | `>30s` → `>30s` | |
| **MOLS(3)** (§12.2.1) | Indexed Int Codes (`arithmetic-3-normalized.cfr`) | 40 → **20** | `0.58s` | `0.56s` → `0.60s` | `0.60s` → `0.60s` | `>20s` → **`2.23s`**\*\* | `MOLS2_par.py` (`0.13s`) |
| | Indexed Pair Objs (`references-type-3-normalized`) | 42 → **21** | `0.64s` | `0.55s` → `0.61s` | `0.65s` → `0.67s` | `1.04s` → **`0.85s`** | |
| | Indexed Ref Unions (`references-3-normalized.cfr`) | 42 → **21** | `0.63s` | `0.53s` → `0.59s` | `0.64s` → `0.65s` | `1.01s` → **`0.89s`** | |
| **64-bit Simple Hash** (§19.2.7, all 16) | Native `bv64` (`hash-preimage-all16.cfr`) | 5,810 → **9** (-99.8%) | `1.96s` → **`0.51s`** | unsup. (`bv`) | `2.45s` → **`0.60s`** | unsup. (`bv`) | `3.py` (`0.15s`) |
| **Megahash 4-Round** (§19.2, UNSAT) | Native `bv32` + `r[5]` (`megahash-4round-book-unsat`) | ~780 → **9** (-98.8%) | `0.53s` | unsup. (`bv`) | **`0.58s`** | unsup. (`bv`) | `1.c` / Z3 (`0.1s`) |
| **CRC-64 Free** (§13.1–2) | Native `bv64` `alter-1` (`crc64-alter-1-free.cfr`) | 15,531 → **41** (-99.7%) | `0.78s` | unsup. (`bv`) | `5.59s` → **`4.99s`** | unsup. (`bv`) | CBMC/Z3 (`~5s`) |
| | Native `bv64` `undisciplined` (`-n 2` unique) | 6,810 → **9** (-99.9%) | `0.66s` | unsup. (`bv`) | `15.52s` → **`8.93s`** | unsup. (`bv`) | Z3 (`~2s`) |
| **CRC-16 Cracker** (§13.3, `-n 2`) | Static `bv16` RHS `^` (`#329`, `crc-cracker-16-tied`) | 597 → **22** (-96.3%) | `0.58s` | unsup. (`bv`) | `0.75s` → `0.77s` | unsup. (`bv`) | `CRC_cracker.py` (`1.35s`) |
| | Temporal `abstract final Crc16Lane` `bv16` | 147 → **25** (-83.0%) | `0.30s`\* | unsup. (`bv`) | `3.50s` → **`1.55s`** | unsup. (`bv`) | |
| **KMP `cocos` Verif.** (§5.3) | Static unrolled `LEN=10` (`kmp-cocos-fixed-len10`) | 185 | `0.61s` | `0.66s` → `0.75s` | `0.62s` → `0.63s` | `1.65s` → `1.70s` | `verif-kmp` (`0.19s`) |
| | Temporal `--tl 12` (`kmp-cocos-temporal-equiv`) | **76** (-59%) | `0.31s`\* | unsup. | `1.16s` → **`0.87s`** | `7.85s` → `7.95s` | |
| **64-bit Proofs** (§4.1, §4.3) | Bizarre XOR `bv64` UNSAT (`bizarre-64-equiv.cfr`) | 1,644 → **4** (-99.8%) | `0.47s` | unsup. (`bv`) | `0.90s` → **`0.48s`** | unsup. (`bv`) | Z3 (`0.05s`) |
| | Dietz unsigned `bv64/65` UNSAT (`unsigned-64-equiv`) | 1,648 → **4** (-99.8%) | `0.47s` | unsup. (`bv`) | `0.89s` → **`0.49s`** | unsup. (`bv`) | Z3 (`0.05s`) |
| **Popcount Verif.** (§5.2) | `popcount64` b vs c `bv64` UNSAT (`#296` fixed!) | 3,368 → **6** (-99.8%) | `0.46s` | unsup. (`bv`) | `5.30s` → **`2.97s`** | unsup. (`bv`) | Z3 (`~1s`) |
| | Direct 32-bit HAKMEM `% 63` `bv32` UNSAT (`#296`!) | split → **7** (direct!) | `0.48s` | unsup. (`bv`) | `6.87s` → **`1.46s`** | unsup. (`bv`) | Z3 (`~1s`) |
| **LCG 31-bit Seed** (§17.1.5) | Native `bv31` 3-output (`lcg-3outputs.cfr`) | 3,234 → **9** (-99.7%) | `0.50s` | unsup. (`bv`) | **`2.30s`** | unsup. (`bv`) | `Z3_solve.py` (`0.3s`) |
| | Bit-31 invariance UNSAT (`lcg-bit31-invariance`, `#296`) | 6 (readable!) | `0.48s` | unsup. (`bv`) | `>60s` → **`0.47s`** | unsup. (`bv`) | Z3 (`0.01s`) |
| **GoL Still 20×20** (§21.1.2) | Indexed 20×20 `sl2` (`gol-still-20x20-sl2.cfr`) | 1,315 → **15** (-98.9%) | `1.24s` | **`1.73s`** | **`1.42s`** | **`6.87s`** | Z3 (`~1s`) |
| **GoL Eden Infinite** (§21.1.1) | Indexed 11×13 UNSAT (`gol-eden-infinite.cfr`) | 101 | `0.83s` | **`3.65s`** (`9.39s` abs) | **`1.01s`** | **`11.68s`** | `eden.py` |
| **Balanced Gray 4-bit** (§7.1–2) | Inline 4-bit (`gray-4-balanced.cfr`) / Minimax Opt (`#356`!) | 12 / 17 | `0.84s`/`0.71s` | **`1.15s`** (`1.18s` abs) / **`0.98s`** | **`0.87s`** / **`1.30s`** | — | `gray.py` |
| **Balanced Gray 6-bit** (§7.1) | Inline 12-LOC `#308` fold (`gray-6-balanced.cfr`) | 3,303 → **12** (-99.6%) | `2.16s` | **`>30s`** | **`>30s`**‡ | **`>30s`** | `gray.py` (`~20s`) |

\*Temporal `-n 0` encode times (`0.30s`–`0.32s`) reflect PR `#259`, which defers bounded `TemporalEncoding` construction until `nextTrace()` or `checkAssertions()` is actually invoked.
\*\*`mols-arithmetic-3-normalized` base model solves in `2.23s` on Alloy and `pcb-small-closure` base model solves in `1.87s` on Alloy, though their UNSAT/negative sub-probes still exceed `60s` on Alloy's stock MiniSatProver.
†`5-4-5-inverse.cfr` pins `p[4*g].w[wk] = g` in every week `1..4`, keeping the five week-0 block leaders in distinct groups every week (so they never meet). Every solution it finds is a valid 5-4-5 schedule, but this is a real restriction of the solution space rather than pure group-label symmetry breaking; its timings (`1.05s` Choco-solver / `1.03s` Z3) therefore reflect a restricted schedule class rather than an apples-to-apples comparison with the unrestricted `5-4-5.cfr` and `5-4-5-idiomatic.cfr` encodings.
††On `pcb-small-closure.cfr` (16 cells), Z3 spends `9.32s` encoding `closure(adj)`/`rclosure(adj)` across `all x : Cell` and only `0.35s` solving!
‡`gray-6-balanced.cfr` (12 LOC) exhibits Z3 CDCL search variance (`10.41s` on `f5ea47c`, `>30s` in this 30s single-run cutoff, passing within the 90s full sweep vs. `~20s` native `gray.py`).

### What Is Now Great vs. Remaining Minor Tradeoffs (`release-0-6-2@fec0782`)

**Major confirmed wins across `release-0-6-2@fec0782`:**
1. **All 5 filed regression tickets (`#350`–`#354`) plus `#334` are RESOLVED — with huge bonus wins across Choco-solver & Alloy!**
   - **`#353` (Alloy Tseitin SAT preprocessing — PR `#377`)**: `rubik/cube3-8step.cfr` Alloy recovered from `>112s` timeout → **`47.82s` PASS**; **`school-klee-q1-bits`** Alloy flipped from timeout → **`75.39s` PASS**; **`sudoku-named`** Alloy passes in **`53.19s`** (separate `sudoku-duplicate` negative probe remains Alloy-limited); **`xml-smt-mutation`** Alloy dropped `49.27s` → **`13.58s` (3.6× faster!)**; and 7 additional Alloy workloads sped up `1.9×`–`2.0×` (`water-pouring/seven-pours` `3.91s` → `2.71s`, `regex-div3-dfa`, `synth-deg-wiki-iso`, `mols-references-type-3-normalized`, `synth-maj3`, `xml-c-equivalence`, `latin-schedule-1-witness`).
   - **Choco-solver exact non-isomorphic cyclic-reference graph enumeration (PRs `#373`, `#378`, `#380`)**: Both unlabeled degree-sequence realization benchmarks (`§15.4.1`) now pass **exact complete non-isomorphic enumeration** on Choco-solver with zero regressions across all 514 Choco-solver workloads — `(3,2,1,1,1,1,1)` enumerates all **2** non-isomorphic graphs in **`1.17s`** (vs `1.46s` Z3), and Wikipedia `(3,2,2,2,2,1,1,1)` enumerates all **12** non-isomorphic graphs in **`1.52s`** (**2.2× faster than Z3's `3.34s`**!).
   - **`#350` (`de-bruijn/weighted.cfr`)**: `>90s` timeout → **`1.24s`** solo (`3.37s` full workload, PR `#356`).
   - **`#351` (`de-bruijn/recursive.cfr`)**: `39.65s` (original `550f3331`) / `>90s` (regressed) → **`0.98s`** solo (**40× faster than even before the regression!!**, PR `#356`).
   - **`#352` (Choco-solver string crosswords)**: `khachbar-4.cfr` `24.03s` → **`11.17s`**, `british.cfr` `337.87s` → **`161.31s`** (faster than `166.27s` on `50058287`, PR `#355`).
   - **`#334` (Gray opt & transposed grids)**: `gray-4-optimize.cfr` `2.49s` → **`0.98s`** first optimum / **`2.12s`** all 384 optima; transposed balanced Gray `>30s` → **`1.26s`**; `abstract Row` stays **`1.18s`** (PR `#356`).
   - **Bonus PR `#356` win on LZSS**: `lzss-16-complete` Choco-solver dropped from `79.11s` (`8be8d8c`) → **`18.18s` (4.35× faster!)**.
   - **`#354` (Z3 single-seed variance)**: Closed after confirming `#318` produces the **exact same simplified 129-assertion bit-vector formula** on `megahash-4round-collision.cfr` with matching 10-seed median (`4.68s` vs `4.37s`).
2. **All three earlier syntax/perf follow-ups (`#319`, `#320`, `#321`) remain fixed (`#330`, `#332`, `#329`), plus huge full-sweep wins.**
   - **Dorm room MaxSMT (Z3)**: `dorm-source` `201.16s` → **`21.59s` (9.3×)**, `dorm-prose` `155.36s` → **`21.22s` (7.3×)**, `dorm-dummy` `184.33s` → **`32.37s` (5.7×)**.
   - **Social Golfer, MOLS, GoL, Job-Shop, Sudoku, `bv<N>`**: `golf-table-6-6-3-witness` Z3 `50.74s` → **`1.40s` (36×)**, `golf-table-9-9-3-free` Choco-solver `12.45s` → **`2.96s` (4.2×)**, `ca-gol-still-20x20` Alloy `73.15s` → **`16.55s` (4.4×)**, `jobshop-10x10` Choco-solver **`3.32s`/`3.70s`** (`1.93s`/`2.28s` Z3), 20-LOC `sudoku/sat-onehot` **`1.99s`/`1.07s`/`2.39s`**, `sudoku/symbolic-book` Z3 **`25.48s`**, `bizarre-64`/`unsigned-64` **`0.48s`–`0.49s`**, `lcg-bit31-invariance` **`0.47s`**, `popcount32-hakmem` **`1.46s`**, and 17-LOC `numberlink/pcb-small-closure` **`0.83s` Choco-solver / `1.87s` Alloy SAT / `9.67s` Z3** (`0.35s` solve).

**Minor Heuristic Tradeoffs & Remaining Ceilings on `fec0782` (Zero Open Regressions):**
Running the full 639-encoding + negative-probe sweep (`2,287` checks) on `fec0782` (`509ef71` + merged PR `#380`, plus exact `fec0782` checks) produced **`1,599` passed (up from `1,597`), ZERO unexpected failures, and ZERO open tool bugs/regressions**:
1. **Minor PR `#377` MiniSat enumeration variance**: `xml-smt-digits` Alloy (full 149-solution enumeration) shifted from `24.1s` → `48.9s` under PR `#377` (still well under timeout), while `-n 10` is faster (`4.51s` vs `6.05s`) and `xml-smt-mutation` is 3.6× faster (`13.58s` vs `49.27s`).
2. **Minor PR `#356` FRBA heuristic tradeoffs (verified solo)**: `map-coloring/europe-max-red.cfr` Choco-solver moved from `1.90s` (`8be8d8c`) → `6.33s` (`fec0782`, while `europe-min-red` stayed `1.14s` and all 4 bounds stayed `1.00s`–`1.83s`), and `gol-eden-infinite` with `abstract Row` moved from `3.81s` → `9.39s` (still far faster than `>61s` on `550f3331`, and inline `r[11]` stays `3.65s`).
3. *Other remaining ceilings (non-PR-attributed)*: `mols-arithmetic-7-normalized` Z3 (passes on `0.6.2+fec0782` in `1,385s` in review after the `#4` indexed rewrite vs. `242.55s` pre-`#4` on `50058287`), Z3 `rclosure(adj)` encoding overhead on 16-node `pcb-small-closure.cfr` (`9.32s` encode vs `0.35s` solve), `golf-5-4-5-idiomatic` Choco-solver (`20.26s` vs `2.72s` unrestricted `5-4-5.cfr`), `sudoku/killer` Z3 (`>60s`), `crc64-zero-16hex-free` (`>120s` Z3), and stock Alloy `MiniSatProver` UNSAT overhead on `pcb-small-closure-loop-unsat`.

---

## 4. Backend Capability & Profiled Bottleneck Matrix

| Dimension | Choco-solver (CP) | Z3 (SMT) | Alloy (Kodkod / SAT) |
| --- | --- | --- | --- |
| **Sweet spots** | Set-cardinality & combinatorial design (Social Golfer up to 100 players `10-10-3` in `1.68s`, `9-9-3` free in `2.96s`, unrestricted `5-4-5` in `2.72s`, restricted-subspace `5-4-5-inverse` in `1.05s`), exact non-isomorphic cyclic-reference graph enumeration (`pearls` 2 graphs in `1.17s`, `wiki` 12 graphs in `1.52s` via PRs `#373`/`#378`/`#380`), partitioned `hosted -> T *` packing (`0.63s`–`0.74s` via PR `#223`), 10×10 job-shop scheduling (`3.32s`–`3.70s` via PR `#311`), 20-LOC `one(...)` Sudoku (`1.99s` via PR `#297`), 17-LOC `inverse`/`closure`/`rclosure` PCB routing (`0.83s` via PR `#315`), 64-bit de Bruijn (`0.98s`–`1.24s`), `gray-4-optimize` (`0.98s` / all 384 in `2.12s`), LZSS 16-byte complete enumeration (`18.18s`), full 15×15 British crossword string synthesis (`161s`), Greater-Than Sudoku (`0.97s`), small/medium MaxSMT | Broadest coverage (**565/693** checked, `0` unsupported features): native `bv<N>` (`simple-hash` `0.60s`, CRC-64, CRC crackers, 64-bit proofs `0.48s–0.49s`, direct 32-bit HAKMEM `1.46s`, 31-bit LCG), unbounded ints, `real`, `double`, strings, temporal `--tl`, 10×10 job-shop (`1.93s`–`2.28s` flat & idiomatic), 20-LOC `one(...)` Sudoku (`1.07s`), symbolic Inkala Sudoku (`25.48s`), Social Golfer `Week`/`idiomatic` (`1.35s`–`1.98s`, restricted `5-4-5-inverse` `1.03s`), dorm MaxSMT (`21s–32s`), pentominoes (`2.64s`), all four Knuth order-10 transversal proofs (`182s–356s`), Pareto opt | Relational models without wide arithmetic (`MOLS(3)` refs `0.85s`–`0.89s`, 20-LOC 9×9 `sudoku/sat-onehot` `2.39s`, indexed `sudoku/book.cfr` `53.19s`, `water-pouring/seven-pours` `2.71s`, 17-LOC `pcb-small-closure` `1.87s` SAT, `xml-smt-mutation` `13.58s` via PR `#377`, `rubik/cube3-8step` `47.82s` via PR `#377`, temporal DFAs/KMP, 20×20 GoL still lifes `6.87s` / full workload `16.55s`) |
| **Profiled bottlenecks & tradeoffs (`fec0782`)** | 1. All `#334`/`#350`/`#351`/`#352` regressions fixed (PRs `#355`, `#356`); minor FRBA tradeoff on `europe-max-red` (`1.90s` → `6.33s`).<br>2. `golf-5-4-5-idiomatic` (`20.26s` vs `2.72s` unrestricted `5-4-5.cfr`).<br>3. No `bv<N>`, temporal, `real`, or `double`. | 1. `megahash-4round-collision` single-seed CDCL variance ([#354](https://github.com/gsdlab/chocosolver/issues/354), closed — identical simplified formula, `4.68s` vs `4.37s` median).<br>2. `rclosure(adj)` encoding overhead on 16-node graphs (`pcb-small-closure`: `9.32s` encode vs `0.35s` solve).<br>3. Pure Z3 `QF_BV` bit-blaster sensitivity (`if` vs branchless mask in CRC-64; serial `bv64` vs pre-folded GF(2)).<br>4. Symbolic `if-then-else` over `double` `fp.div` (`>20s` vs `0.62s` concrete) & Killer Sudoku (`>60s`). | 1. `#353` fixed via auxiliary Tseitin BVE in [PR #377](https://github.com/gsdlab/chocosolver/pull/377) (`rubik/cube3-8step` `47.82s`, `school-klee-q1-bits` `75.39s` PASS, `xml-smt-mutation` `13.58s` 3.6× faster); minor 149-sol enumeration variance on `xml-smt-digits` (`24.1s` → `48.9s`).<br>2. Integer bitwidth wraparound & Kodkod arity-2 universe limit (`524,292` atoms on `--maxint=131072`).<br>3. Kodkod CNF polarity `StackOverflowError` on deep arithmetic (`Alloy#361`, 3 blocked).<br>4. Unoptimized built-in MiniSat unless bundled `-O3` libs are placed beside `clafersg.jar` (PR `#279`).<br>5. No `bv<N>`, `<< minimize/maximize >>`, `real`, `double`, or `string`. |

> **Note on `ExpressionEncoder.distinct()` profiling**: Code inspection of
> `z3/.../ExpressionEncoder.java:376` revealed that `distinct()` iterates over the
> already-augmented `out` list rather than `compacted.terms()`. Empirically testing a
> flat-depth rewrite reduced `mols-ref-type-13-witness` (`31.1s` → `19.0s`), but
> regressed `latin-integers-8` (`1.63s` → `7.93s`) due to Z3 SAT literal-polarity/sharing
> sensitivity; we therefore deliberately did **not** patch `distinct()` without a broader
> benchmark guard.

---

## 5. Tool Bugs Found & Fixed + Book/Source Discrepancies Uncovered

### A. Confirmed Upstream Tool Fixes & New Issues Driven by This Study

| PR / Issue | Target | Status | Root Cause & Verified Impact |
| --- | --- | --- | --- |
| [PR #172](https://github.com/gsdlab/chocosolver/pull/172) | Alloy frontend | **Merged (`0.7.0`)** | Fixed Alloy numeric group-cardinality bitwidth wraparound that could admit invalid instances. |
| [PR #176](https://github.com/gsdlab/chocosolver/pull/176) | Choco-solver backend | **Merged (`0.7.0`)** | Fixed remainder (`%`) definedness leaking from absent contexts; `keypad-compact-not-divisible-by-eleven` passes Choco-solver in **`0.501s`**. |
| [PR #177](https://github.com/gsdlab/chocosolver/pull/177) | Z3 symmetry | **Merged (`0.7.0`)** | 4-tier global lex vector keeping Z3 primitive symmetry breaking active under >16 incoming references (`lzss-15/16` printed witnesses pass Z3 in `10.9`–`18.8s`). |
| [PR #178](https://github.com/gsdlab/chocosolver/pull/178) | Z3 optimization | **Merged (`0.7.0`)** | Unwraps singleton constants in `ExpressionEncoder.scalar()` and extends `ParetoSearch.linear()` for constant factors/divisors (`verif-add-overflow-mul` passes Z3 in **`4.16s`**). |
| [PR #180](https://github.com/gsdlab/chocosolver/pull/180) | Choco-solver IR | **Merged (`0.7.0`)** | Fixed soundness bug in `DuplicateConstraints.removeDuplicates` adding converse `b < a` instead of `a < b` (`queens-fundamental-12` passes Choco-solver with exact 12 solutions in **`4.52s`**). |
| [PR #181](https://github.com/gsdlab/chocosolver/pull/181) | Z3 temporal | **Merged (`0.7.0`)** | Added sound first-appearance sibling-slot ordering to `TemporalEncoding` (`crc16-abstract-lane -n 2`: `>60s` → **`3.50s`**, now **`1.53s`** with `bv16`). |
| [PR #220](https://github.com/gsdlab/chocosolver/pull/220), [#221](https://github.com/gsdlab/chocosolver/pull/221), [#222](https://github.com/gsdlab/chocosolver/pull/222), [#223](https://github.com/gsdlab/chocosolver/pull/223) | Z3 / Alloy / Choco-solver perf | **Merged (`0.7.0`)** | Implemented Tier-2 roadmap optimizations (`#191`–`#194`): `jobshop-10x10-idiomatic` `9.99s` → **`2.35s`**, `vm-packing/backup` `hosted*` Choco-solver `>60s` → **`0.64s`–`0.74s`**, `golf-5-4-5-idiomatic` Z3 `>60s` → **`1.40s`**. |
| [PR #224](https://github.com/gsdlab/chocosolver/pull/224)/[#274](https://github.com/gsdlab/chocosolver/pull/274), [#225](https://github.com/gsdlab/chocosolver/pull/225), [#230](https://github.com/gsdlab/chocosolver/pull/230) | Language (`bv<N>`, `T[N]`/`<N,T>`, `sum where`) | **Merged (`0.7.0`)** | Implemented all three Tier-4 language additions (`#196`–`#198`), eliminating **`-310,438` LOC (-67.6%)** across `SatSmtByExample`. |
| [PR #293](https://github.com/gsdlab/chocosolver/pull/293), [#296](https://github.com/gsdlab/chocosolver/pull/296), [#297](https://github.com/gsdlab/chocosolver/pull/297), [#305](https://github.com/gsdlab/chocosolver/pull/305)–[#311](https://github.com/gsdlab/chocosolver/pull/311), [#315](https://github.com/gsdlab/chocosolver/pull/315), [#277](https://github.com/gsdlab/chocosolver/pull/277) | Frontend / Choco-solver / Z3 / Alloy | **Merged (`0.7.0`)** | Resolved `#292`, `#294`, `#295`, `#298`–`#304` + added `inverse`/`closure`/`rclosure` (`#315`): `jobshop-10x10` Choco-solver `>30s` → **`3.33s`–`3.86s`**, `sudoku/sat-onehot` `one(...)` 20 LOC (**`1.96s`/`1.06s`/`2.49s`**), `popcount32-hakmem` `6.87s` → **`1.55s`**, `lcg-bit31-invariance` `>60s` → **`0.50s`**, `golf-5-4-5` Z3 `26.1s` → **`2.01s`**, `pcb-small-closure` 17 LOC (`0.87s` Choco-solver / `1.03s` Alloy). |
| [PR #329](https://github.com/gsdlab/chocosolver/pull/329), [#330](https://github.com/gsdlab/chocosolver/pull/330), [#332](https://github.com/gsdlab/chocosolver/pull/332) | Frontend / Z3 / Choco-solver | **Merged (`0.7.0`)** | Resolved `#319` (`golf-5-4-5` `i + 1` Z3 `49.78s` → **`1.71s`**), `#320` (`gray-4` `abstract Row` Choco-solver `>60s` → **`1.17s`**, `eden` `abstract Row` → **`3.81s`**), and `#321` (`crc-cracker` natural RHS `(if ...) ^ (if ...)` `0.78s`–`1.99s`). |
| [PR #355](https://github.com/gsdlab/chocosolver/pull/355), [#356](https://github.com/gsdlab/chocosolver/pull/356) | Choco-solver (`#334`, `#350`–`#352`) | **Merged (`0.7.0`)** | Fixed `#350` (`de-bruijn/weighted` `>90s` → **`1.24s`**), `#351` (`de-bruijn/recursive` `39.65s`/`>90s` → **`0.98s`**, **40× faster**), `#352` (`khachbar-4` `24.0s` → **`11.17s`**, `british` `337.9s` → **`161.3s`**), `#334` (`gray-4-optimize` → **`0.99s`** / all 384 in **`2.12s`**, transposed `1.26s`), plus bonus `lzss-16-complete` **`79.1s` → `18.18s` (4.35×)**. |
| [PR #373](https://github.com/gsdlab/chocosolver/pull/373), [#378](https://github.com/gsdlab/chocosolver/pull/378), [#380](https://github.com/gsdlab/chocosolver/pull/380) | Choco-solver symmetry | **Merged (`0.7.0`)** | Exact symmetry breaking for symmetric/cyclic and residual non-cyclic references in Choco-solver: enables exact complete non-isomorphic graph enumeration on `synth-deg-pearls-iso` (2 graphs in **`1.17s`**) and `synth-deg-wiki-iso` (12 graphs in **`1.52s`**, 2.2× faster than Z3) with zero regressions across all 514 Choco-solver workloads. |
| [PR #377](https://github.com/gsdlab/chocosolver/pull/377) (fixes [#353](https://github.com/gsdlab/chocosolver/issues/353)) | Alloy (MiniSat BVE) | **Merged (`0.7.0`)** | Adds auxiliary-only Tseitin variable elimination before Alloy's plain JNI `Minisat::Solver`: fixes `#353` (`rubik/cube3-8step` `>112s` → **`47.82s` PASS**), flips `school-klee-q1-bits` to **`75.39s` PASS**, speeds up `xml-smt-mutation` 3.6× (`49.3s` → **`13.58s`**) and `water-pouring/seven-pours` (`3.91s` → **`2.71s`**), plus 1.9×–2.0× gains across 6 other Alloy workloads. |
| [#354](https://github.com/gsdlab/chocosolver/issues/354) | Z3 (CDCL variance) | **Closed (variance)** | `megahash-4round-collision.cfr` `2.74s` → `8.00s` on `seed=0` triaged as single-seed CDCL variance on an identical simplified 129-assertion formula (`4.68s` vs `4.37s` 10-seed median). |

### B. Book & Source Discrepancies Exposed by Independent Validation

Preserving both source-faithful and corrected profiles surfaced **14 concrete bugs or
subtleties** in the book's prose and upstream source scripts:

1. **§3.7 (`modinv.smt`)**: Using an even test constant (`0x1236 = 2 * 3 * 777`) loses
   bit 15; `modinv.smt` then masks bit 15 (`(m & 0x8000) == 0`), yielding `0x2AAB`
   (`3 * 0x2AAB = 0x8001 != 1 mod 2^16`) instead of the true modular inverse `0xAAAB`.
2. **§4.1–§4.12 (`Proofs`)**: Four distinct bugs/subtleties—`XOR_SAT` prose sign typo
   `(x & y)*2 - (x + y)` in `proofs/XOR_SAT/main_EN.tex` (§4.2), `Dietz_EN.tex` signed
   `int` `userfun` producing Aha! arithmetic `>>s` while the Z3 proof silently switches to
   unsigned `bvlshr` (§4.3), `xor_swap_Z3_check.py` checking only the weak invariant
   `init_X ^ init_Y != X ^ Y` that even a no-op passes (§4.4), and `nozerobytes.smt`
   omitting the soundness converse `!HasZeroByte => out == 0` (§4.12). *(Note: §4.6
   `simplify.py` explicitly declares `Int` and is correct over integers; our real-domain
   companion merely illustrates why the prose rewrite `x < 6 || x > 7` → `x != 6 && x != 7`
   requires integer `x`, failing for `6 < x < 7`.)*
3. **§4.14 (`Floor/Ceiling`)**: `floor_ceiling_3.py` and `floor_ceiling_4.py` guard
   16-bit Z3 `BitVec`s with signed `< 0x8000` (`bvslt` against `-32768`), which is
   vacuously `UNSAT`—causing `floor_ceiling_3.py` to falsely "prove" the invalid
   inequality `d. floor(x) <= n iff x <= n` (counterexample `x = 0.5, n = 0`)—alongside
   modular Q8.8 / signed-division quirks in `floor_ceiling_1.py`–`2.py`.
4. **§6.1 (`KLEE` div-3 regex)**: `1.c.part`'s `^(1(01*0)*1)*$` rejects even multiples of
   3 (refuting `main.tex`'s prose claim that even numbers cannot be divided by 3); full
   `(0|(1(01*0)*1))*` accepts all 85 positive 9-bit even multiples.
5. **§7.2 (`gray_MaxSAT.py`)**: Putting `EQ(ch, XOR)` inside a soft clause without
   binding `ch` in hard clauses makes 0 penalty trivially achievable for any Gray code,
   and total transitions across columns are invariant ($2^n$) for every cyclic Gray code;
   minimax (`<< minimize maxChanges >>`) is required to balance per-bit transitions.
6. **§8.1 (`Sudoku` variants)**: `sudoku_array.smt` (§8.1.2) has a `#x84=9` typo
   (comment specifies col 5 `#x85`), yielding 4 non-Inkala solutions (Boolector and
   Bitwuzla even print different grids in `main_EN.tex`); `sudoku_GT.py` (§8.1.3)
   duplicates `(4,0)<(5,0)` and reverses Box (2,3)'s `^` arrow (`cells[3][6]>cells[4][6]`
   instead of `<`), leaving it underconstrained with 69 solutions (fixing that single
   sign yields a unique solution and shows the printed grid violates `puzzle.png`).
7. **§8.18 (`missing_operators` / `missing_MK85.py`)**: `missing_Z3.py` reuses operator
   variables in 820 of 1,430 Catalan trees (causing the false prose claim that target
   `5432` has no solutions, when 4 exist); `missing_MK85.py` never resets `global n` or
   its solver across trees, and its `BIT_WIDTH=8` arithmetic permits 8-bit wraparound
   (shown on synthetic contrast target `52`, where `-204 ≡ 52 mod 256`; the script's
   default `CONST=13` does not wrap on tree #1).
8. **§13.3 (`CRC_cracker.py`)**: Lines 123 & 136–140 fail to tie `initOnes`/`xorOut`/
   `reflectOut` across samples, producing 8 spurious p. 363 CRC-16 solutions (tied model
   yields the unique `0xA001`).
9. **§15.2.5 (`synth/pgm/load/main.tex` p. 432)**: The printed 8-step alphabetic
   (`a..z, A..Z`) `CONST=0x0` and 7-step `0x12345678` sequences overfit `load_const.py`'s
   30 random chains and fail on 93.75% (`15/16`) of $2^{32}$ inputs (the 8-step `0x0`
   sequence returns `0x40404040` on `EAX=0`); no alphabetic `{AND, XOR, SUB}` sequence of
   any length can be universal because bit 6 is 1 in every ASCII letter; Clafer's
   sound known-bit abstract-domain model also rejects the printed 8-step sequence as UNSAT
   (note: the model's `SUB` transfer rule is sound rather than complete, so general
   impossibility rests on the bit-6 invariant above).
10. **§15.3.1 (`DFA/1.py`)**: The `001`-substring DFA script trains only on `bin(i)[2:]`
    for `i in range(256)` (omitting all leading-zero strings of length ≥ 2, including
    `"001"`), so its constraints permit a 4-state DFA that falsely accepts `"01"` (even
    though the specific diagram `1.png` Z3 selected happens to reject `"01"`).
11. **§16.4.1 / §16.6.2 (`div_by_mult*.s.smt`)**: 64-bit shift-by-64 (`#x40`) truncation
    bug in the exported SMT scripts (`div_by_mult10_unsigned.s.smt` and
    `div_by_mult1234_unsigned.s.smt`), evaluating identically to `0` and making their
    `forall` assertions trivially `UNSAT` (the full 64-bit Euclidean proofs live in
    `div-mult-{10,17,1234}-equiv.cfr`, while `div-mult-10-source-smt-bug.cfr` simply
    hardcodes the truncated `q_trunc = 0` at `x = 10` to witness `10 / 10 != 0`).
12. **§18.6 (`LZSS`)**: The formatted C-string witness in `LZSS_EN.tex` differs in its
    final byte from KLEE's raw compressed witness (`\xf5` vs. `\xf4`), decompressing to
    24 bytes instead of 23 and overflowing `plain[23]`.
13. **§19.2 (`crypto/1.c` megahash, p. 519)**: 4-round GF(2) rank is only 87/128, so the
    hardcoded target digest has **no preimage (`UNSAT`)**, while every reachable digest
    has $2^{41}$ collisions.
14. **§21.2 (`1D_CA.py`) & §22.5.1 (`dependency.py`)**: `1D_CA.py` reverses rule bits
    (`rules = rules[::-1]`, running Wolfram 118 for `RULE=110` and 120 for `RULE=30`);
    `dependency.py`'s `999` ("not installed") sentinel spuriously satisfies every `>=`
    constraint including `libA >= 6` (masked in the default run only because
    `programA == 1` pins `libA == 2`, but triggered whenever `programA` is optional or
    omitted).

---

## 6. Prioritized Clafer UX, Compiler, Library & Language Roadmap — Status Update

**9 of the 11 upstream compiler/language issues (`#189`–`#194`, `#196`–`#198`) generated
from this study have now been implemented and merged on `gsdlab/chocosolver:release-0-6-2`**
(plus `#195` closed/incubated here in `lib/`), along with all 11 follow-ups (`#292`,
`#294`, `#295`, `#298`–`#304`, `#319`–`#321`), all 5 regression tickets (`#334`,
`#350`–`#354`), and Choco-solver cyclic-reference symmetry breaking (`#373`/`#378`/`#380`),
leaving only 2 optional UX warnings (`#187`–`#188`) open:

### Tier 1 — Compiler/LSP Diagnostics & UX
1. **Precedence warning for unparenthesized `<=>` mixed with `&&` / `||`** ([chocosolver#187](https://github.com/gsdlab/chocosolver/issues/187)) — **Open**.
   Still worth adding to `frontend/.../Warnings.java` and LSP to catch `[ a <=> b && c <=> d ]` traps.
2. **Warning for constraints indented directly under a childless optional `?` leaf** ([chocosolver#188](https://github.com/gsdlab/chocosolver/issues/188)) — **Open**.
   Catches silent vacuous constraints under `0..1` leaves that don't reference `this`/`dref`.
3. **Clearer `double` vs `decimal` literal diagnostic** ([chocosolver#189](https://github.com/gsdlab/chocosolver/issues/189)) — **Implemented & Merged in [PR #214](https://github.com/gsdlab/chocosolver/pull/214)**.
4. **Visible Z3 optimization timeout reporting & CLI consistency** ([chocosolver#190](https://github.com/gsdlab/chocosolver/issues/190)) — **Implemented & Merged in [PR #219](https://github.com/gsdlab/chocosolver/pull/219)**.

### Tier 2 — Compiler & Backend Lowering Optimizations
1. **Constant-reference & symmetric-pair pruning in Z3 `ExpressionEncoder.bind()`** ([chocosolver#191](https://github.com/gsdlab/chocosolver/issues/191)) — **Implemented & Merged in [PR #220](https://github.com/gsdlab/chocosolver/pull/220)** (`jobshop-10x10-idiomatic` `9.99s` → **`2.35s`**, encode `9.10s` → **`0.95s`**).
2. **Alloy shared-abstract temporal/static atom partitioning & symmetry breaking** ([chocosolver#192](https://github.com/gsdlab/chocosolver/issues/192)) — **Implemented & Merged in [PR #221](https://github.com/gsdlab/chocosolver/pull/221)** (plus `-O3` MiniSat auto-discovery in [PR #279](https://github.com/gsdlab/chocosolver/pull/279)).
3. **Choco-solver `AstCompiler.concatRefs()` optimization for partitioned `hosted -> T *` sets** ([chocosolver#193](https://github.com/gsdlab/chocosolver/issues/193)) — **Implemented & Merged in [PR #223](https://github.com/gsdlab/chocosolver/pull/223)** (`vm-packing/hosted` & `backup/hosted` Choco-solver `>60s` → **`0.64s`–`0.74s`**!).
4. **Z3 specialized SAT/PB lowering for `#(A ** B) <= k`** ([chocosolver#194](https://github.com/gsdlab/chocosolver/issues/194)) — **Implemented & Merged in [PR #222](https://github.com/gsdlab/chocosolver/pull/222) + [PR #277](https://github.com/gsdlab/chocosolver/pull/277) + [PR #330](https://github.com/gsdlab/chocosolver/pull/330)** (`golf-5-4-5-idiomatic` `1.58s`, `golf-5-4-5` `2.04s` / `1.71s` with `i + 1`).
5. **Follow-up backend & language items merged in `fec0782` (Zero Open Regressions)**:
   - **Merged**: Z3 nested definedness ([PR #296](https://github.com/gsdlab/chocosolver/pull/296)), Choco-solver linear `one(...)` ([PR #297](https://github.com/gsdlab/chocosolver/pull/297)), Choco-solver disjunctive scheduling ([PR #311](https://github.com/gsdlab/chocosolver/pull/311)), Choco-solver singleton-owner grids & FRBA search ([PR #310](https://github.com/gsdlab/chocosolver/pull/310) + [PR #332](https://github.com/gsdlab/chocosolver/pull/332) + [PR #356](https://github.com/gsdlab/chocosolver/pull/356)), Choco-solver singleton string comparisons ([PR #355](https://github.com/gsdlab/chocosolver/pull/355)), Choco-solver cyclic/non-cyclic reference symmetry breaking ([PR #373](https://github.com/gsdlab/chocosolver/pull/373) + [PR #378](https://github.com/gsdlab/chocosolver/pull/378) + [PR #380](https://github.com/gsdlab/chocosolver/pull/380)), Alloy auxiliary Tseitin BVE ([PR #377](https://github.com/gsdlab/chocosolver/pull/377), fixing `#353`), contextual `bv<N>` coercion ([PR #293](https://github.com/gsdlab/chocosolver/pull/293) + [PR #329](https://github.com/gsdlab/chocosolver/pull/329)), unparenthesized conditional operands ([PR #305](https://github.com/gsdlab/chocosolver/pull/305)), reserved-name diagnostics ([PR #306](https://github.com/gsdlab/chocosolver/pull/306)), compile-time index folds ([PR #308](https://github.com/gsdlab/chocosolver/pull/308)), typed aggregates & `count` ([PR #309](https://github.com/gsdlab/chocosolver/pull/309)), relational `inverse`/`closure`/`rclosure` ([PR #315](https://github.com/gsdlab/chocosolver/pull/315)), and navigation optimization ([PR #318](https://github.com/gsdlab/chocosolver/pull/318)).
   - **Closed / Remaining Non-Blocking Tuning Opportunities**: [#354](https://github.com/gsdlab/chocosolver/issues/354) closed as single-seed Z3 CDCL variance (`megahash-4round-collision` identical simplified formula, `4.68s` vs `4.37s` median); remaining minor tuning opportunities are Z3 `rclosure` encoding caching (`pcb-small-closure` `9.32s` encode / `0.35s` solve), Choco-solver `golf-5-4-5-idiomatic` (`20.26s`), and the minor heuristic tradeoffs on `europe-max-red` Choco-solver (`6.33s`) and `xml-smt-digits` Alloy 149-sol enum (`48.9s`).

### Tier 3 — Reusable Library Modules (`--import`)
- Incubated directly inside this case study under [`lib/`](lib/README.md)
  ([chocosolver#195](https://github.com/gsdlab/chocosolver/issues/195) closed/deferred):
  now upgraded with parameterized `0.7.0` templates (`Word<N>`, `RippleAdder<N>`,
  `Grid<R, C, T>`, `DominoGrid<R, C>`) alongside `HalfAdder`, `FullAdder`, `Mux2`,
  `UndirectedVertex`, `MatchedNode`, `BinaryDfaState`, `Byte`, and `NibbleByte`,
  imported across **23 `.cfr` files in 8 topic directories**.

### Tier 4 — Evidence-Backed Language Additions (All 3 Merged in `0.7.0`!)
1. **Fixed-width bitvectors (`bv<N>`) with native Z3 `BitVec` lowering** ([chocosolver#196](https://github.com/gsdlab/chocosolver/issues/196)) — **Implemented & Merged in [PR #224](https://github.com/gsdlab/chocosolver/pull/224) + [PR #274](https://github.com/gsdlab/chocosolver/pull/274)** (`47` encodings migrated in `ClaferCaseStudies#3`). Future option: bit-blasted Choco-solver/Alloy lowering if cross-backend `bv<N>` portability is desired.
2. **Indexed finite sequences (`T[N]`, `T[R][C]`, slices, static `for`/`if`) & parameterized abstractions (`<N, T>`)** ([chocosolver#197](https://github.com/gsdlab/chocosolver/issues/197)) — **Implemented & Merged in [PR #225](https://github.com/gsdlab/chocosolver/pull/225)** (adopted across `lib/`, `sudoku/`, `tiling/`, `cellular-automata/`, `social-golfer/`, `latin-squares/`, `orthogonal-latin/`, `knuth-mates/`, `queens/`, `base64-decoder/`, `gray-code/` in `ClaferCaseStudies#4`, 100% 3-backend portable).
3. **Filtered comprehension aggregates (`sum v : VM where v.host = this | v.ram`)** ([chocosolver#198](https://github.com/gsdlab/chocosolver/issues/198)) — **Implemented & Merged in [PR #230](https://github.com/gsdlab/chocosolver/pull/230)** (adopted in `vm-packing/`, `backup/`, and `social-golfer/5-4-5-inverse.cfr`, 3-backend portable).

---

## 7. Curated 25-Model Idiomatic Showcase (Reader's Guide)

The full 28-chapter study (`693` encodings, `1,129` `.cfr` files totaling `148,643` lines,
shared `lib/` modules, independent oracles, generators, and 230 unit tests) lives here in
**`gsdlab/ClaferCaseStudies/PlainClafer/SatSmtByExample`**.

For readers who want a compact tour of Clafer `0.7.0`'s modeling idioms without wading
through large data tables, these **25 compact models** (most `<50` code LOC, and most
solving in `<2s`, though a few are emitted in compact form by topic `generate.py` helpers
or take several seconds on some backends) highlight the breadth of the language—feature models,
OO classes, parameterized grids, relational matching, filtered comprehensions, native
bitvectors, multi-objective Pareto optimization, exact reals/doubles, formal verification,
and temporal lassos:

| # | Showcase Model | SSBE § | Code LOC | Clafer Idiom Highlighted | Backends |
| --- | --- | --- | ---: | --- | --- |
| 1 | `school-equations/linear-real.cfr` | §2.2.1 | 6 | Exact `real` linear equations | Z3 |
| 2 | `lib/bits.cfr` + `two-bit-adder/modular-gates.cfr` | §2.3.2 | 12 (+lib) | `--import` parameterized `Word<2>` & `FullAdder` | Choco-solver, Z3, Alloy |
| 3 | `menu/book.cfr` | §3.2 | 13 | Bounded integer linear combinations (XKCD 287) | Choco-solver, Z3 |
| 4 | `subset-sum/selection.cfr` | §3.5 | 14 | Optional feature subset + `sum` aggregate | Choco-solver, Z3, Alloy |
| 5 | `reciprocals/property.cfr` | §3.6 | 1 (+base) | Exact rational property proof (`real`) | Z3 |
| 6 | `floor-ceiling/rounded.cfr` + `additivity.cfr` | §4.14 | 12 | Exact `real` + `integer` rounding relation | Z3 |
| 7 | `verification/int-overflow/mean-dietz-equiv-floor.cfr` & `popcount32-hakmem-equiv.cfr` | §§5.1–2 | 10 / 7 | Native `bv32`/`sext`/`urem 63` full-domain proofs | Z3 |
| 8 | `regular-expressions/date-either-optdash.cfr` | §6.2 | 30 | Feature-grammar finite language modeling | Choco-solver, Z3, Alloy |
| 9 | `gray-code/gray-4-balanced-temporal.cfr` | §7.1 | 41 | 16-state `--tl 16` temporal lasso FSM with indexed `b[4]`/`c[4]` | Z3, Alloy |
| 10 | `sudoku/sat-onehot.cfr` & `sudoku/grid.cfr` + `book.cfr` | §8.1.1 | 20 (+lib) / 34 | `Grid<9, 9, Cell>` + linear `one(...)` vs. indexed `r[9]`/`c[9]` | Choco-solver, Z3, Alloy |
| 11 | `numberlink/pcb-small-closure.cfr` & `zebra/cbmc-houses.cfr` | §§8.2, 8.8.2 | 17 / 56 | Relational `inverse`/`closure`/`rclosure` loop-free PCB & OO `House` | Choco-solver, Z3, Alloy |
| 12 | `queens/fundamental-12.cfr` | §8.4 | 62 | Indexed `q[8]` + declarative $D_4$ symmetry breaking (exact 12 orbits) | Choco-solver, Z3, Alloy |
| 13 | `weighing/four.cfr` | §8.9 | 2 (+base) | Disjoint pan references (Bachet's 4 weights) | Choco-solver, Z3, Alloy |
| 14 | `alphametics/nonzero-leading.cfr` | §8.10 | 1 (+base) | Cryptarithmetic with distinct digit references | Choco-solver, Z3, Alloy |
| 15 | `run-limited/book.cfr` | §8.11 | 20 | Successor chain of optional presence features | Choco-solver, Z3, Alloy |
| 16 | `multiple-choice/presence.cfr` | §8.13 | 13 | Self-referential logic via `one`/`no` quantifiers | Choco-solver, Z3, Alloy |
| 17 | `water-pouring/temporal.cfr` | §8.21 | 22 | `abstract final` + `let` + `initially (sometime ...)` | Z3 |
| 18 | `committees/book.cfr` | §9.2 | 18 | Relational scheduling with disjoint membership | Choco-solver, Z3, Alloy |
| 19 | `register-allocation/allocation.cfr` + `optimize.cfr` | §9.4 | 116 | Presence-gated registers + `#live.dref.reg.dref = #live` + `<< minimize >>` | Choco-solver, Z3 |
| 20 | `vm-packing/minimum-servers.cfr` & `hosted-minimum-servers.cfr` | §10.3 | 59 / 55 | Filtered comprehension `sum ... where` & fast `hosted*` on both backends | Choco-solver, Z3 |
| 21 | `social-golfer/2-2-3.cfr` & `5-4-5-inverse.cfr` | Ch. 11 | 29 / 13 | Parameterized `Week<NumGroups, Size>` vs. `#308` `sum` + `#309` `count` (restricted anchor subspace) | Choco-solver, Z3 |
| 22 | `strtodx/conversion-double.cfr` | §18.7 | 26 | Constant IEEE 754 binary64 `double` arithmetic spot-checks (see `conversion.cfr` for the parser model) | Z3 |
| 23 | `crypto/simple-hash/simple-hash.cfr` + `hash-preimage-all16.cfr` | §19.2.7 | 9 | Native `bv64` cryptanalysis (all 16 preimages in `0.62s`) | Z3 |
| 24 | `cellular-automata/gol-still-20x20-sl2.cfr` & `package-manager/fm-base.cfr` | §§21–22 | 15 / 24 | Clamped 2D `c[20][20]` slices & sentinel-free optional feature models | Choco-solver, Z3, Alloy |
| 25 | `tiling/domino-4x4-matching.cfr` & `job-shop/idiomatic-3x3-opt.cfr` | §§22.7–8 | 1 (+lib) / 33 | 1-line `DominoGrid<4, 4>` reciprocal matching & OO scheduling (`<< minimize >>`) | Choco-solver, Z3 (Alloy for domino) |
