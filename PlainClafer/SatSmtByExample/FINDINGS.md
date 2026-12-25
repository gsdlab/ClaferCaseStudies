# SAT/SMT by Example in Clafer — Study Findings, 3-Way Evaluation & Roadmap

This report synthesizes what we learned from auditing and modeling Dennis Yurichev's
*SAT/SMT by Example* (April 21, 2026 edition, 28 chapters, 636 pages) in **Clafer**
using the Java toolchain (`claferc` / `clafersg`) across all three backends (**Choco**,
**Z3**, and **Alloy**) through **Clafer `0.6.2`** (`release-0-6-2`, including merged PRs
`#172`–`#181`).

It separates **expressibility**, **solving success**, **compilation/encoding cost**, and
**backend portability**, documents the **6 upstream tool bugs/bottlenecks** and **14
book/source discrepancies** discovered along the way, and proposes a **tiered roadmap**
for Clafer UX, compiler optimizations, standard libraries, and evidence-backed language
additions.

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

| Encoding Manifest Metric (`encodings.json`, 692 encodings) | Count | Notes |
| --- | ---: | --- |
| `checked` | **638** | Verified on Clafer `0.6.2` / `0.6.2-dev` (`release-0-6-2`) against independent oracles (`0` legacy `0.6.1` baselines remaining) |
| `inconclusive` | **54** | Compile cleanly; exceed solver time/search limits even under high-resource `300s–900s` WSL runs (large Ch. 11/12 Latin/Golfer searches, 32-input integer sorting proofs, 10×10 PCB MaxSAT, and free 16-hex CRC-64) |
| `blocked-implementation` | **0** | All 6 tool bugs discovered during the study are merged in Clafer `0.6.2` (`verif-add-overflow-mul` passes Z3 in `4.16s`, `queens-fundamental-12` passes Choco in `4.52s`) |

**Artifact footprint**: `1,127` `.cfr` files (including 3 shared library modules under
[`lib/`](lib/README.md)), `179` `.py` files across `89` topic directories, plus
**230/230** passing unit tests (strict JSON decoders, negative/mutation rejection,
independent oracles, generator parity, library integrity, and schema invariants).

### Expressibility vs. Solving vs. Backend Portability (692 Registered Encodings)

Keeping expressibility, solving success, and backend portability distinct prevents
conflating language expressiveness with solver-theory limits:

| Backend | Checked & Passed | Resource-Limited | Unsupported (Feature) | Blocked (Bug) | Not Run / Inconclusive |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Z3** | **562** | 127 | **0** | **0** | 3\* |
| **Choco** | **529** | 83 | 77 (temporal, `real`, `double`, large/unbounded int) | **0** | 3\* |
| **Alloy** | **276** | 275 | 129 (optimization, `real`, `double`, strings, large int) | 3 (`Alloy#361`) | 9 |

\*Includes `sudoku-symbolic` (`not-run`) plus two Alloy-only decision companions (`maxsat-gcd-alloy`, `maxsat-lcm-alloy`) whose full optimization counterparts (`maxsat-gcd-14-8`, `maxsat-gcd-300`, `maxsat-lcm-4-6`) are checked on both Z3 and Choco. Z3 supports **100%** of the Clafer features used across all 692 encodings (`0` feature gaps).

### High-Resource `0.6.2` Follow-Up (Removing Artificial Harness Caps)

Re-running blocked, `UNKNOWN: canceled`, OOM/stack-overflow, and `inconclusive` encodings
on **Clafer `0.6.2`** (`50058287`) with WSL resources (`AMD Ryzen 9 9950X3D2`, `-Xmx4g`–`14g`,
`-Xss32m`–`64m`, `300s`–`900s` timeouts, and `--timeout` forwarded to `clafersg` for Z3)
produced three concrete takeaways:

1. **Forwarding `--timeout` to Z3 eliminated the hidden 10s optimization cutoff**:
   `test-suite-source-lines` (`24.80s`), `test-suite-source-lines-hierarchy` (`22.73s`),
   `dorm-prose` (`155.36s`), `dorm-dummy` (`184.33s`), and `dorm-source` (`201.16s`) all
   **passed** on Z3 once `--timeout` overrode Z3's 10s default ([#190](https://github.com/gsdlab/chocosolver/issues/190)).
2. **Raising the deadline from 60s to 300s–600s flipped 10 `inconclusive` encodings to `checked`**:
   - **All four Knuth order-10 transversal exact-cover proofs** passed on Z3:
     `transversal-mates-a` (`182.86s`), `b` UNSAT (`196.25s`), `c` (`356.19s`), and `d` UNSAT (`181.91s`).
   - Full 15×15 **`crossword-british`** free string synthesis passed on Choco (`166.27s`).
   - Free order-7 MOLS synthesis **`mols-arithmetic-7-normalized`** passed on Z3 (`242.55s`).
   - **`lzss-table-14-minimum`** passed on Choco (`72.98s`), and order-7/9/10
     **`mols-references-{7,9,10}-witness`** passed on both Choco (`6.0`–`6.4s`) and Z3 (`8.1`–`23.1s`).
