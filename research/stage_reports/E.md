# Gate E: main experiments, sensitivity, recomputation, findings

- Design L1: 2 archetypes x 3 demand levels x weather modes x P1-P3 x fleets {1,2,4}, plus road only.
- Seed extension rule applied: 20 -> 50 seeds; 11,100 runs; about 18 minutes on 8 workers.
- Simulated verdicts: compact urban Road wins (3 groups); dispersed industrial Insufficient evidence (3 groups).
- H3 not supported; H5 mixed.
- Road-rule sensitivity: 36 variants, none rewards investing at middle prices.
- Independent recomputation: all 9 check families match (see results/des/summary/recompute.json).
  First attempt failed on two families (float32 ledger precision; axis order in the checking script). Both were
  fixed without any change to engine, formulas or settings; the re-run reproduced runs.csv byte for byte.
- Tests pass; line coverage of src/caseforflight 96%; planted faults caught 21/21.
- Claims checker passes on findings, limitations, methodology.
