# Findings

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
| Compact urban | cautious | 0<!--claim:result:results/des/summary/verdicts.json#/0/grounding_days|int--> | Road wins | 0<!--claim:result:results/des/summary/verdicts.json#/0/invest|int--> of 243<!--claim:result:results/des/summary/verdicts.json#/0/combinations|int--> |
| Compact urban | tolerant | 0<!--claim:result:results/des/summary/verdicts.json#/1/grounding_days|int--> | Road wins | 0<!--claim:result:results/des/summary/verdicts.json#/1/invest|int--> of 243<!--claim:result:results/des/summary/verdicts.json#/1/combinations|int--> |
| Compact urban | cautious | 122<!--claim:result:results/des/summary/verdicts.json#/2/grounding_days|int--> | Road wins | 0<!--claim:result:results/des/summary/verdicts.json#/2/invest|int--> of 243<!--claim:result:results/des/summary/verdicts.json#/2/combinations|int--> |
| Dispersed industrial | cautious | 0<!--claim:result:results/des/summary/verdicts.json#/3/grounding_days|int--> | Insufficient evidence | 6<!--claim:result:results/des/summary/verdicts.json#/3/invest|int--> of 243<!--claim:result:results/des/summary/verdicts.json#/3/combinations|int--> |
| Dispersed industrial | tolerant | 0<!--claim:result:results/des/summary/verdicts.json#/4/grounding_days|int--> | Insufficient evidence | 15<!--claim:result:results/des/summary/verdicts.json#/4/invest|int--> of 243<!--claim:result:results/des/summary/verdicts.json#/4/combinations|int--> |
| Dispersed industrial | cautious | 122<!--claim:result:results/des/summary/verdicts.json#/5/grounding_days|int--> | Insufficient evidence | 5<!--claim:result:results/des/summary/verdicts.json#/5/invest|int--> of 243<!--claim:result:results/des/summary/verdicts.json#/5/combinations|int--> |

At middle values of price, fixed cost, cost of capital and horizon, with 60<!--claim:result:results/des/summary/verdicts.json#/0/base_case/demand|int--> parcels a day:

- Compact urban, cautious limits, grounding case 0<!--claim:result:results/des/summary/verdicts.json#/0/grounding_days|int-->: buy no drones. The best punctual option was still worth −AED 762k<!--claim:result:results/des/summary/verdicts.json#/0/base_case/best_option/dnpv|aedk--> against road.
- Compact urban, tolerant limits, grounding case 0<!--claim:result:results/des/summary/verdicts.json#/1/grounding_days|int-->: buy no drones. The best punctual option was still worth −AED 758k<!--claim:result:results/des/summary/verdicts.json#/1/base_case/best_option/dnpv|aedk--> against road.
- Compact urban, cautious limits, grounding case 122<!--claim:result:results/des/summary/verdicts.json#/2/grounding_days|int-->: buy no drones. The best punctual option was still worth −AED 762k<!--claim:result:results/des/summary/verdicts.json#/2/base_case/best_option/dnpv|aedk--> against road.
- Dispersed industrial, cautious limits, grounding case 0<!--claim:result:results/des/summary/verdicts.json#/3/grounding_days|int-->: buy no drones. The best punctual option was still worth −AED 450k<!--claim:result:results/des/summary/verdicts.json#/3/base_case/best_option/dnpv|aedk--> against road.
- Dispersed industrial, tolerant limits, grounding case 0<!--claim:result:results/des/summary/verdicts.json#/4/grounding_days|int-->: buy no drones. The best punctual option was still worth −AED 270k<!--claim:result:results/des/summary/verdicts.json#/4/base_case/best_option/dnpv|aedk--> against road.
- Dispersed industrial, cautious limits, grounding case 122<!--claim:result:results/des/summary/verdicts.json#/5/grounding_days|int-->: buy no drones. The best punctual option was still worth −AED 473k<!--claim:result:results/des/summary/verdicts.json#/5/base_case/best_option/dnpv|aedk--> against road.

## Closed-form grid verdicts

The grid is wider than the simulation (including volumes and unit costs the simulation did not run), so every group
mixes winning and losing combinations.

