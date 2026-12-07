# Limitations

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
