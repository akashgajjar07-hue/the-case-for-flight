# Stage A: environment, fixtures, probes, parser, freeze

Plan: set up the environment; encode the reference fixtures; probe the data sources; decode sample weeks; freeze.

## Gate evidence
- Python 3.12; dependencies pinned in requirements.lock; dependency check passed.
- Reference values re-derived independently with exact rational arithmetic before implementation: all agree.
- Tests: 77 passed (fixtures F1-F17 and F19-F24, weather boundaries, parser golden tests, calendar and permutation, verdict properties). F18 follows in Stage D.
- IEM help page saved; report_type 3 = routine, 4 = special reports.
- Sample weeks (OMAA, OMAL; July and March 2024): see A_sample_qa.md. Decode 100%, coverage 100%.
- Two parser rules the sample data required were added before the freeze: trend forecasts are not observations; visibility is read from the raw metres group.
- Configuration frozen; hashes in results/audit/frozen_config_hashes.json.
