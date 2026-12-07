# Methodology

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