| Network | Weather limits | Grounding (days) | Verdict | Share of combinations where investing wins |
|---|---|---|---|---|
| Compact urban | cautious | 0<!--claim:result:results/grid/summary/groups.json#/0/grounding_days|int--> | Insufficient evidence | 3.3%<!--claim:result:results/grid/summary/groups.json#/0/invest_share|pct1--> |
| Compact urban | cautious | 30<!--claim:result:results/grid/summary/groups.json#/1/grounding_days|int--> | Insufficient evidence | 3.2%<!--claim:result:results/grid/summary/groups.json#/1/invest_share|pct1--> |
| Compact urban | cautious | 122<!--claim:result:results/grid/summary/groups.json#/2/grounding_days|int--> | Insufficient evidence | 3.0%<!--claim:result:results/grid/summary/groups.json#/2/invest_share|pct1--> |
| Compact urban | cautious | 186<!--claim:result:results/grid/summary/groups.json#/3/grounding_days|int--> | Insufficient evidence | 2.9%<!--claim:result:results/grid/summary/groups.json#/3/invest_share|pct1--> |
| Compact urban | tolerant | 0<!--claim:result:results/grid/summary/groups.json#/4/grounding_days|int--> | Insufficient evidence | 4.7%<!--claim:result:results/grid/summary/groups.json#/4/invest_share|pct1--> |
| Compact urban | tolerant | 30<!--claim:result:results/grid/summary/groups.json#/5/grounding_days|int--> | Insufficient evidence | 4.6%<!--claim:result:results/grid/summary/groups.json#/5/invest_share|pct1--> |
| Compact urban | tolerant | 122<!--claim:result:results/grid/summary/groups.json#/6/grounding_days|int--> | Insufficient evidence | 4.2%<!--claim:result:results/grid/summary/groups.json#/6/invest_share|pct1--> |
| Compact urban | tolerant | 186<!--claim:result:results/grid/summary/groups.json#/7/grounding_days|int--> | Insufficient evidence | 4.0%<!--claim:result:results/grid/summary/groups.json#/7/invest_share|pct1--> |
| Dispersed industrial | cautious | 0<!--claim:result:results/grid/summary/groups.json#/8/grounding_days|int--> | Insufficient evidence | 10.4%<!--claim:result:results/grid/summary/groups.json#/8/invest_share|pct1--> |
| Dispersed industrial | cautious | 30<!--claim:result:results/grid/summary/groups.json#/9/grounding_days|int--> | Insufficient evidence | 10.1%<!--claim:result:results/grid/summary/groups.json#/9/invest_share|pct1--> |
| Dispersed industrial | cautious | 122<!--claim:result:results/grid/summary/groups.json#/10/grounding_days|int--> | Insufficient evidence | 9.5%<!--claim:result:results/grid/summary/groups.json#/10/invest_share|pct1--> |
| Dispersed industrial | cautious | 186<!--claim:result:results/grid/summary/groups.json#/11/grounding_days|int--> | Insufficient evidence | 9.2%<!--claim:result:results/grid/summary/groups.json#/11/invest_share|pct1--> |
| Dispersed industrial | tolerant | 0<!--claim:result:results/grid/summary/groups.json#/12/grounding_days|int--> | Insufficient evidence | 15.4%<!--claim:result:results/grid/summary/groups.json#/12/invest_share|pct1--> |
| Dispersed industrial | tolerant | 30<!--claim:result:results/grid/summary/groups.json#/13/grounding_days|int--> | Insufficient evidence | 15.1%<!--claim:result:results/grid/summary/groups.json#/13/invest_share|pct1--> |
| Dispersed industrial | tolerant | 122<!--claim:result:results/grid/summary/groups.json#/14/grounding_days|int--> | Insufficient evidence | 14.1%<!--claim:result:results/grid/summary/groups.json#/14/invest_share|pct1--> |
| Dispersed industrial | tolerant | 186<!--claim:result:results/grid/summary/groups.json#/15/grounding_days|int--> | Insufficient evidence | 13.4%<!--claim:result:results/grid/summary/groups.json#/15/invest_share|pct1--> |

## Pre-registered hypotheses

- **H1** (diverting a parcel from a van that still runs never pays): supported. This is true by
  construction of the tested ranges, so it is a check on the arithmetic rather than a discovery. The best case still
  lost −3.19<!--claim:result:results/grid/summary/hypotheses_analytic.json#/H1/best_case_saving_aed|d2--> AED a parcel.
