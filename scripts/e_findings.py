"""Stage E6: write findings, limitations and methodology from the result files.

Every number is inserted by `n()`, which reads the file and tags it for the claims checker.
"""
import json

from caseforflight.checkpoint import ROOT, atomic_write
from caseforflight.claims import format_value, resolve

DES, GRID = "results/des/summary", "results/grid/summary"
load = lambda p: json.loads((ROOT / p).read_text())


def n(path: str, pointer: str, fmt: str = "int") -> str:
    ref = f"{path}#/{pointer}"
    return f"{format_value(resolve(ref), fmt)}<!--claim:result:{ref}|{fmt}-->"


verdicts = load(f"{DES}/verdicts.json")
groups = load(f"{GRID}/groups.json")
des_h = load(f"{DES}/hypotheses_des.json")
ana_h = load(f"{GRID}/hypotheses_analytic.json")
sens = load(f"{DES}/sensitivity_des.json")
gap = load(f"{DES}/gap.json")
exposure = load("results/exposure/summary/exposure.json")

ARCH = {"compact_urban": "Compact urban", "dispersed_industrial": "Dispersed industrial"}
ENV = {"conservative": "cautious", "permissive": "tolerant"}
WORD = {"ROAD_WINS": "Road wins", "INFEASIBLE_SERVICE": "Infeasible service",
        "INSUFFICIENT_EVIDENCE": "Insufficient evidence", "CONDITIONALLY_POSITIVE": "Conditionally positive"}
H = f"{DES}/hypotheses_des.json"
G = f"{GRID}/hypotheses_analytic.json"
E = "results/exposure/summary/exposure.json"

simulated = "\n".join(
    f"| {ARCH[v['archetype']]} | {ENV[v['envelope']]} | {n(f'{DES}/verdicts.json', f'{k}/grounding_days')} | "
    f"{WORD[v['verdict']]} | {n(f'{DES}/verdicts.json', f'{k}/invest')} of {n(f'{DES}/verdicts.json', f'{k}/combinations')} |"
    for k, v in enumerate(verdicts))

analytic = "\n".join(
    f"| {ARCH[g['archetype']]} | {ENV[g['envelope']]} | {n(f'{GRID}/groups.json', f'{k}/grounding_days')} | "
    f"{WORD[g['verdict']]} | {n(f'{GRID}/groups.json', f'{k}/invest_share', 'pct1')} |"
    for k, g in enumerate(groups))

base = "\n".join(
    f"- {ARCH[v['archetype']]}, {ENV[v['envelope']]} limits, grounding case {n(f'{DES}/verdicts.json', f'{k}/grounding_days')}: "
    f"buy no drones. The best punctual option was still worth "
    f"{n(f'{DES}/verdicts.json', f'{k}/base_case/best_option/dnpv', 'aedk')} against road."
    for k, v in enumerate(verdicts) if v["base_case"]["best_option"])

weather = "\n".join(
    f"| {station} | {ENV[env]} | {n(E, f'stations/{station}/{env}/pass_share', 'pct1')} | "
    f"{n(E, f'stations/{station}/{env}/runs_observed/mean_run_h', 'd1')} | "
    f"{n(E, f'stations/{station}/{env}/runs_permuted/mean_run_h', 'd1')} |"
    for station in ("OMAA", "OMAL") for env in ("conservative", "permissive"))

sens_rows = "\n".join(
    f"| {ARCH[r['archetype']]} | {sens['labels'].get(r['input'], 'Middle settings')} | `{r['value']}` | "
    f"{ {'INVEST': 'invest', 'NO_GAIN': 'road', 'NO_FEASIBLE_SERVICE': 'no punctual fleet'}[r['decision']]} | "
    f"{n(f'{DES}/sensitivity_des.json', f'rows/{k}/best_saving_aed', 'aedk')} |"
    for k, r in enumerate(sens["rows"]))

