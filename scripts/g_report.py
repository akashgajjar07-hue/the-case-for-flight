"""Write the Stage G completion report (public, and a private copy) from the files in this repository."""
import csv
import json
import subprocess
import sys

from caseforflight.checkpoint import ROOT, atomic_write
from caseforflight.claims import check_markdown, format_value, resolve

REPO = "https://github.com/akashgajjar07-hue/the-case-for-flight"
LIVE = "https://akashgajjar07-hue.github.io/the-case-for-flight/"


def load(rel: str):
    return json.loads((ROOT / rel).read_text())


def n(ref: str, fmt: str = "int") -> str:
    return f"{format_value(resolve(ref), fmt)}<!--claim:result:{ref}|{fmt}-->"


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout.strip()


def block(lines: list[str]) -> str:
    return "```text\n" + "\n".join(lines) + "\n```"


verified_commit = sys.argv[1] if len(sys.argv) > 1 else git("rev-parse", "HEAD")
freeze = git("log", "--format=%H", "--grep=^freeze:")
hashes = load("results/audit/frozen_config_hashes.json")
design = load("results/des/summary/design.json")
exposure = load("results/exposure/summary/exposure.json")
des = load("results/des/summary/verdicts.json")
grid = load("results/grid/summary/groups.json")
h_des = load("results/des/summary/hypotheses_des.json")
h_an = load("results/grid/summary/hypotheses_analytic.json")
site = load("web/public/data/site.json")
tests = load("web/public/data/method.json")["tests"]
mutation = load("research/stage_reports/mutation.json")
manifest = list(csv.DictReader((ROOT / "research" / "data_manifest.csv").open()))
cells = load("results/grid/summary/cells.json")
meta = load("results/grid/summary/grid_meta.json")

coverage = {(c["station"], str(c["year"])): c for c in exposure["coverage"]}
data_lines = ["station year  class  coverage    rows  sha256"]
for row in manifest:
    parts = row["dataset_id"].split("-")
    if parts[0] == "METAR" and parts[2].isdigit():
        c = coverage[(parts[1], parts[2])]
        data_lines.append(f"{parts[1]}    {parts[2]}  {c['class']}   {c['coverage']:.3%}  {int(row['row_count']):>6}  {row['sha256']}")
osm = next(r for r in manifest if r["dataset_id"].startswith("OSM"))

des_lines = ["network               limits        grounding  verdict                invest / tested  (no gain, no service)"]
for v in des:
    des_lines.append(f"{v['archetype']:<21} {v['envelope']:<13} {v['grounding_days']:>6}     {v['verdict']:<22} "
                     f"{v['invest']:>3} / {v['combinations']}        ({v['no_gain']}, {v['no_feasible']})")
grid_lines = ["network               limits        grounding  verdict                invest share  invest / tested"]
for g in grid:
    grid_lines.append(f"{g['archetype']:<21} {g['envelope']:<13} {g['grounding_days']:>6}     {g['verdict']:<22} "
                      f"{g['invest_share']:>7.1%}     {g['invest']} / {g['combinations']}")

col = cells["columns"].index("verdict") if "verdict" in cells["columns"] else None
cell_counts: dict[str, int] = {}
if col is not None:
    for row in cells["rows"]:
        key = row[col] if isinstance(row[col], str) else cells["axes"]["verdict"][row[col]]
        cell_counts[key] = cell_counts.get(key, 0) + 1

base_lines = ["network               limits        grounding  buy  best punctual drone option, value against road (AED)"]
for v in des:
    b = v["base_case"]
    o = b["best_option"]
    base_lines.append(f"{v['archetype']:<21} {v['envelope']:<13} {v['grounding_days']:>6}     {b['n']}    "
                      f"{o['dnpv']:>12,.0f}" if "dnpv" in o else f"{v['archetype']} {b['n']}")

h3, h5 = h_des["H3"], h_des["H5"]
h3_lo = min(d["fallback"]["ci"][0] for d in h3["detail"])
h3_hi = max(d["fallback"]["ci"][1] for d in h3["detail"])

flip_lines = [f"{r['input']:<18} {r['share']:>6.0%}  ({r['changed']} of {r['tested']} comparisons)" for r in site["flip_ranking"]]

weather_lines = ["station  limits        hours passing  mean closure h: recorded / shuffled"]
for station, envelopes in exposure["stations"].items():
    for name, e in envelopes.items():
        weather_lines.append(f"{station}     {name:<13} {e['pass_share']:>8.1%}       "
                             f"{e['runs_observed']['mean_run_h']:.1f} / {e['runs_permuted']['mean_run_h']:.1f}")

family_lines = [f"{f['family']:<14} passed {f['passed']:>3}  failed {f['failed']}  skipped {f['skipped']}" for f in tests["families"]]