- **H2** (break-even volume depends strongly on road cost, fixed cost and weather limits): supported.
- **H3** (real clustered weather gives bigger fallback peaks than shuffled weather): **not supported**.
  Across 36<!--claim:result:results/des/summary/hypotheses_des.json#/H3/cells|int--> matched cases the interval was below zero in 30<!--claim:result:results/des/summary/hypotheses_des.json#/H3/ci_below_zero|int-->, above zero in
  0<!--claim:result:results/des/summary/hypotheses_des.json#/H3/ci_above_zero|int--> and included zero in 6<!--claim:result:results/des/summary/hypotheses_des.json#/H3/ci_includes_zero|int-->. The mean difference in busy-day
  fallback trips (recorded minus shuffled) was −2.37<!--claim:result:results/des/summary/hypotheses_des.json#/H3/mean_diff|d2-->. The dispatcher assumes the last hour's
  weather persists; shuffled weather breaks that assumption more often, so this result depends on that rule.
- **H4** (the long grounding scenario reverses every marginal investment): **not supported**. It reversed
  90.3%<!--claim:result:results/grid/summary/hypotheses_analytic.json#/H4/reversed_share|pct1--> of 9,378<!--claim:result:results/grid/summary/hypotheses_analytic.json#/H4/marginal_rows|int--> marginal combinations.
- **H5** (a cost-aware dispatch rule beats both simpler rules): **mixed**. It held in
  1<!--claim:result:results/des/summary/hypotheses_des.json#/H5/cells_holding|int--> of 18<!--claim:result:results/des/summary/hypotheses_des.json#/H5/cells|int--> cases. Sending only urgent parcels the van would miss was cheaper
  than the cost-aware rule in 16<!--claim:result:results/des/summary/hypotheses_des.json#/H5/p3_cheaper_than_p2|int--> cases; the reverse in 2<!--claim:result:results/des/summary/hypotheses_des.json#/H5/p2_cheaper_than_p3|int-->.
  A diagnostic reading of the ledgers: the cost-aware rule judges one parcel at a time and often books a courier
  rather than start a new van run, which uses up couriers needed later. The rule was fixed in advance and not tuned.

## Weather exposure

Share of daytime operating hours passing each research envelope, and the average length of a closure as recorded and
with the same hours shuffled across days.

| Station | Limits | Hours passing | Closure, recorded (h) | Closure, shuffled (h) |
|---|---|---|---|---|
| OMAA | cautious | 75.9%<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAA/conservative/pass_share|pct1--> | 4.6<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAA/conservative/runs_observed/mean_run_h|d1--> | 1.7<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAA/conservative/runs_permuted/mean_run_h|d1--> |
| OMAA | tolerant | 98.3%<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAA/permissive/pass_share|pct1--> | 2.2<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAA/permissive/runs_observed/mean_run_h|d1--> | 1.1<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAA/permissive/runs_permuted/mean_run_h|d1--> |
| OMAL | cautious | 68.6%<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAL/conservative/pass_share|pct1--> | 5.9<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAL/conservative/runs_observed/mean_run_h|d1--> | 2.4<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAL/conservative/runs_permuted/mean_run_h|d1--> |
| OMAL | tolerant | 97.5%<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAL/permissive/pass_share|pct1--> | 2.7<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAL/permissive/runs_observed/mean_run_h|d1--> | 1.1<!--claim:result:results/exposure/summary/exposure.json#/stations/OMAL/permissive/runs_permuted/mean_run_h|d1--> |

Closures cluster. Heat was the most common reason under cautious limits.

## Closed form against simulation

The closed-form estimate is optimistic. For example, for compact urban lanes at the lowest demand it expects
105<!--claim:result:results/des/summary/gap.json#/0/analytic_attempts|int--> drone attempts a year where the simulation made
29<!--claim:result:results/des/summary/gap.json#/0/simulated_attempts|int-->: most urgent parcels can still catch a van or courier in time.

## Road operating rules

One change at a time to road rules, at 60<!--claim:result:results/des/summary/verdicts.json#/0/base_case/demand|int--> parcels a day, middle prices. Outcomes where investing
wins: 0<!--claim:result:results/des/summary/sensitivity_des.json#/invest_variants|int--> of 36<!--claim:result:results/des/summary/sensitivity_des.json#/variants|int-->.