findings = f"""# Findings

**Classification:** a partially empirical, UAE-contextual scenario study. Airport weather and road geometry are real
public data. Demand, costs, drone performance and operating rules are analyst assumptions, not verified UAE figures.

Generated from result files by `scripts/e_findings.py`.

## Short answer

Under the tested assumptions, a drone service mostly does not pay for itself against a well-run van and courier
operation. For short urban lanes, road won in every simulated group. For spread-out industrial lanes the simulation
found particular combinations where investing wins, too few and too dependent on unknown inputs to recommend it.
With every input at its middle value, the answer is to buy no drones.

## Simulated verdicts

| Network | Weather limits | Grounding (days) | Verdict | Combinations where investing wins |
|---|---|---|---|---|
{simulated}

At middle values of price, fixed cost, cost of capital and horizon, with 60<!--claim:result:{DES}/verdicts.json#/0/base_case/demand|int--> parcels a day:

{base}

## Closed-form grid verdicts

The grid is wider than the simulation (including volumes and unit costs the simulation did not run), so every group
mixes winning and losing combinations.

| Network | Weather limits | Grounding (days) | Verdict | Share of combinations where investing wins |
|---|---|---|---|---|
{analytic}

## Pre-registered hypotheses

- **H1** (diverting a parcel from a van that still runs never pays): {ana_h['H1']['status']}. This is true by
  construction of the tested ranges, so it is a check on the arithmetic rather than a discovery. The best case still
  lost {n(G, 'H1/best_case_saving_aed', 'd2')} AED a parcel.
- **H2** (break-even volume depends strongly on road cost, fixed cost and weather limits): {ana_h['H2']['status']}.
- **H3** (real clustered weather gives bigger fallback peaks than shuffled weather): **{des_h['H3']['status']}**.
  Across {n(H, 'H3/cells')} matched cases the interval was below zero in {n(H, 'H3/ci_below_zero')}, above zero in
  {n(H, 'H3/ci_above_zero')} and included zero in {n(H, 'H3/ci_includes_zero')}. The mean difference in busy-day
  fallback trips (recorded minus shuffled) was {n(H, 'H3/mean_diff', 'd2')}. The dispatcher assumes the last hour's
  weather persists; shuffled weather breaks that assumption more often, so this result depends on that rule.
- **H4** (the long grounding scenario reverses every marginal investment): **{ana_h['H4']['status']}**. It reversed
  {n(G, 'H4/reversed_share', 'pct1')} of {n(G, 'H4/marginal_rows')} marginal combinations.
- **H5** (a cost-aware dispatch rule beats both simpler rules): **{des_h['H5']['status']}**. It held in
  {n(H, 'H5/cells_holding')} of {n(H, 'H5/cells')} cases. Sending only urgent parcels the van would miss was cheaper
  than the cost-aware rule in {n(H, 'H5/p3_cheaper_than_p2')} cases; the reverse in {n(H, 'H5/p2_cheaper_than_p3')}.
  A diagnostic reading of the ledgers: the cost-aware rule judges one parcel at a time and often books a courier
  rather than start a new van run, which uses up couriers needed later. The rule was fixed in advance and not tuned.

## Weather exposure

Share of daytime operating hours passing each research envelope, and the average length of a closure as recorded and
with the same hours shuffled across days.

| Station | Limits | Hours passing | Closure, recorded (h) | Closure, shuffled (h) |
|---|---|---|---|---|
{weather}

Closures cluster. Heat was the most common reason under cautious limits.

## Closed form against simulation

The closed-form estimate is optimistic. For example, for compact urban lanes at the lowest demand it expects
{n(f'{DES}/gap.json', '0/analytic_attempts')} drone attempts a year where the simulation made
{n(f'{DES}/gap.json', '0/simulated_attempts')}: most urgent parcels can still catch a van or courier in time.

## Road operating rules

One change at a time to road rules, at 60<!--claim:result:{DES}/verdicts.json#/0/base_case/demand|int--> parcels a day, middle prices. Outcomes where investing
wins: {n(f'{DES}/sensitivity_des.json', 'invest_variants')} of {n(f'{DES}/sensitivity_des.json', 'variants')}.

| Network | Rule changed | Setting | Outcome | Best running-cost saving a year |
|---|---|---|---|---|
{sens_rows}

## What this does not say

It does not say drones never pay, that any flight would be permitted, or that any flight would be safe. Regulatory
status is Unknown and safety was not assessed. See [limitations](limitations.md).
"""