3. **Higher heap/stack separated JVM crashes from solver-algorithmic limits**:
   `-Xss64m` eliminated frontend desugaring `StackOverflowError` on `test-suite-*-hierarchy`,
   and `-Xmx12g`/`14g -Xss64m` eliminated every `OutOfMemoryError` and `StackOverflowError`
   on Alloy (`menu-cents`, `workshop-exact`, `keypad-*`, `consecutive-set-1050`,
   `sorting-bounded-32`, `strtodx-*`, `recurrence-*`)—all ran cleanly until hitting the
   `300s` Kodkod bit-blasting search timeout. Meanwhile `crc64-zero-16hex-free` still timed
   out at `900s` (vs. `510s` native CBMC+Z3), and order-8+ free MOLS / Tarry-UNSAT / open
   Social Golfer cases remained `>600s`.

**Bottom line**: Clafer expressed **100% of eligible textbook problems across all 28
chapters**—configuration, scheduling, graph optimization, exact cover, combinatorial
design, regex/DFA synthesis, program synthesis, symbolic execution, IEEE 754 / exact
rational verification, cellular automata, and cryptanalysis—without adding a single new
language keyword. Unresolved cases are almost exclusively **solver-scale or theory
boundaries** (e.g., Tarry's 36-officers UNSAT proof, order-10 transversal exact cover,
or open Social Golfer parameters where Kissat timed out at 24h), not expressibility gaps.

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
2. **Reciprocal references turn combinatorial structures into one-line invariants.**
   - *4×4 Domino Tiling* (`tiling/domino-4x4-matching.cfr`, **35 LOC**): Instead of 24
     placement variables and 68 pairwise SAT exclusion clauses (`domino-4x4.cfr`, 93 LOC),
     a domino tiling is simply `abstract Cell { partner -> Cell; [ partner.partner = this ] }`
     with neighbor restriction—enumerating all 36 tilings in `0.53s` (Choco) / `0.63s` (Z3).
   - *Stable Marriage* (`stable-marriage/references.cfr`): `[ wife.husband = this ]` and
     `[ husband.wife = this ]` encode a perfect bipartite matching in two lines.
3. **Local context scoping eliminates quantifiers and boilerplate.**
   - *Zebra Puzzle* (`zebra/cbmc-houses.cfr`, **56 LOC**): Every same-house clue is a
     zero-quantifier equivalence inside `abstract House` (`[ nation.Englishman <=> color.Red ]`),
     solving in `0.59s`–`1.25s` across all three backends.
   - *Register Allocation* (`register-allocation/allocation.cfr`): `[ #live.dref.reg.dref = #live ]`
     inside `abstract LivePoint` captures graph coloring over simultaneous live variables
     without writing pairwise `v_i.reg != v_j.reg` interference edges.
4. **References with children model relational tables cleanly.**
   - *Sudoku* (`sudoku/symbolic-grid.cfr`, **16 LOC**): `cell -> integer 9` with nested
     `digit -> integer` makes column indices distinct per row via set-reference semantics.
5. **Declarative temporal lassos (`--tl`, `-->`, `initially`, `let`) replace manual step unrolling.**
   - *Water Pouring* (`water-pouring/temporal.cfr`, **22 LOC**), *Balanced Gray Code*
     (`gray-4-balanced-temporal.cfr`, `--tl 16`), *KMP / Boyer-Moore / Kernighan / Binary Search*
     verification, *3×3×3 Rubik's Cube* (`rubik/cube3-temporal.cfr`), and *CRC-16 LFSR*
     (`crc-cracker-16-temporal.cfr`) all express state machines concisely without unrolling
     `s0..sN` copies by hand.
6. **Multi-theory Z3 support (`real`, `double`, unbounded `integer`, `string`, Pareto `<< minimize >>`)**
   handled exact rational floor/ceiling proofs (`§4.14`), 8-point algebraic FFT == DFT
   (`§17.1.4`), 64-bit unsigned division-by-multiplication (`§16.4.1`), and native IEEE 754
   binary64 `strtodx` verification (`§18.7`, bit-for-bit against compiled C in `0.60s`).

---

## 3. Controlled 3-Way Comparison Study (Idiomatic vs. Solver-Tuned vs. Native)

To evaluate readability, compilation/encoding cost, and solving speed separately—before
proposing any language changes—we compared **15 representative problem families** spanning
scheduling, exact cover, packing/optimization, combinatorial design, feature models,
circuits, puzzles, temporal state machines, Latin squares, 64-bit cryptanalysis, and
program verification under three treatments on the same machine and build (`0.6.2-dev`,
zero background contention; `-n 0` measures JVM startup ~`0.35s` + frontend + Z3 encoding
without solving):