| Network | Rule changed | Setting | Outcome | Best running-cost saving a year |
|---|---|---|---|---|
| Compact urban | Middle settings | `base` | road | AED 2k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/0/best_saving_aed|aedk--> |
| Compact urban | Number of scheduled vans | `1` | road | AED 7k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/1/best_saving_aed|aedk--> |
| Compact urban | Number of scheduled vans | `3` | road | AED 2k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/2/best_saving_aed|aedk--> |
| Compact urban | Parcels a van can carry | `15` | road | AED 2k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/3/best_saving_aed|aedk--> |
| Compact urban | Parcels a van can carry | `60` | road | AED 2k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/4/best_saving_aed|aedk--> |
| Compact urban | Minutes between van departures | `30` | road | AED 397<!--claim:result:results/des/summary/sensitivity_des.json#/rows/5/best_saving_aed|aedk--> |
| Compact urban | Minutes between van departures | `120` | road | AED 9k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/6/best_saving_aed|aedk--> |
| Compact urban | Couriers available | `1` | road | AED 2k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/7/best_saving_aed|aedk--> |
| Compact urban | Couriers available | `4` | road | AED 2k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/8/best_saving_aed|aedk--> |
| Compact urban | Courier dispatch delay | `5` | road | AED 2k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/9/best_saving_aed|aedk--> |
| Compact urban | Courier dispatch delay | `30` | road | AED 2k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/10/best_saving_aed|aedk--> |
| Compact urban | Urgent deadline | `60` | road | AED 9k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/11/best_saving_aed|aedk--> |
| Compact urban | Urgent deadline | `120` | road | AED 62<!--claim:result:results/des/summary/sensitivity_des.json#/rows/12/best_saving_aed|aedk--> |
| Compact urban | Recovery time after an aborted flight | `10` | road | AED 2k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/13/best_saving_aed|aedk--> |
| Compact urban | Recovery time after an aborted flight | `40` | road | AED 2k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/14/best_saving_aed|aedk--> |
| Compact urban | Traffic congestion | `0.0` | road | AED 312<!--claim:result:results/des/summary/sensitivity_des.json#/rows/15/best_saving_aed|aedk--> |
| Compact urban | Traffic congestion | `1.875` | road | AED 4k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/16/best_saving_aed|aedk--> |
| Compact urban | Vans run even when empty | `runs_anyway` | road | AED 2k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/17/best_saving_aed|aedk--> |
| Dispersed industrial | Middle settings | `base` | road | AED 109k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/18/best_saving_aed|aedk--> |
| Dispersed industrial | Number of scheduled vans | `1` | road | AED 20k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/19/best_saving_aed|aedk--> |
| Dispersed industrial | Number of scheduled vans | `3` | road | AED 89k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/20/best_saving_aed|aedk--> |
| Dispersed industrial | Parcels a van can carry | `15` | road | AED 109k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/21/best_saving_aed|aedk--> |
| Dispersed industrial | Parcels a van can carry | `60` | road | AED 109k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/22/best_saving_aed|aedk--> |
| Dispersed industrial | Minutes between van departures | `30` | road | AED 105k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/23/best_saving_aed|aedk--> |
| Dispersed industrial | Minutes between van departures | `120` | road | AED 113k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/24/best_saving_aed|aedk--> |
| Dispersed industrial | Couriers available | `1` | road | AED 66k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/25/best_saving_aed|aedk--> |
| Dispersed industrial | Couriers available | `4` | road | AED 124k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/26/best_saving_aed|aedk--> |
| Dispersed industrial | Courier dispatch delay | `5` | road | AED 115k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/27/best_saving_aed|aedk--> |
| Dispersed industrial | Courier dispatch delay | `30` | road | AED 97k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/28/best_saving_aed|aedk--> |
| Dispersed industrial | Urgent deadline | `60` | road | AED 127k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/29/best_saving_aed|aedk--> |
| Dispersed industrial | Urgent deadline | `120` | road | AED 79k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/30/best_saving_aed|aedk--> |
| Dispersed industrial | Recovery time after an aborted flight | `10` | road | AED 108k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/31/best_saving_aed|aedk--> |
| Dispersed industrial | Recovery time after an aborted flight | `40` | road | AED 109k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/32/best_saving_aed|aedk--> |
| Dispersed industrial | Traffic congestion | `0.0` | road | AED 89k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/33/best_saving_aed|aedk--> |
| Dispersed industrial | Traffic congestion | `1.875` | road | AED 97k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/34/best_saving_aed|aedk--> |
| Dispersed industrial | Vans run even when empty | `runs_anyway` | road | AED 109k<!--claim:result:results/des/summary/sensitivity_des.json#/rows/35/best_saving_aed|aedk--> |

## What this does not say

It does not say drones never pay, that any flight would be permitted, or that any flight would be safe. Regulatory
status is Unknown and safety was not assessed. See [limitations](limitations.md).
