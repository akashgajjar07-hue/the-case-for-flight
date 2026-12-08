# Atmosphere redesign: release report

**Status: not published.** The redesign and the explainability changes are complete on the branch `redesign/atmosphere`
and wait for the owner's authorisation. The live site is unchanged.

## Links and commands

- Live site: https://akashgajjar07-hue.github.io/the-case-for-flight/
- Repository: https://github.com/akashgajjar07-hue/the-case-for-flight
- Release commit: not yet created.
- Rollback tag, to be created at release: `pre-atmosphere-20261208` on `815e5e9`.
- Local preview, from the repository: `cd web && npm ci && npm run build && npm run preview`

Rollback, if a release has to be undone. It reverses the fix commits and then the merge, without rewriting history:

```
git switch main && git pull --ff-only
git log --first-parent --oneline pre-atmosphere-20261208..main
git revert --no-edit <each later release fix, newest first>
git revert --no-edit -m 1 <release merge commit>
git diff --stat pre-atmosphere-20261208
git push origin main
```

The last diff should be empty. If it lists work unrelated to this release, that work stays.

## What was built

Six pages (Home, Inside the Drone, Decision Lab, Weather and Risk, A Day in the Network, Evidence), a printable summary,
and a redirect from the old Method address. Research results are unchanged; no simulation was re-run.

## Changes in the final run

- Home: the guessing game is gone. A road plan and a drone plan sit side by side, for an ordinary route and a courier.
- Weather: an annotated month-by-hour grid with month totals; grouped against spread-out closures; the full year view
  behind one disclosure. Month totals are a new aggregation of the same frozen hourly records.
- Decision Lab: states what is counted; zero parcels shows no verdict; capacity and service-test wording corrected.
- Network: the replay shows nothing later than its clock; whole-day delivery bars; one line per dispatch plan.
- Small items: aircraft headline; Home findings readable without JavaScript; Evidence corrections list updated.
- Build workflow: removed a browser step for a test project that no longer exists.

## Verification log

| Item | Value | Source |
|---|---|---|
| Parcel example | AED `2`, `60`, `18`, one in `12`, `23`; `21` more or `37` saved | `config/illustrative_constants.yml` |
| Shuffle | days swapped within year, month and hour of day | `src/caseforflight/permute.py` |
| Closed spell | run of closed daytime hours, carried over the night; missing report is closed | `scripts/b_build_exposure.py` |
| Hours inside limits | `75.9`%, `68.6`%, `98.3`%, `97.5`% | `web/public/data/atmos/gate1.json` |
| Mean spell, recorded against shuffled | `4.6` / `1.7` h and `5.9` / `2.4` h | same file |
| Matched cases | `30` fewer, `0` more, `6` unclear, of `36` | same file |
| Scenarios per answer | `729`, three settings of six inputs | `web/public/data/decide.json` |
| No-fly stress | `8,469` of `9,378` cases with a small gain | `scripts/c_run_grid.py` |
| Replay outcomes (on time, late, undelivered) | `59/1/0`, `52/8/0`, `47/10/3`, `59/1/0` | `web/public/data/replay.json` |

**Corrected:** the "less punctual" label (it also covered plans failing on undelivered parcels); the no-fly strip, which
shaded from January although the model starts in March. **Blocked claims needing a re-run:** none.

## Checks

Automated lab checks on one local machine.

| Gate | Result |
|---|---|
| G1 build, research tests, browser tests (Chromium, WebKit), console | pass; `104` browser tests, `6` engine-specific skips; `6` unit tests |
| G2 every displayed research number traced to its data file | pass |
| G3 chart geometry, dot and bar counts, label collisions, rapid toggling | pass |
| G4 pointer, touch emulation and keyboard; `2,592` Decision Lab combinations | pass |
| G5 layout at phone, tablet and desktop widths; artwork density; internal links | pass; `28` links |
| G6 accessibility scan, touch targets, reduced motion, pause, 3D fallback | no serious issues found |
| G7 key text without JavaScript; motion recordings | pass; six recordings made |
| G8 copy: plain words, no placeholders, reading ease | pass; Flesch `64` or higher on every page |
| G8 visual review | self-scored `4` or higher; not independent |
| G9 privacy audit and secret scan since the published commit | pass |
| G10 page weight and lab performance | first load at most `204` KB; 3D page about `1.8` MB once opened; performance `100` |

The CI workflow runs on Linux only after a push to the main branch, so its result is not yet known.

## Research statements

Headlines come from the verified research-check file. The courier costing convention is the original specification's;
the limited pilot of an alternative is described on the Evidence page. Permission to operate: Unknown. Safety: Not
assessed. Range, battery and payload were not modelled. A weekdays-only check was not run.

## Pending owner tasks

- A real-device test on an iPhone with Safari and on an Android phone.
- A three-person comprehension check: "When does a drone save money?", "Is real weather worse than a shuffled year with
  the same seasons?" and "What would you tell a planner to do?"
- Screen-reader and independent review.

## Limitations

- The dispatch replay covers one exported day and shows no per-parcel cost.
- Some line illustrations are plainer than the concept artwork.
- On phones the weather grid shows colour only; month totals and the extreme cells are written out.
- Timeline bars on the dispatch page are small; the parcel squares offer the same selection at full size.
