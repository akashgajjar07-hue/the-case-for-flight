# Research checks before the redesign shows numbers

Version `gate1-2026-12-08`. The original results are unchanged. Figures in code spans are written from result files by
`scripts/atmos_gate1_checks.py`.

## Road time cost

The specification prices a courier trip as driving time and distance, and prices loading and stop time for scheduled vans
through the per-parcel handling charge. The simulation follows that, so this is not treated as a coding error. It is still
a choice: courier handover and waiting time are not charged.

Tested by also charging handover, or waiting and handover:

- No simulated or calculated group verdict changed.
- City network: `0` of `243` combinations favoured drones under every rule.
- Industrial network combinations favouring drones, out of `243`:
  - specified rule: cautious limits `6`, tolerant limits `15`, cautious with no-fly stress `5`
  - plus handover: cautious limits `8`, tolerant limits `15`, cautious with no-fly stress `6`
  - plus waiting and handover: cautious limits `12`, tolerant limits `24`, cautious with no-fly stress `10`
- The comparison of the two dispatch rules was unchanged (`16` of
  `18`).

Alternative counts reprice urgent-only and drone-first exactly; the cost-aware rule would need a rerun, so alternative industrial counts could be higher.

## Industrial investment cases and distance

Drones flew `8` of `8` lanes in the favourable cases. One way, minimum to
maximum: road `12.8` to `30.1` km, straight line
`6.9` to `21.7` km. Aircraft range, battery endurance and
payload were not modelled.

## Falling savings at high volume (industrial, urgent-only, four drones)

| Parcels a day | Courier trips avoided | Drone attempts | Road cost saved (AED) | Drone running cost (AED) | Net (AED) | Urgent on time |
|---|---|---|---|---|---|---|
| `30` | `503` | `594` | `49,668` | `10,688` | `38,980` | `99% → 100%` |
| `60` | `1,624` | `2,115` | `151,009` | `38,075` | `112,934` | `88% → 95%` |
| `120` | `1,200` | `5,441` | `121,254` | `97,932` | `23,323` | `32% → 73%` |

At the highest volume the road-only operation can no longer keep up. Drones make far more attempts than the courier trips
they remove, so many flights rescue punctuality rather than save a paid trip. Lateness is not priced in running cost. This is a service gain, not a bug.

## Other checks

- Removed: the old flip ranking, and the old explanation of the backup-trip result.
- Replay: parcel numbers, arrival times and deadlines match across all dispatch rules.
- Weather: a full-year calendar was exported from the retained hourly records, with leap years complete and the shuffled
  view keeping exactly the same hours.
- Not run: the weekdays-only check. Regulatory status: Unknown. Safety: not assessed.
- Source tags in the dated timeline were not re-verified at the publisher in this run.