| Family | Treatment / Model | Non-blank LOC | Z3 Encode (`-n 0`) | Choco | Z3 | Alloy | Native Reference |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Job-Shop 3×3** (§22.8.2) | Flat (`jobshop-3x3-opt.cfr`) | 32 | `0.66s` | `0.52s` | `0.55s` | unsup. | `job_fix.py` (`5.58s` incl. 10×10) |
| | Idiomatic OO (`idiomatic-3x3-opt.cfr`) | 33 | `0.63s` | `0.58s` | `0.65s` | unsup. | |
| **Job-Shop 10×10** (§22.8.1) | Flat 450 pairs (`jobshop-10x10-m842.cfr`) | 743 | `0.83s` | `>30s` | **`1.85s`** | unsup. | `job_fix.py` (`5.58s` total) |
| | Idiomatic 1 quant (`idiomatic-10x10-m842.cfr`) | **229** (-69%) | **`9.10s`** | `>30s` | `9.99s` (`0.89s` solve) | unsup. | |
| **Domino 4×4** (§22.7.2, 36 sols) | Flat SAT 68 excl (`domino-4x4.cfr`) | 93 | `0.56s` | `0.54s` | `0.60s` | `0.94s` | `other-extra` (`0.20s` suite) |
| | Idiomatic `one(...)` (`domino-4x4-one.cfr`) | 41 (-56%) | `0.56s` | `0.60s` | **`0.55s`** | **`0.85s`** | |
| | Idiomatic Matching (`domino-4x4-matching.cfr`) | **35** (-62%) | `0.57s` | **`0.53s`** | `0.63s` | `1.43s` | |
| **VM Packing** (§10.3, opt 5) | Flat `if-else` sum (`minimum-servers.cfr`) | 59 | `0.72s` | **`0.78s`** | `1.04s` | unsup. | `VM_pack.py` (`0.27s`) |
| | Idiomatic `hosted*` (`hosted-minimum-servers.cfr`) | **55** | `0.81s` | **`>30s`**\* | `2.32s` | unsup. | |
| **Backups** (§10.2, opt 5) | Flat `if-else` sum (`backup/optimize.cfr`) | 57 | `0.70s` | **`0.71s`** | `0.89s` | unsup. | `backup.py` (`0.18s`) |
| | Idiomatic `stored*` (`hosted-optimize.cfr`) | **56** | `0.79s` | **`>30s`** | `3.09s` | unsup. | |
| **Social Golfer 5-4-5** (Ch. 11) | Numbered `g1..g5` (`5-4-5.cfr`) | 109 | `1.51s` | `2.54s` | **`>30s`** | unsup. | `gen.py` (`0.16s`) |
| | Idiomatic `Group 5` (`5-4-5-idiomatic.cfr`) | **59** (-46%) | `0.98s` | `20.43s` | **`>30s`** | unsup. | |
| | Solver-tuned Inverse (`5-4-5-inverse.cfr`) | 66 | `0.96s` | **`1.15s`** | **`1.03s`** | unsup. | |
| **Package Mgr** (§22.5.1) | Flat `999`-sentinel (`z3-source-p1-p7-opt.cfr`) | 22 | `0.55s` | `0.49s` | `0.54s` | unsup. | `dependency.py` (`0.05s`) |
| | Idiomatic Optional (`fm-p1-p7-opt.cfr`) | 28 | `0.62s` | `0.54s` | `0.54s` | unsup. | |
| | Pure FM `mux` (`fm-xor-p1-p7.cfr`) | 42 | `0.55s` | `0.49s` | `0.53s` | `0.85s` | |
| **Two-Bit Adder** (§2.3.2, 16 sols) | Flat Gates (`gates.cfr`) | 12 | `0.49s` | `0.44s` | `0.51s` | `0.69s` | `adder.cnf` (`0.11s`) |
| | Modular `--import` (`lib/bits` + `modular-gates`) | 30 | `0.55s` | `0.50s` | `0.53s` | `0.78s` | |
| | Integer Arithmetic (`integers.cfr`) | **7** | `0.47s` | `0.40s` | `0.51s` | `0.69s` | |
| **Sudoku Inkala** (§8.1.1) | Idiomatic Symbolic (`symbolic-book.cfr`) | **35** | **`4.77s`** | `>30s` | `>30s` | `>30s` | `sudoku.py` (`0.47s`) |
| | Fixed-coord Grid (`book.cfr`) | 63 | `0.64s` | `2.09s` | **`1.05s`** | `>30s` | |
| | SAT One-Hot (`sat-onehot.cfr`) | 9,107 | `2.82s` | `2.85s` | `2.67s` | `>30s` | |
| **Zebra Puzzle** (§8.2) | Idiomatic OO `House` (`cbmc-houses.cfr`) | **56** | `0.59s` | `0.60s` | `0.59s` | `1.25s` | `zebra.py` (`0.09s`) |
| | Flat SMT Ints (`smt.cfr`) | 70 | `0.56s` | `0.55s` | `0.59s` | `0.97s` | |
| | SAT One-Hot (`sat-onehot.cfr`) | 215 | `0.65s` | `0.73s` | `0.64s` | `1.58s` | |
| **Water Pouring** (§8.21) | Static 7-step (`seven-pours.cfr`) | 36 | `1.04s` | `0.94s` | `0.88s` | `4.91s` | BFS/Z3 (`0.20s`) |
| | Temporal `--tl 8` (`temporal.cfr`) | **22** | `0.81s` | unsup. | `0.92s` | `>30s` | |
| **MOLS(3)** (§12.2.1) | Int Pair Codes (`arithmetic-3-normalized.cfr`) | 40 | `0.54s` | `0.56s` | `0.60s` | **`>20s`** | `MOLS2_par.py` (`0.13s`) |
| | Pair Objects (`references-type-3-normalized.cfr`) | 42 | `0.59s` | `0.55s` | `0.65s` | **`1.04s`** | |
| | Ref Target Unions (`references-3-normalized.cfr`) | 42 | `0.60s` | `0.53s` | `0.64s` | **`1.01s`** | |
| **64-bit Hash Preimages** (§19.2.7, all 16) | Mixed LIA + Bit-Circuit (prototype) | ~2,900 | n/a (draft) | unsup. | **`>30s`** | unsup. | `crypto/hash/3.py` Z3 `BitVec` (`0.15s`) |
| | Pure-Boolean Bit-Circuit (`hash-preimage-all16.cfr`) | 5,810 | `1.96s` | unsup. | **`2.45s`** (`0.49s` solve) | unsup. | |
| **KMP `cocos` Verif.** (§5.3) | Static unrolled `LEN=10` (`kmp-cocos-fixed-len10.cfr`) | 185 | `0.62s` | `0.66s` | `0.62s` | `1.65s` | `verif-kmp` (`0.19s`) |
| | Temporal `--tl 12` (`kmp-cocos-temporal-equiv.cfr`) | **76** (-59%) | `0.95s` | unsup. | `1.16s` | `7.85s` | |
| **CRC-16 Cracker** (§13.3, `-n 2`) | Static unrolled (`crc-cracker-16-tied.cfr`) | 597 | `0.73s` | `0.96s` | `0.75s` | `2.30s` | `CRC_cracker.py` (`1.35s`) |
| | Temporal separate lanes (`crc-cracker-16-temporal.cfr`) | 193 (-68%) | `3.68s` | unsup. | `4.03s` | `5.50s` | |
| | Temporal `abstract final Crc16Lane` (PR #181 test) | **147** (-75%) | n/a (PR #181) | unsup. | `>60s` (**`3.50s`** on PR #181) | `>60s` | |

\*Narrowing `Server::hosted` from inferred scope `121` to exact scope `11` via `.cfr-scope` (`[{"lpqName": "Server::hosted", "scope": 11}]`) still timed out at `>15s` on Choco, confirming that `AstCompiler.concatRefs()` set-sum propagation—not scope size alone—causes the Choco gap.

### Key Empirical Lessons from the 3-Way Study

1. **Idiomatic Clafer often has ZERO runtime penalty—and sometimes wins.**
   `domino-4x4-matching` (-62% LOC), `zebra/cbmc-houses` (-20% LOC), `pkg-fm-xor` (0
   integers), `jobshop-3x3-idiomatic`, `water-pouring/temporal` (-39% LOC on Z3), and
   `MOLS(3)` Pair Objects/Ref Unions (which beat arithmetic pair codes by >20× on Alloy!)
   all match or beat flat encodings.
2. **Separating encoding time from solving time reverses naive diagnoses.**
   `jobshop-10x10-idiomatic` looked 5.4× slower than flat (`9.99s` vs `1.85s`), yet `-n 0`
   revealed **`9.10s` was pure Java quantifier grounding** of all $100 \times 99 = 9,900$
   pairs in `ExpressionEncoder.bind()`, whereas Z3 solving itself took only **`0.89s`**
   (faster than flat's `1.02s` solve time!). Similarly, `sudoku/sat-onehot.cfr` (9,107 LOC)
   spent `2.82s` compiling and `<0.05s` solving, whereas `sudoku/symbolic-book.cfr` (35 LOC)
   spent `4.77s` grounding `81 × 80` symbolic cell pairs before timing out because grid
   coordinates were decision variables rather than fixed structure.
3. **Refactoring duplicated temporal clafers into a shared `abstract final` exposed a
   real Z3/Alloy symmetry cliff (fixed in PR #181).**
   Factoring `S0` and `S1` in `crc-cracker-16-temporal.cfr` into `abstract final Crc16Lane`
   cut 47 duplicated lines (-24% LOC), yet turned a `4.02s` Z3 / `5.59s` Alloy uniqueness
   proof into a **`>60s` timeout on both backends**. Profiling `SlotAllocator` and
   `TemporalEncoding` revealed that `b0..b15 ?` gained global scope 2 (2 sibling slots
   under each lane) with no sibling-slot ordering in `TemporalEncoding`, forcing `next()`
   to reject isomorphic swaps one by one. Adding sound first-appearance sibling-slot
   ordering (**PR #181**) dropped `crc16-abstract-lane (-n 2)` from **`>60s` to `3.50s`**.
4. **Inverting a 1-to-many relation can flip performance by >40×—in opposite directions across backends!**
   - *VM Packing / Backups*: Writing `Server.hosted -> VM *` + `[ sum hosted.ram <= ram ]`
     eliminates manual `if-then-else` chains and solves in **`2.32s`/`3.09s` on Z3**, yet
     blows up **Choco from `0.71s` to `>60s`** because `AstCompiler.concatRefs()` allocates
     121 optional set-reference slots + `boolChannel` + `sortStrict` constraints instead of
     11 `VM.host -> Server` integer variables.
   - *Social Golfer 5-4-5*: Conversely, `Week.g_i.members -> Golfer 4` + `#(S1 ** S2) <= 1`
     solves in `2.54s` on Choco but times out at **`>60s` on Z3**; inverting to
     `Golfer.w0..w4 -> integer` solves in **`1.03s` on Z3 (>60× speedup)** AND **`1.15s`
     on Choco (2.2× speedup)**!

---

## 4. Backend Capability & Profiled Bottleneck Matrix

| Dimension | Choco (CP) | Z3 (SMT) | Alloy (Kodkod / SAT) |
| --- | --- | --- | --- |
| **Sweet spots** | Set-cardinality & combinatorial design (Social Golfer up to 100 players `10-10-3` in `1.68s`, `9-9-3` free in `7.90s`), Greater-Than Sudoku (`0.97s` where Z3Py Int timed out), full 15×15 British crossword string synthesis (`166s`), LZSS ring & copy-range enumeration, small/medium MaxSMT | Broadest coverage (**562/692** checked, `0` unsupported features): unbounded ints, `real`, `double`, strings, temporal `--tl`, bit-circuits (CRC-64, 64-bit `simple-hash`, 64-bit popcount), 10×10 job-shop (`1.85s`), pentominoes (`2.64s`), all four Knuth order-10 transversal exact-cover proofs (`182s–356s`), free order-7 MOLS (`243s`), Pareto opt | Relational models without wide arithmetic (`MOLS(3)` refs `1.01s`, 64-bit bitwise equivalence miters, temporal DFAs/Rubik/KMP/CRC-16, 20×20 GoL still lifes) |
| **Profiled bottlenecks & failure modes** | 1. `AstCompiler.concatRefs()` blowup on `hosted -> VM *` set-sums (`>60s` vs `0.71s` flat).<br>2. 32-bit signed intermediate overflow (`65536 * var` in `popsicles/smtlib-bv16`).<br>3. No temporal, `real`, or `double` support. | 1. **Mixed LIA + Boolean cliff** (`crypto/simple-hash`: 1 single 64-bit `inp * c1` equation timed out `>30s`; 100% pure-Boolean bit-circuit enumerated all 16 preimages in `2.45s`).<br>2. **Set-intersection `#(S1 ** S2) <= 1`** on large symbolic sets (`golf-5-4-5` `>60s` vs `1.03s` inverse).<br>3. **Quantifier grounding in JVM** (`jobshop-10x10-idiomatic` `9.10s` encode / `0.89s` solve).<br>4. **Default 10s optimization timeout** (`SolverSession.optimizationTimeout()`).<br>5. **Symbolic `if-then-else` over `double` `fp.div`** triggers heavy bit-blasting (`>20s` vs `0.62s` concrete). | 1. **Integer bitwidth wraparound & Kodkod arity-2 universe limit** (`524,292` atoms on `--maxint=131072` in `animals`).<br>2. **Kodkod CNF polarity `StackOverflowError`** on deep arithmetic (`menu`, `workshop`, `consecutive-1050`, `coin-sums`, `lzss`; upstream `Alloy#361`).<br>3. **Shared-abstract atom-permutation symmetry** (`Zebra` `OneHot5`, `abstract final Crc16Lane`).<br>4. No `<< minimize/maximize >>`, `real`, `double`, or `string`. |

> **Note on `ExpressionEncoder.distinct()` profiling**: Code inspection of
> `z3/.../ExpressionEncoder.java:376` revealed that `distinct()` iterates over the
> already-augmented `out` list rather than `compacted.terms()`. Empirically testing a
> flat-depth rewrite reduced `mols-ref-type-13-witness` (`31.1s` → `19.0s`), but
> regressed `latin-integers-8` (`1.63s` → `7.93s`) due to Z3 SAT literal-polarity/sharing
> sensitivity; we therefore deliberately did **not** patch `distinct()` without a broader
> benchmark guard.

---

## 5. Tool Bugs Found & Fixed + Book/Source Discrepancies Uncovered

### A. Confirmed Upstream Tool Fixes Driven by This Study

| PR | Target | Status | Root Cause & Verified Impact |
| --- | --- | --- | --- |
| [PR #172](https://github.com/gsdlab/chocosolver/pull/172) | Alloy frontend | **Merged (`0.6.2`)** | Fixed Alloy numeric group-cardinality bitwidth wraparound that could admit invalid instances. |
| [PR #176](https://github.com/gsdlab/chocosolver/pull/176) | Choco backend | **Merged (`0.6.2`)** | Fixed remainder (`%`) definedness leaking from absent contexts; `keypad-compact-not-divisible-by-eleven` passes Choco in **`0.501s`**. |
| [PR #177](https://github.com/gsdlab/chocosolver/pull/177) | Z3 symmetry | **Merged (`0.6.2`)** | 4-tier global lex vector keeping Z3 primitive symmetry breaking active under >16 incoming references (`lzss-15/16` printed witnesses pass Z3 in `10.9`–`18.8s`). |
| [PR #178](https://github.com/gsdlab/chocosolver/pull/178) | Z3 optimization | **Merged (`0.6.2`)** | Unwraps singleton constants in `ExpressionEncoder.scalar()` and extends `ParetoSearch.linear()` for constant factors/divisors (`verif-add-overflow-mul` passes `0.6.2` Z3 in **`4.16s`** across all scenarios; single query `0.56s`). |
| [PR #180](https://github.com/gsdlab/chocosolver/pull/180) | Choco IR | **Merged (`0.6.2`)** | Fixes soundness bug in `DuplicateConstraints.removeDuplicates` line 77 adding converse `b < a` instead of `a < b` when combining `b != a` with `a <= b` (`queens-fundamental-12` passes `0.6.2` Choco with exact 12 fundamental solutions in **`4.52s`** total / `0.91s` base). |
| [PR #181](https://github.com/gsdlab/chocosolver/pull/181) | Z3 temporal | **Merged (`0.6.2`)** | Adds sound first-appearance sibling-slot ordering to `TemporalEncoding` (`crc16-abstract-lane -n 2`: `>60s` timeout → **`3.50s`**; `temporal-abstract-8bit`: `>25s` → **`0.75s`**). |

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
   any length can be universal because bit 6 is 1 in every ASCII letter, and Clafer's
   universal known-bit model proves the printed 8-step sequence UNSAT over all $2^{32}$
   inputs.
10. **§15.3.1 (`DFA/1.py`)**: The `001`-substring DFA script trains only on `bin(i)[2:]`
    for `i in range(256)` (omitting all leading-zero strings of length ≥ 2, including
    `"001"`), so its constraints permit a 4-state DFA that falsely accepts `"01"` (even
    though the specific diagram `1.png` Z3 selected happens to reject `"01"`).
11. **§16.4.1 / §16.6.2 (`div_by_mult*.s.smt`)**: 64-bit shift-by-64 (`#x40`) truncation
    bug in the exported SMT scripts (`div_by_mult10_unsigned.s.smt` and
    `div_by_mult1234_unsigned.s.smt`), evaluating identically to `0` and making their
    `forall` assertions trivially `UNSAT`.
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

## 6. Prioritized Clafer UX, Compiler, Library & Language Roadmap

Following a conservative language-design principle—fix diagnostics and backend lowering
first, and only propose new syntax for friction that survived idiomatic refactoring—we
rank concrete improvements into four tiers:

### Tier 1 — High-Impact Compiler/LSP Diagnostics & UX (Zero Syntax Risk)
1. **Precedence warning for unparenthesized `<=>` mixed with `&&` / `||`** ([chocosolver#187](https://github.com/gsdlab/chocosolver/issues/187)):
   `<=>` binds looser than `&&` (`Syntax.java:545`), so `[ a <=> b && c <=> d ]` silently
   parses as `a <=> (b && (c <=> d))`. This bit us **twice** during modeling (`simple-hash`
   and `adder-modular-gates`). Adding a grouping warning to `frontend/.../Warnings.java`
   and LSP (matching existing `PrecedenceDiagnosticTest` for `+` vs `,`) would eliminate
   this footgun immediately.
2. **Warning for constraints indented directly under a childless optional `?` leaf** ([chocosolver#188](https://github.com/gsdlab/chocosolver/issues/188)):
   Indenting a constraint 2 extra spaces under `b7 ?` makes it a child of `b7`, so it
   becomes vacuously true whenever `no b7` (caught in `ascii-load`). Warn when a
   constraint nested inside a childless `0..1` clafer does not reference `this` or `dref`.
3. **Clearer `double` vs `decimal` literal diagnostic** ([chocosolver#189](https://github.com/gsdlab/chocosolver/issues/189)):
   `10.0` is `TDecimal` while `1.0e1` is `TDouble`; when a `TDecimal` literal fails type
   checking against a `-> double` target, suggest scientific notation (e.g., `1.0e1`).
4. **Visible Z3 optimization timeout reporting & CLI consistency** ([chocosolver#190](https://github.com/gsdlab/chocosolver/issues/190)):
   `SolverSession.optimizationTimeout()` defaults to 10s when `--timeout` is omitted
   (unlike satisfaction, which defaults to unlimited). Surface the effective timeout when
   optimization starts, or unify default behavior with clear CLI docs.

### Tier 2 — Compiler & Backend Lowering Optimizations
1. **Constant-reference & symmetric-pair pruning in Z3 `ExpressionEncoder.bind()`** ([chocosolver#191](https://github.com/gsdlab/chocosolver/issues/191)):
   Evaluating `[ all disj a; b : Op | a.machine = b.machine => ... ]` spent `9.10s`
   grounding 9,900 pairs when 9,000 had statically distinct `machine` targets (`m_i != m_j`)
   and half were symmetric `(a,b)/(b,a)` duplicates. Propagating fixed singleton
   reference equalities before expanding the quantifier body would cut `jobshop-10x10-idiomatic`
   from `9.99s` to `~1.5s`.
2. **Alloy shared-abstract temporal/static atom partitioning** ([chocosolver#192](https://github.com/gsdlab/chocosolver/issues/192)):
   Apply the Alloy equivalent of PR #181 (`first-appearance` sibling symmetry breaking
   and static parent-partitioned atom binding for `final` singletons) in `alloy/` so
   idiomatic `abstract final` reuse doesn't regress Alloy uniqueness checks.
3. **Choco `AstCompiler.concatRefs()` optimization for partitioned `hosted -> T *` sets** ([chocosolver#193](https://github.com/gsdlab/chocosolver/issues/193)):
   Detect functional-partition patterns (`all v : V | one s : S | v in s.hosted.dref`) or
   compile `sum` over `-> T *` without expanding $O(|S|\cdot|V|)$ `sortStrict` +
   `boolChannel` variables when the dual `V -> S` representation is equivalent.
4. **Z3 specialized lowering for `#(A ** B) <= k` and pure-Boolean cardinality bounds** ([chocosolver#194](https://github.com/gsdlab/chocosolver/issues/194)):
   Avoid dragging small intersection cardinalities into LIA when operands are bounded
   finite set references, or introduce SAT/PB-friendly indicator encodings for `A ** B`.

### Tier 3 — Reusable Library Modules (`--import`, No Syntax Changes)
- Incubated directly inside this case study under [`lib/`](lib/README.md) (`lib/bits.cfr`,
  `lib/graph.cfr`, `lib/domains.cfr`) rather than bundled into `chocosolver`
  ([chocosolver#195](https://github.com/gsdlab/chocosolver/issues/195) deferred until
  broader cross-domain demand emerges and Tier 4 bitvectors/parameterization settle):
  `HalfAdder`, `FullAdder`, `Mux2`, `RippleAdder4`, `UndirectedVertex`, `MatchedNode`,
  `BinaryDfaState`, `Byte`, and `NibbleByte` are imported across 21 `.cfr` files in 7
  topic directories (plus transitive imports). Building and using them confirmed that
  plain relative `--import` works cleanly today (provided library headers omit
  `--keep-unused` so Alloy prunes unused abstractions), while also highlighting the
  exact manual bit-wiring and flat-namespace friction that motivates Tier 4.

### Tier 4 — Evidence-Backed Language Additions (Friction That Survived Refactoring)
Three genuinely recurring modeling pains survived every attempt at idiomatic refactoring
across dozens of chapters:
1. **Fixed-width bitvectors (`bv8`, `bv16`, `bv32`, `bv64` / `bitvec[N]`) with native SMT `BitVec` lowering** ([chocosolver#196](https://github.com/gsdlab/chocosolver/issues/196)):
   Across Chapters 3, 4, 5, 13, 15, 16, 17, 19, and 23, fixed-width modular arithmetic,
   shifts, rotations, XOR, and bit slicing forced Python generators to emit 8–64 optional
   Boolean features (`b0..b63 ?`) and hundreds of manual ripple-carry/barrel-shift gates—and
   even worse, mixing a single 64-bit integer multiply with bit features triggered a >30s
   Z3 LIA+Boolean cliff (`crypto/simple-hash`). Native bitvector primitives lowering to
   Z3 `BitVecSort` (and bit-blasted tuples on Choco/Alloy) would shrink ~100 models by
   **10–50×** and unlock native bit-level solving.
2. **Indexed finite sequences / fixed-length arrays (`Cell[9][9]`, `Byte[32]`) & parameterized abstractions** ([chocosolver#197](https://github.com/gsdlab/chocosolver/issues/197)):
   Grids, byte buffers, shift registers, and multi-stage pipelines still require numbered
   sibling declarations (`r0..r8`, `c0..c8`, `p0..p63`, `byte0..byte31`) and cannot
   express generic reusable components like `Word<N>` or `Grid<H, W>` in pure Clafer.
3. **Filtered comprehension aggregates (`sum v : VM where v.host = this | v.ram`)** ([chocosolver#198](https://github.com/gsdlab/chocosolver/issues/198)):
   In `vm-packing` and `backup`, users currently face an unpleasant tradeoff: either write
   an unencapsulated 13-term `(if file0.location = disk then file0.size else 0) + ...`
   chain (fast on Choco, ugly to maintain) or invert the relation to `stored -> File *`
   with `sum stored.size <= capacity` (beautiful, fast on Z3, `>60s` timeout on Choco).
   A comprehension aggregate keeps the clean `File.location -> Storage` representation
   while encapsulating the capacity invariant inside `abstract Storage` with zero
   duplication.

---

## 7. Curated ~25-Model Idiomatic Showcase (Reader's Guide)

The full 28-chapter study (`692` encodings, `1,127` `.cfr` files, shared `lib/` modules,
independent oracles, generators, and 230 unit tests) lives here in
**`gsdlab/ClaferCaseStudies/PlainClafer/SatSmtByExample`**.

For readers who want a compact tour of Clafer's modeling idioms without wading through
generated bit-circuits or large combinatorial grids, these **25 hand-readable models**
(each `<100 LOC`, zero codegen required, solving in `<2s`) highlight the breadth of the
language—feature models, OO classes, relational matching, multi-objective Pareto
optimization, exact reals/doubles, formal verification, and temporal lassos:

| # | Showcase Model | SSBE § | LOC | Clafer Idiom Highlighted | Backends |
| --- | --- | --- | ---: | --- | --- |
| 1 | `school-equations/linear-real.cfr` | §2.2.1 | 7 | Exact `real` linear equations | Z3 |
| 2 | `lib/bits.cfr` + `two-bit-adder/modular-gates.cfr` | §2.3.2 | 30 | `--import` reusable `abstract HalfAdder`/`FullAdder` | Choco, Z3, Alloy |
| 3 | `menu/book.cfr` | §3.2 | 16 | Bounded integer linear combinations (XKCD 287) | Choco, Z3 |
| 4 | `subset-sum/selection.cfr` | §3.5 | 18 | Optional feature subset + `sum` aggregate | Choco, Z3, Alloy |
| 5 | `reciprocals/property.cfr` | §3.6 | 10 | Exact rational property proof (`real`) | Z3 |
| 6 | `floor-ceiling/rounded.cfr` + `additivity.cfr` | §4.14 | 24 | Exact `real` + `integer` rounding relation | Z3 |
| 7 | `verification/int-overflow/mean-dietz-equiv-floor.cfr` | §5.1 | 40 | Full-domain equivalence proof | Z3, Alloy |
| 8 | `regular-expressions/date-either-optdash.cfr` | §6.2 | 35 | Feature-grammar finite language modeling | Choco, Z3, Alloy |
| 9 | `gray-code/gray-4-balanced-temporal.cfr` | §7.1 | 48 | 16-state `--tl 16` temporal lasso FSM | Z3, Alloy |
| 10 | `sudoku/grid.cfr` + `book.cfr` (paired with `symbolic-grid.cfr`) | §8.1.1 | 63 / 16 | Set-union uniqueness vs. reference-with-children | Choco, Z3 |
| 11 | `zebra/cbmc-houses.cfr` | §8.2.3 | 56 | OO `abstract House` + `xor` attributes, zero quantifiers | Choco, Z3, Alloy |
| 12 | `queens/fundamental-12.cfr` | §8.4 | 55 | Declarative $D_4$ symmetry breaking (exact 12 orbits) | Choco, Z3, Alloy |
| 13 | `weighing/four.cfr` | §8.9 | 26 | Disjoint pan references (Bachet's 4 weights) | Choco, Z3, Alloy |
| 14 | `alphametics/nonzero-leading.cfr` | §8.10 | 28 | Cryptarithmetic with distinct digit references | Choco, Z3, Alloy |
| 15 | `run-limited/book.cfr` | §8.11 | 22 | Successor chain of optional presence features | Choco, Z3, Alloy |
| 16 | `multiple-choice/presence.cfr` | §8.13 | 18 | Self-referential logic via `one`/`no` quantifiers | Choco, Z3, Alloy |
| 17 | `water-pouring/temporal.cfr` | §8.21 | 22 | `abstract final` + `let` + `initially (sometime ...)` | Z3 |
| 18 | `committees/book.cfr` | §9.2 | 28 | Relational scheduling with disjoint membership | Choco, Z3, Alloy |
| 19 | `register-allocation/allocation.cfr` + `optimize.cfr` | §9.4 | 124 | Presence-gated registers + `#live.dref.reg.dref = #live` + `<< minimize >>` | Choco, Z3 |
| 20 | `vm-packing/hosted-minimum-servers.cfr` & `pareto.cfr` | §10.3 | 55 | Multi-objective Pareto optimization & `sum hosted.ram` | Choco (`pareto`), Z3 (`hosted`) |
| 21 | `social-golfer/2-2-3.cfr` & `5-4-5-inverse.cfr` | Ch. 11 | 40 / 66 | Set-intersection vs. inverse integer design | Choco, Z3 |
| 22 | `assignment/optimize.cfr` | §14.5 | 16 | Distinct `enum` references + `<< minimize total >>` | Choco, Z3 |
| 23 | `strtodx/conversion-double.cfr` | §18.7 | 33 | Native IEEE 754 binary64 `double` verification | Z3 |
| 24 | `package-manager/fm-base.cfr` & `fm-xor-base.cfr` | §22.5.1 | 27 / 41 | Optional/mux feature models eliminating sentinel bugs | Choco, Z3, Alloy |
| 25 | `tiling/domino-4x4-matching.cfr` & `job-shop/idiomatic-3x3-opt.cfr` | §§22.7–8 | 35 / 33 | Reciprocal matching (`partner.partner = this`) & OO scheduling | Choco, Z3, Alloy |
