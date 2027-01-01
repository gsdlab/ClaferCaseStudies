# Shared Clafer Library Modules (`SatSmtByExample/lib/`)

Small reusable `.cfr` modules imported across multiple chapters of the *SAT/SMT
by Example* case study using standard relative `--import` paths (no custom
compiler resolver or syntax extensions).

We incubate these modules inside `ClaferCaseStudies` rather than bundling a
built-in `std/` library into `gsdlab/chocosolver` (see `gsdlab/chocosolver#195`)
because:

- Most of these abstractions are specific to combinational circuits, graphs,
  grids, and finite-domain puzzles rather than general Clafer product-line
  modeling.
- Clafer `--import` shares one flat top-level namespace, so incubating here
  lets naming and granularity settle before committing to permanent built-in
  identifiers.
- With Clafer `0.7.0`'s compile-time indexed sequences and parameterized
  abstractions (`gsdlab/chocosolver#225`), `bits.cfr` and `graph.cfr` now
  provide generic size-/type-parameterized building blocks (`Word<N>`,
  `RippleAdder<N>`, `Grid<R, C, T>`, `DominoGrid<R, C>`) portable across
  Choco-solver, Z3, and Alloy, complementing native Z3 `bv<N>` bitvectors
  (`gsdlab/chocosolver#224`) in bit-level chapters.

## Modules

| Module | Exported Abstract Clafers | Used By |
| --- | --- | --- |
| [`bits.cfr`](bits.cfr) | `HalfAdder`, `FullAdder`, `Mux2`, `Word<N>`, `RippleAdder<N>` | [`two-bit-adder/modular-gates.cfr`](../two-bit-adder/modular-gates.cfr), [`solvers/mk85/adder4-modular.cfr`](../solvers/mk85/adder4-modular.cfr), [`proofs/ite/ite-mux-equiv.cfr`](../proofs/ite/ite-mux-equiv.cfr) |
| [`graph.cfr`](graph.cfr) | `UndirectedVertex`, `MatchedNode`, `BinaryDfaState`, `Grid<R, C, T>`, `DominoGrid<R, C>` | [`synthesis/degree-sequence/`](../synthesis/degree-sequence/) (5 models), [`tiling/domino-4x4-matching.cfr`](../tiling/domino-4x4-matching.cfr), [`sudoku/sat-onehot.cfr`](../sudoku/sat-onehot.cfr), [`sudoku/klee-bitmask.cfr`](../sudoku/klee-bitmask.cfr), [`synthesis/dfa/`](../synthesis/dfa/) (9 models) |
| [`domains.cfr`](domains.cfr) | `Byte`, `NibbleByte` | [`base64-decoder/common.cfr`](../base64-decoder/common.cfr) (transitively by `named.cfr`, `indexed.cfr`), [`html-color/divisibility.cfr`](../html-color/divisibility.cfr), [`html-color/nibbles.cfr`](../html-color/nibbles.cfr) |

## Authoring Notes

- **No `//# OPTIONS --keep-unused` in library headers.** `ModelOptions.combine`
  merges `-k` across imported files, so putting `--keep-unused` in a library
  disables Alloy's unused-abstract pruning for every importing model. Pass `-k`
  on the command line (`claferc -k lib/bits.cfr`) if compiling a library file
  standalone.
- **No integer literals in pure structural/Boolean modules.** `domains.cfr` is
  kept separate from `bits.cfr` and `graph.cfr` so `255` does not require wide
  integer scopes in pure Boolean or relational models.