limitations = """# Limitations

This is a partially empirical, UAE-contextual scenario study. Read every result with these limits.

## Inputs
- Demand, courier and van costs, drone prices, fixed costs and failure rates are assumptions. Suitable public UAE data
  was not located. Results move with them.
- The mapping of Abu Dhabi airport weather to compact urban lanes and Al Ain airport weather to dispersed industrial
  lanes is an analyst choice.
- Airport weather is a proxy for exposure at a business site, not a measurement there, and not aircraft availability.
- The weather envelopes are research thresholds, not any aircraft's or authority's operating limits.
- Road geometry comes from OpenStreetMap with assumed speeds and congestion factors.

## Model
- The cost-aware rule (P2) also chooses between van and courier by expected cost, so its difference from road-only
  mixes a drone effect with a road-routing effect. Drone-first and urgent-only keep the road rule unchanged.
- Aircraft range, payload and battery are not modelled. Some dispersed industrial legs may be too long for a small drone.
- A drone has no preparation lag before launch while a courier does. This favours the drone.
- The dispatcher's weather guess is persistence of the last observed hour. The H3 result depends on this rule.
- The closed-form estimate ignores van availability and wrong weather guesses, and its urgent-only form cannot respond
  to handling cost.
- Demand beyond the largest tested fleet is classed as infeasible service, although a real operator would send the
  overflow by road.
- Simulated verdicts vary demand, price, fixed cost, cost of capital and horizon only. Road rules are tested one at a
  time.
- The grounding cases are stress scenarios informed by the dated 2026 UAE suspension timeline, not measured durations.

## Not assessed
- Regulatory status is Unknown: no official instrument lifting the 2026 suspension was located.
- Safety was not assessed. Nothing here is operational guidance.
- The work has not been peer reviewed.
"""

methodology = """# Methodology

## Question
Should a business add a small drone service to a scheduled-van and courier operation for light parcels between sites?

## Two layers
1. **Closed-form grid.** Every combination of the tested assumptions, with weather and grounding read from one hourly
   availability calendar. Urgent parcels that road cannot serve in time are the only candidates for flight.
2. **Discrete-event simulation.** A year of synthetic parcels, minute by minute, with vans, couriers and drones as
   resources that can be busy. Road only and three dispatch rules see identical demand and weather.

## Equations
```
R      = E * w * s
K(n)   = n * H_fly * 60 / tau
N_att  = min(R, K)
S      = N_att * (C_ded * (1 - p_fb) - c_d)
dNPV   = -I + sum_t (S_t - F) / (1 + r)^t
```

## Integrity
- Settings and pass rules for the hypotheses were frozen and hashed before results
  (`results/audit/frozen_config_hashes.json`).
- Reference calculations were derived by hand and are tested.
- Deliberately planted faults must be caught by the tests.
- Headline numbers are recomputed from raw ledgers by a separate script.
- Every number in this folder and on the website is checked against the file it came from.

## Deviations
- Parsing rules for weather reports were tightened after a sample inspection and before the freeze.
- During the pilot, before main results, a parcel may join a van run only if every on-time promise already made for
  that run still holds. Frozen settings were unchanged.
- Delivery times are stored at full precision and a recomputation script was corrected; results did not move.

## Reproducing
Python `3.12` with `requirements.lock`; scripts in `scripts/` are named by stage letter and run in order.
Raw weather and road files are fetched by the scripts and are not redistributed.
"""

for name, text in (("findings", findings), ("limitations", limitations), ("methodology", methodology)):
    atomic_write(ROOT / "research" / f"{name}.md", text)
    print(name, len(text))
