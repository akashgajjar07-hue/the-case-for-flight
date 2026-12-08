# Atmosphere redesign: release report

**Status: not published.** The redesign is complete on a local branch and waits for the owner's approval. The live site
is unchanged.

## What was built

Six pages (Home, Inside the Drone, Decision Lab, Weather and Risk, A Day in the Network, Evidence), a printable summary,
and a redirect from the old Method address. Research results are unchanged; no simulation was re-run.

## Checks

Lab checks on one Mac. Details of each figure are in the test scripts under `web/`.

| Check | Result |
|---|---|
| Build, research tests, browser tests in Chromium and WebKit | pass; `92` browser tests, `6` engine-specific skips |
| Every displayed research number traced to its data file | pass |
| Charts match their data and controls (`2,592` combinations) | pass |
| Accessibility scan, touch targets, reduced motion, 3D fallback | no serious issues found |
| Privacy audit of tracked files and history | pass |
| First load per page | at most `204` KB; the 3D page about `1.8` MB once opened |
| Home largest paint and layout shift | between `0.9` and `1.8` seconds across runs; no shift |
| Plain English (Flesch reading ease, narrative paragraphs) | `63` or higher on every page |

## Research statements

Headlines come from the verified research-check file. The courier costing convention is the original specification's;
the limited pilot of an alternative is described on the Evidence page. Permission to operate: Unknown. Safety: Not
assessed. Range, battery and payload were not modelled. A weekdays-only check was not run.

## Not tested

A real phone or desktop Safari, screen readers, human comprehension, and independent review. Visual scores were given by
the AI that built the pages and are not independent approval.

## Limitations

- The dispatch replay covers one exported day and shows no per-parcel cost.
- Some line illustrations are plainer than the concept artwork.
- Timeline bars on the dispatch page are small; the parcel squares offer the same selection at full size.
