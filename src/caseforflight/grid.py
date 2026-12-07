"""Closed-form urgent-only estimate (spec v0.3 §5, v1.1 §5). Badge: "Analytic estimate"."""
from __future__ import annotations

import itertools

import numpy as np

from . import config
from .lanes import Network
from .resources import Road
from .verdicts import ZERO_TOLERANCE

DAYS = 365


def selection_share(net: Network, road: Road, eligible_per_day: float) -> np.ndarray:
    """s_j: expected share of urgent arrivals for lane j that no batch departure can serve in time."""
    f = net.facilities
    per_hour = eligible_per_day / ((road.arrive_to - road.arrive_from) / 60.0)
    p = 1.0 - (1.0 - 1.0 / f) ** per_hour
    parcels = max(1.0, per_hour)
    arrivals = np.arange(road.arrive_from, road.arrive_to)
    slots = np.array(road.slots)
    idx = np.searchsorted(slots, arrivals, side="left")
    has = idx < len(slots)
    dep = slots[np.minimum(idx, len(slots) - 1)]
    wait = np.where(has, dep - arrivals, np.inf)
    cong = np.array([road.congestion(t) for t in dep])
    share = np.zeros(f)
    for j in range(f):
        others = [i for i in range(f) if i != j]
        for k in range(len(others) + 1):
            for subset in itertools.combinations(others, k):
                weight = p ** k * (1 - p) ** (len(others) - k)
                if weight == 0:
                    continue
                mask = (1 << j) + sum(1 << i for i in subset)
                order, reach, _, _ = net.tours[mask]
                pos = order.index(j)
                offset = (road.load_per_parcel * parcels + reach[pos] * cong
                          + road.stop_dwell * (pos + 1))
                share[j] += weight * float(np.mean(wait + offset > road.urgent_deadline))
    return share


def lane_quantities(net: Network, road: Road, c_time, c_km, share: np.ndarray,
                    detour: float, speed: float, turnaround: float) -> tuple:
    """(s, A, tau): mean selection share, avoided road cost and cycle time of selected parcels."""
    cong = road.mean_arrival_congestion()
    c_ded = 2 * net.lane_minutes * cong / 60.0 * c_time + 2 * net.lane_km * c_km
    tau = net.tau(detour, speed, turnaround)
    s = float(share.mean())
    weights = share / share.sum() if share.sum() > 0 else np.full(len(share), 1 / len(share))
    return s, float(weights @ c_ded), float(weights @ tau)


def evaluate(*, eligible_urgent, s, w, h_fly, w1, h1, avoided, c_d, p_fb, tau, n,
             unit_capex, hub_capex, fixed_opex, r, years, salvage_share=0.0) -> dict:
    """Vectorised annual volumes and incremental NPV. Year 1 uses the grounded calendar (w1, h1)."""
    e, n, r, years = np.asarray(eligible_urgent, float), np.asarray(n), np.asarray(r, float), np.asarray(years)
    g = avoided * (1 - np.asarray(p_fb)) - c_d                    # C_fb = C_ded
    k = n * np.asarray(h_fly) * 60.0 / tau
    k1 = n * np.asarray(h1) * 60.0 / tau
    requested = e * w * s
    attempts = np.minimum(requested, k)
    attempts1 = np.minimum(e * w1 * s, k1)
    saving, saving1 = attempts * g, attempts1 * g
    capex = np.where(n == 0, 0.0, n * np.asarray(unit_capex) + hub_capex)
    opex = np.where(n == 0, 0.0, fixed_opex)
    d1 = 1.0 / (1.0 + r)
    safe_r = np.where(r == 0, 1.0, r)
    annuity = np.where(r == 0, years, (1 - (1 + safe_r) ** (-years)) / safe_r)
    salvage = salvage_share * capex
    npv = (-capex + (saving1 - opex) * d1 + (saving - opex) * (annuity - d1)
           + salvage / (1 + r) ** years)
    npv = np.where(n == 0, 0.0, npv)
    with np.errstate(divide="ignore", invalid="ignore"):
        util = np.where(k > 0, attempts / np.where(k > 0, k, 1), 0.0)
        per_e = s * g * (w1 * d1 + w * (annuity - d1))
        need = capex + opex * annuity - salvage / (1 + r) ** years
        e_star = np.where((g > 0) & (per_e > 0) & (n > 0), need / np.where(per_e > 0, per_e, 1), np.nan)
        e_star = np.where(e_star * w * s <= k, e_star, np.nan)
    return {"dnpv": npv, "g": g, "attempts": attempts, "capacity": k,
            "overflow": requested - attempts, "util": util, "e_star": e_star, "saving": saving,
            "saving_year1": saving1}


def feasible(out: dict, max_util: float | None = None):
    limit = config.raw("verdicts")["analytic_max_utilisation"] if max_util is None else max_util
    return (out["util"] <= limit + 1e-12) & (out["attempts"] > 0)


def decide_arrays(dnpv: np.ndarray, ok: np.ndarray, capacities, axis: int) -> tuple:
    """Vectorised verdicts.decide along the capacity axis: (code 0/1/2, chosen n).

    code 0 = INVEST, 1 = NO_GAIN, 2 = NO_FEASIBLE_SERVICE.
    """
    caps = np.asarray(capacities)
    keep = caps > 0
    dnpv = np.moveaxis(dnpv, axis, -1)[..., keep]
    ok = np.moveaxis(ok, axis, -1)[..., keep]
    masked = np.where(ok, dnpv, -np.inf)
    best = masked.max(axis=-1)
    any_ok = ok.any(axis=-1)
    code = np.where(~any_ok, 2, np.where(best < ZERO_TOLERANCE, 1, 0)).astype(np.int8)
    near = masked >= best[..., None] - ZERO_TOLERANCE       # capacities are ascending: first = smallest
    n = np.where(code == 0, caps[keep][np.argmax(near, axis=-1)], 0)
    return code, n
