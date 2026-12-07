# Stage B: real data and the exposure deliverable

Plan: fetch 2019-2025 METAR for OMAA and OMAL; classify coverage; build hourly states, calendars and the
permutation control; record the regulatory timeline; build road geography.

## Gate evidence
- 14 station-years fetched, hashed and listed in research/data_manifest.csv.
- Coverage: every station-year is Full (at least 99.8% of operating hours have a fresh report). No exclusions,
  so the low-coverage and missing-station rules were not needed.
- Decode success: at least 99.998% per station; one report quarantined.
- Permutation stratum counts equal on real data; closed hours equal the union of weather and grounding closures.
- Regulatory timeline: research/regulatory_timeline.csv (13 rows from the research audit, tags preserved).
- Geography: core (research/geography_decision.md).
- NOAA ISD (validation source, not used): the station history lists 41217 (OMAA) and 41218 (OMAL). File access was not verified: both file URLs returned identical small responses.
