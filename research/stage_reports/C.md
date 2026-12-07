# Stage C: analytic grid, verdicts and sensitivity

Plan: evaluate the full Cartesian grid from one calendar; apply the verdict procedure; sweep every assumption;
test H1, H2 and H4 with the pre-registered rules.

## Gate evidence
- Rows: 7,558,272, equal to the expected Cartesian count; 16 shards, 2592 user cells.
- Every zero-drone row has an incremental NPV of exactly zero.
- Reference fixtures reproduce through the grid code path (tests/unit/test_grid.py).
- Vectorised decisions equal the scalar rule on random inputs (property test).
- The grid writes numbers only; prose is checked by the claims checker at Stages E and F.