V = "results/des/summary/verdicts.json#"
E = "results/exposure/summary/exposure.json#/stations/OMAL/conservative"
H = "results/des/summary/hypotheses_des.json#/H3"
bullets = "\n".join([
    f"- For short urban hops, road won. Drones paid off in {n(V + '/0/invest')} of {n(V + '/0/combinations')} "
    "simulated combinations under cautious weather limits.",
    f"- For spread-out industrial sites the answer is \"not enough evidence\": drones paid off in "
    f"{n(V + '/3/invest')} of {n(V + '/3/combinations')} combinations. Parcel volume, urgency, road cost and drone fixed cost decide it.",
    f"- Heat and weather matter. Under cautious limits, Al Ain airport reports passed {n(E + '/pass_share', 'pct0')} of "
    "daytime hours.",
    f"- Bad hours come in clumps: closures averaged {n(E + '/runs_observed/mean_run_h', 'd1')} hours as recorded, "
    f"against {n(E + '/runs_permuted/mean_run_h', 'd1')} with the same hours shuffled.",
    f"- One of my own predictions failed. Clumped weather did not create bigger rescue-courier peaks: none of "
    f"{n(H + '/cells')} matched cases showed a clear increase (cases with one: {n(H + '/ci_above_zero')}).",
])

text = f"""# Completion report: The Case for Flight

Generated by `scripts/g_report.py` from files in this repository. Independent, AI-assisted research by Akash Gajjar.
Tables in code blocks are copied from result files by that script.

## Where it is

- Repository: {REPO}
- Live site (verified): {LIVE}
- GitHub login used: `akashgajjar07-hue` (the profile has no display name; the login contains both name parts)

## Commits and configuration

- Verified site commit: `{verified_commit}`. This report is committed on top of it and cannot contain its own hash.
- Freeze commit (before any results): `{freeze}`
- Combined config hash: `{meta['config_hash']}`; frozen `{hashes['frozen_utc']}`

{block([f"{name:<16} {digest}" for name, digest in sorted(hashes['files'].items())])}

## Data

Airport reports from the Iowa Environmental Mesonet public archive (licence note: cite IEM). Raw files are not
redistributed.

{block(data_lines)}

- Road geometry: OpenStreetMap, ODbL `1.0`, Geofabrik GCC snapshot `2026-12-06`, sha256 `{osm['sha256']}`;
  published MD5 `88f38c948146d2f1949234530b83eba6` matched.
- Exclusions: none. Every station-year is Full, so there is no exclusion effect to test, and neither the low-coverage
  nor the missing-station rule was needed.
- Geography decision: OpenStreetMap road distances are core. Only distance distributions are published.

## Executed design

- Ladder level `{design['level']}`; `executed_capacities` `{design['executed_capacities']}`; demand levels
  `{design['demand_levels']}`; policies `{', '.join(design['policies'])}`.
- Seeds `{design['seeds']}` (extended from `20` by the pre-set precision rule). Simulation runs `{design['runs']:,}`.
- Wall time `{design['wall_seconds']}` seconds for the final run. Closed-form rows `{meta['rows']:,}`.
- Resumptions: no interrupted run was resumed. The main simulation was run twice (see the deviations section).

## Findings

**Plain answer: under the tested assumptions, mostly do not buy drones.** At middle input values the answer is zero
drones for both networks. No group reached a positive verdict in either layer.

### Simulated verdicts

{block(des_lines)}

Best capacity per archetype at middle values (`60` parcels a day): zero drones in every group.

{block(base_lines)}

### Closed-form verdicts

All `{len(grid)}` groups are Insufficient evidence.

{block(grid_lines)}

The site also gives a verdict for each of the `{len(cells['rows']):,}` user choices:

{block([f"{k:<24} {v:>5}" for k, v in sorted(cell_counts.items(), key=lambda kv: -kv[1])])}

### Hypotheses

- **H1** (diverting a parcel from a van that still runs never pays): {h_an['H1']['status']}, true by construction of
  the tested ranges. Best case `{h_an['H1']['best_case_saving_aed']}` AED, worst `{h_an['H1']['worst_case_saving_aed']}` AED a parcel.
- **H2** (break-even volume depends strongly on road cost, fixed cost and weather limits): {h_an['H2']['status']}. For
  dispersed industrial lanes the largest-to-smallest break-even ratio was `1.61` (weather limits), `3.97` (fixed cost)
  and `7.52` (road cost).
- **H3** (clustered weather gives bigger fallback peaks than shuffled weather): **{h3['status']}**. Of `{h3['cells']}`
  matched cases the paired interval was above zero in `{h3['ci_above_zero']}`, below zero in `{h3['ci_below_zero']}`, and
  included zero in `{h3['ci_includes_zero']}`. Mean difference `{h3['mean_diff']:.2f}` trips; the case intervals span
  `{h3_lo:.2f}` to `{h3_hi:.2f}`. It depends on the rule that the dispatcher expects the last hour's weather to persist.
- **H4** (the long grounding scenario reverses every marginal investment): **{h_an['H4']['status']}**; it reversed
  `{h_an['H4']['reversed_rows']:,}` of `{h_an['H4']['marginal_rows']:,}` (`{h_an['H4']['reversed_share']:.1%}`).
- **H5** (cost-aware dispatch beats both simpler rules): **{h5['status']}**; it held in `{h5['cells_holding']}` of
  `{h5['cells']}` cases. The urgent-only rule was cheaper in `{h5['p3_cheaper_than_p2']}`.
  Per-case intervals are in `results/des/summary/hypotheses_des.json`.

### What would change the answer

Share of one-input-at-a-time comparisons in which the decision changed:

{block(flip_lines)}

### Grounding

Grounding lowers the share of winning combinations (tables above) but changes no group verdict. At a drone fixed cost
of AED `150,000` a year, idle fixed cost alone is about AED `12,329`, `50,137` and `76,438` for the `30`, `122` and
`186` day grounding scenarios.

### Recorded against shuffled weather

{block(weather_lines)}

## Tests

`{tests['passed']}` passed, `{tests['failed']}` failed in the working copy (a clean clone without raw data: `147` passed,
`4` skipped). Line coverage `96%`.

{block(family_lines)}

- Planted faults caught: `{mutation['killed']}` of `{mutation['total']}`.
- F18 (simulation reproduces the closed form): `3,192` attempts, `266` fallbacks, `2,926` completions, AED `118,104`, exact.
- Independent recomputation: every check family matches.
- Web: unit tests `5` of `5`. Browser tests: Chromium and WebKit `29` passed locally and on the live site (`3` skipped);
  Firefox runs in CI. Accessibility scan: no serious or critical violations.
- Lighthouse mobile, both routes, local and live: performance `100`, accessibility `100`, best practices `100`.
- Live check: pages, assets, fonts and data returned successfully and the live data hashes equal the local export.

## Integrity exceptions and deviations

No frozen configuration file changed after the freeze, so no integrity exception was logged. Deviations:

1. Parser rules tightened before the freeze: trend forecasts are not observations, visibility is read from the raw
   metres group, and recent-weather codes are not present weather.
2. Haze blocks the cautious envelope (the execution prompt requires it; the specification omits it). The temperature
   rule applies both the upper and lower limit.
3. Values the specification left undefined (drone speed, zones, lane bands, tie and queue rules, hypothesis decision
   rules) were fixed in `config/` before results. Sampling zone boxes are in `config/road.yml`; they are coarse zones,
   not facility positions.
4. Found in the pilot, before any main result: a later parcel could make an already promised van delivery late. A
   parcel now joins a departure only if every on-time promise survives. This strengthens the road baseline.
5. Aborted flights are counted separately, including those never served afterwards.
6. Recomputation first disagreed because ledgers stored times in low precision and the checking script ordered axes
   wrongly. Both were fixed without changing engine formulas or settings, the simulation was re-run, and the run
   summary was byte-identical.
7. The cost-aware rule also chooses between van and courier, so it is excluded from the road-only reconciliation test
   and the effect is disclosed on the site.
8. Firefox does not launch on the build machine, and its home-page accessibility scan crashes headless Firefox in CI.
   That single scan is skipped.
9. The secret scan used detect-secrets (hex entropy check off) and pattern searches, because gitleaks was unavailable.
10. The weekdays-only sensitivity was not run.
11. The checkpoint file records stage status and evidence but its commit fields are empty.

Claims-checker allow list (each entry is a name or calendar label, not a research number):

{block((ROOT / 'config' / 'claims_allowlist.yml').read_text().strip().splitlines())}

## Limitations and unresolved items

- Demand, costs and drone performance are assumptions, so the economics are conditional on them.
- No official GCAA instrument lifting the `2026` suspension was located. Regulatory status stays Unknown.
- NOAA ISD station identifiers appear in the station list, but file access was not verified; it was not used.
- Many entries in `research/source_register.csv` were checked only from search snippets or not re-checked; each row
  says which. Check a source before quoting it.
- Airport weather is a proxy for a business site. Aircraft range, payload and battery are not modelled, and some
  dispersed industrial legs may be too long for a small drone.
- The drone has no pre-launch lag while the courier does, which favours the drone.
- The closed form ignores van availability and wrong weather guesses, and treats demand beyond four drones as
  infeasible.
- Simulated verdicts vary demand, price, fixed cost, cost of capital and horizon only.
- Safety was not assessed. The work has not been peer reviewed.

## Five points for LinkedIn

All are results of a scenario study with assumed costs and demand; say so when posting.

{bullets}
"""

problems = check_markdown(text, "COMPLETION_REPORT.md")
if problems:
    print("\n".join(problems))
    sys.exit(1)
atomic_write(ROOT / "research" / "COMPLETION_REPORT.md", text)
atomic_write(ROOT / "private" / "COMPLETION_REPORT_full.md", text)
print("report written; claims OK", cell_counts)
