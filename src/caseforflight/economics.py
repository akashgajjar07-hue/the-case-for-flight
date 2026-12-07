"""Pure economics (spec v0.3 §5, corrected by v1.1 §5)."""
from __future__ import annotations

from dataclasses import dataclass

DAYS_PER_YEAR = 365


def crf(r: float, years: int) -> float:
    """Capital recovery factor; 1/T at a zero rate."""
    if r == 0:
        return 1.0 / years
    growth = (1.0 + r) ** years
    return r * growth / (growth - 1.0)


def annuity_factor(r: float, years: int) -> float:
    return 1.0 / crf(r, years)


def investment(n: int, unit_capex: float, hub_capex: float) -> float:
    return 0.0 if n == 0 else n * unit_capex + hub_capex


def annual_fixed(n: int, capex: float, fixed_opex: float, r: float, years: int,
                 salvage: float = 0.0) -> float:
    """Equivalent annual cost F(n). Zero for n = 0 by definition."""
    if n == 0:
        return 0.0
    return (capex - salvage / (1 + r) ** years) * crf(r, years) + fixed_opex


def expected_drone_cost(c_d: float, p_fb: float, c_fb: float) -> float:
    """Every attempt pays c_d; every fallback pays C_fb."""
    return c_d + p_fb * c_fb


def net_saving(avoided: float, c_d: float, p_fb: float, c_fb: float) -> float:
    return avoided - expected_drone_cost(c_d, p_fb, c_fb)


@dataclass(frozen=True)
class Volume:
    requested: float
    attempts: float
    completions: float
    fallbacks: float
    overflow: float
    capacity: float
    utilisation: float


def capacity(n: int, h_fly: float, tau_min: float) -> float:
    return n * h_fly * 60.0 / tau_min


def volume_chain(e: float, w: float, s: float, k: float, p_fb: float) -> Volume:
    """E -> R = E*w*s -> N_att = min(R, K). Availability enters w and K once each."""
    requested = e * w * s
    attempts = min(requested, k)
    return Volume(
        requested=requested,
        attempts=attempts,
        completions=attempts * (1 - p_fb),
        fallbacks=attempts * p_fb,
        overflow=requested - attempts,
        capacity=k,
        utilisation=0.0 if k == 0 else attempts / k,
    )


def batch_avoided_cost(parcels: int, diverted: int, c_batch: float, h: float,
                       empty_policy: str = "cancel") -> float:
    """Road cost avoided by diverting parcels from one departure (spec §5.1)."""
    if not 0 <= diverted <= parcels:
        raise ValueError("diverted must be within the load")
    saved = diverted * h
    if parcels and diverted == parcels and empty_policy == "cancel":
        saved += c_batch
    return saved


def delta_npv(n: int, capex: float, fixed_opex: float, r: float, years: int,
              savings, salvage: float = 0.0) -> float:
    """Incremental NPV vs road only. `savings` is one annual figure or a list per year."""
    if n == 0:
        return 0.0
    per_year = list(savings) if hasattr(savings, "__len__") else [savings] * years
    pv = sum((per_year[t - 1] - fixed_opex) / (1 + r) ** t for t in range(1, years + 1))
    return -capex + pv + salvage / (1 + r) ** years


def grounding_shortcut(annual_saving: float, years: int, days: int) -> list[float]:
    """FIXTURE-ONLY shortcut assuming grounding is uniform and independent of weather (F8).

    Model runs never use this: they take availability from one combined calendar (v1.1 §5.1).
    """
    return [annual_saving * (1 - days / DAYS_PER_YEAR)] + [annual_saving] * (years - 1)


def break_even_e(fixed: float, w: float, s: float, g: float, k: float | None = None) -> float | None:
    """Break-even eligible opportunities per year, or None if none is finite and feasible."""
    if g <= 0 or w <= 0 or s <= 0:
        return None
    e_star = fixed / (w * s * g)
    if k is not None and e_star * w * s > k:
        return None
    return e_star
