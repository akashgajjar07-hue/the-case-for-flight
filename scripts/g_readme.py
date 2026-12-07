"""Write README.md with every figure read from a result file and tagged for the claims checker."""
from caseforflight.checkpoint import ROOT, atomic_write
from caseforflight.claims import format_value, resolve

LIVE = "https://akashgajjar07-hue.github.io/the-case-for-flight/"


def n(ref: str, fmt: str = "int") -> str:
    return f"{format_value(resolve(ref), fmt)}<!--claim:result:{ref}|{fmt}-->"


V = "results/des/summary/verdicts.json#"
E = "results/exposure/summary/exposure.json#/stations/OMAL/conservative"

text = f"""# The Case for Flight

**When does the sky make business sense?** A decision screen for drone investment in light business-to-business
logistics, set in Abu Dhabi. It is allowed to answer *no*.

**[Open the interactive site]({LIVE})** · [Findings](research/findings.md) · [Method](research/methodology.md) ·
[Limitations](research/limitations.md)

![The decision screen](web/docs/screenshot.jpg)

Independent, AI-assisted research by Akash Gajjar. Not affiliated with any organisation mentioned.
Regulatory status: **Unknown**. Safety: **not assessed**.

## What was found

- **Compact urban lanes:** road wins. Investing won in {n(V + "/0/invest")} of {n(V + "/0/combinations")} simulated
  combinations under cautious weather limits.
- **Dispersed industrial lanes:** insufficient evidence. Investing won in {n(V + "/3/invest")} of
  {n(V + "/3/combinations")}, so it depends on facts a business would need to establish first.
- **Weather:** under cautious limits, Al Ain airport reports passed {n(E + "/pass_share", "pct0")} of daytime hours.
  Closures averaged {n(E + "/runs_observed/mean_run_h", "d1")} hours as recorded against
  {n(E + "/runs_permuted/mean_run_h", "d1")} with the same hours shuffled.
- **A prediction that failed:** clustered weather did not produce bigger fallback peaks in the simulation.

This is a partially empirical scenario study: weather and road geometry are real public data, while demand, costs and
drone performance are analyst assumptions.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.lock && pip install --no-deps -e .
python -m pytest
```

```bash
cd web && npm ci && npm run build && npm run preview
```

The scripts in `scripts/` rebuild the study in order of their stage letter (`a_` to `e_`). They download airport
reports and a road extract, which are not redistributed here.

## Layout

| Path | Contents |
|---|---|
| `config/` | Assumptions and rules, frozen and hashed before results |
| `src/caseforflight/` | Weather decoding, calendars, economics, simulation, verdicts, claims checker |
| `tests/` | Reference calculations, boundaries, invariants, reconciliation, planted faults |
| `results/` | Summary outputs that the site and documents quote |
| `research/` | Findings, limitations, method, sources, regulatory timeline |
| `web/` | The website |

## Licences

Code: MIT. Data and fonts: see [DATA_LICENSES.md](DATA_LICENSES.md). Road data © OpenStreetMap contributors.
"""
atomic_write(ROOT / "README.md", text)
print(len(text))
