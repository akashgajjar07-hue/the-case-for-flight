"""Heap-based, minute-resolution discrete-event simulation (spec v0.3 §4.5, §5.8). Badge: "Simulated"."""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

import numpy as np

from .costs import CostLedger, minutes_after, overtime_premium
from .demand import Demand
from .lanes import Network
from .policies import Option, choose
from .resources import Road

ARRIVE, LAUNCH, FALLBACK, DEPART = 0, 1, 2, 3          # order of simultaneous events
MODES = ("batch", "dedicated", "drone", "fallback")
DAY = 1440


@dataclass(frozen=True)
class Params:
    c_time: float
    c_km: float
    h: float
    c_d: float
    p_fb: float
    detour: float
    speed: float
    turnaround: float
    lam: float = 20.0
    deterministic_fail_every: int = 0       # F18 only
    road_kg_per_km: float = 0.23
    drone_kg_per_km: float = 0.025
    courier_extra_min: float = 0.0          # Gate 1 test only: courier minutes charged beyond driving


@dataclass
class Result:
    ledger: CostLedger
    shipments: dict
    daily: dict
    resources: list = field(default_factory=list)
    summary: dict = field(default_factory=dict)


class DaySim:
    def __init__(self, sim: "Simulation", day: int):
        self.s, self.day = sim, day
        road = sim.road
        self.vans = [0.0] * road.vans
        self.couriers = [0.0] * road.couriers
        self.drones = [0.0] * sim.n
        self.loads: dict[int, list[int]] = {slot: [] for slot in road.slots}
        self.heap: list = []
        self.seq = 0
        self.trips = 0

    def push(self, time, kind, data):
        self.seq += 1
        heapq.heappush(self.heap, (time, kind, self.seq, data))

    # ---------- options ----------
    def tour(self, parcels, slot):
        """Delivery time per parcel, vehicle-busy minutes and drive cost of one departure."""
        s = self.s
        lanes = s.demand.lane
        mask = 0
        for i in parcels:
            mask |= 1 << int(lanes[i])
        order, reach, total, km = s.net.tours[mask]
        cong = s.road.congestion(slot)
        loading = s.road.load_per_parcel * len(parcels)
        at = {lane: slot + loading + reach[k] * cong + s.road.stop_dwell * (k + 1)
              for k, lane in enumerate(order)}
        duration = loading + total * cong + s.road.stop_dwell * len(order)
        drive_cost = total * cong / 60.0 * s.p.c_time + km * s.p.c_km
        return {i: at[int(lanes[i])] for i in parcels}, duration, drive_cost, km

    def keeps_promises(self, load, i, slot):
        """Joining must not make a parcel already on this departure late (strong road baseline)."""
        if not load:
            return True
        before = self.tour(load, slot)[0]
        after = self.tour(load + [i], slot)[0]
        return all(after[p] <= self.deadline(p) for p in load if before[p] <= self.deadline(p))

    def batch_option(self, i, now, deadline):
        s = self.s
        free = sorted(self.vans)
        if not free:
            return None
        for slot in s.road.slots:
            load = self.loads[slot]
            if slot < now:
                continue
            ready = free[0] <= slot
            if ready and len(load) < s.road.capacity and self.keeps_promises(load, i, slot):
                at, duration, _, _ = self.tour(load + [i], slot)
                if slot + duration > s.road.hard_stop:
                    return None
                cost = s.p.h
                if not load:
                    _, _, drive, _ = self.tour([i], slot)
                    cost += drive
                return Option("batch", at[i], at[i] <= deadline, cost, slot=slot)
            if ready and load:                       # a departure we cannot join still commits a van
                _, duration, _, _ = self.tour(load, slot)
                free[0] = slot + duration
                free.sort()
        return None

    def courier_trip(self, i, now):
        """(courier index, assigned, depart, deliver, back, base cost) or None past the hard stop."""
        s = self.s
        if not self.couriers:
            return None
        c = min(range(len(self.couriers)), key=self.couriers.__getitem__)
        assigned = max(now, self.couriers[c])
        depart = assigned + s.road.lag
        cong = s.road.congestion(depart)
        lane = int(s.demand.lane[i])
        out, back = s.net.minutes[0, lane + 1] * cong, s.net.minutes[lane + 1, 0] * cong
        deliver = depart + out
        end = deliver + s.road.handover + back
        if end > s.road.hard_stop:
            return None
        base = (out + back + s.p.courier_extra_min) / 60.0 * s.p.c_time + (s.net.km[0, lane + 1] + s.net.km[lane + 1, 0]) * s.p.c_km
        return c, assigned, depart, deliver, end, base

    def courier_cost(self, trip):
        s = self.s
        _, assigned, _, _, end, base = trip
        return base + overtime_premium(s.p.c_time, minutes_after(assigned, end), s.road.premium_factor)

    def dedicated_option(self, i, now, deadline):
        trip = self.courier_trip(i, now)
        if trip is None:
            return None
        return Option("dedicated", trip[3], trip[3] <= deadline, self.courier_cost(trip))

    def gate_open(self, time):
        """Persistence: only the hour that has already ended is visible."""
        s = self.s
        if s.grounded[self.day] or time >= s.road.op_to or time < s.road.op_from:
            return False
        return s.states[self.day, int(time // 60) - 1] == 1

    def drone_option(self, i, now, deadline):
        s = self.s
        if not self.drones or not self.gate_open(now):
            return None
        u = min(range(len(self.drones)), key=self.drones.__getitem__)
        launch = max(now, self.drones[u])
        deliver = launch + s.fly[int(s.demand.lane[i])]
        if launch >= s.road.op_to or deliver > deadline:
            return None
        p_late = 0.0
        if s.policy == "P2":
            trip = self.courier_trip(i, launch + s.road.abort_recovery)
            p_late = s.p.p_fb * (0.0 if trip and trip[3] <= deadline else 1.0)
            fb_cost = self.courier_cost(trip) if trip else s.c_ded[int(s.demand.lane[i])]
        else:
            fb_cost = 0.0
        return Option("drone", deliver, True, s.p.c_d + s.p.p_fb * fb_cost, p_late, unit=u, launch=launch)

    # ---------- actions ----------
    def deadline(self, i):
        road = self.s.road
        arrive = self.s.demand.arrive[i]
        if self.s.demand.urgent[i]:
            return arrive + road.urgent_deadline
        return min(arrive + road.standard_deadline, road.standard_cap)

    def route(self, i, now, policy):
        s = self.s
        deadline = self.deadline(i)
        batch = self.batch_option(i, now, deadline)
        dedicated = None
        if policy == "P2" or not (batch and batch.feasible):
            dedicated = self.dedicated_option(i, now, deadline)
        drone = self.drone_option(i, now, deadline) if policy != "P0" else None
        option, reason = choose(policy, bool(s.demand.urgent[i]), batch, dedicated, drone, s.p.lam)
        s.reason[i] = s.reason[i] + ";" + reason if s.reason[i] else reason
        if option is None:
            return                                   # stays undelivered: failed_not_dispatched
        if option.mode == "batch":
            self.loads[option.slot].append(i)
        elif option.mode == "dedicated":
            self.send_courier(i, now, "dedicated_trip")
        else:
            self.drones[option.unit] = option.launch + s.tau[int(s.demand.lane[i])]
            if option.launch <= now:
                self.launch(i, option.unit, now)
            else:
                self.push(option.launch, LAUNCH, (i, option.unit))

    def trip_id(self):
        self.trips += 1
        return f"d{self.day}t{self.trips}"

    def send_courier(self, i, now, kind):
        s = self.s
        trip = self.courier_trip(i, now)
        if trip is None:
            return
        c, assigned, depart, deliver, end, base = trip
        self.couriers[c] = end
        tid = self.trip_id()
        s.ledger.trip(tid, kind, base, s.p.c_time, assigned, end, premium_factor=s.road.premium_factor)
        lane = int(s.demand.lane[i])
        s.deliver(i, deliver, "fallback" if kind == "fallback_trip" else "dedicated")
        s.book(self.day, "courier", c, assigned, end, tid)
        s.daily["road_km"][self.day] += s.net.km[0, lane + 1] + s.net.km[lane + 1, 0]
        s.daily["fallback_trips" if kind == "fallback_trip" else "dedicated_trips"][self.day] += 1

    def launch(self, i, unit, now):
        s = self.s
        lane = int(s.demand.lane[i])
        if not self.gate_open(now):                  # reserved earlier; the gate has since closed
            if self.drones[unit] == now + s.tau[lane]:    # nothing stacked behind it
                self.drones[unit] = now
            s.reason[i] += ";gate_closed_at_launch"
            self.route(i, now, "P0")
            return
        s.attempts += 1
        s.ledger.attempt(f"a{i}", s.p.c_d)
        s.daily["attempts"][self.day] += 1
        s.daily["drone_busy_min"][self.day] += s.tau[lane]
        s.daily["drone_km"][self.day] += 2 * s.drone_km[lane]
        s.book(self.day, "drone", unit, now, now + s.tau[lane], f"a{i}")
        weather = s.states[self.day, int(now // 60)] != 1
        if s.p.deterministic_fail_every:
            random_fail = s.attempts % s.p.deterministic_fail_every == 0
        else:
            random_fail = s.demand.abort_u[i] < s.p.p_fb
        if weather or random_fail:
            s.reason[i] += ";abort_weather" if weather else ";abort_other"
            self.push(now + s.road.abort_recovery, FALLBACK, i)
        else:
            s.deliver(i, now + s.fly[lane], "drone")

    def depart(self, slot):
        s = self.s
        load = self.loads[slot]
        if not load and s.road.empty_departure == "cancel":
            return
        later = [x for x in s.road.slots if x > slot]
        if len(load) > s.road.capacity:               # carried-over excess waits for the next run
            if later:
                self.loads[later[0]] = load[s.road.capacity:] + self.loads[later[0]]
            load = self.loads[slot] = load[: s.road.capacity]
        v = min(range(len(self.vans)), key=self.vans.__getitem__) if self.vans else None
        if v is None or self.vans[v] > slot:
            if later and load:                        # no van free: the load moves on
                self.loads[later[0]] = load + self.loads[later[0]]
                self.loads[slot] = []
            return
        if load:
            at, duration, drive, km = self.tour(load, slot)
        else:                                         # runs_anyway: full loop, empty
            order, _, total, km = s.net.tours[(1 << s.net.facilities) - 1]
            cong = s.road.congestion(slot)
            at, duration = {}, total * cong + s.road.stop_dwell * len(order)
            drive = total * cong / 60.0 * s.p.c_time + km * s.p.c_km
        if slot + duration > s.road.hard_stop:
            return
        self.vans[v] = slot + duration
        tid = self.trip_id()
        s.ledger.trip(tid, "batch_departure", drive, s.p.c_time, slot, slot + duration,
                      parcels=len(load), h=s.p.h, premium_factor=s.road.premium_factor)
        s.book(self.day, "van", v, slot, slot + duration, tid)
        s.daily["road_km"][self.day] += km
        s.daily["batch_departures"][self.day] += 1
        for i in load:
            s.deliver(i, at[i], "batch")
        self.loads[slot] = []

    def run(self):
        s = self.s
        for i in range(s.demand.start[self.day], s.demand.start[self.day + 1]):
            self.push(float(s.demand.arrive[i]), ARRIVE, i)
        for slot in s.road.slots:
            self.push(float(slot), DEPART, slot)
        while self.heap:
            time, kind, _, data = heapq.heappop(self.heap)
            if kind == ARRIVE:
                self.route(data, time, s.policy)
            elif kind == DEPART:
                self.depart(data)
            elif kind == LAUNCH:
                self.launch(data[0], data[1], time)
            else:
                self.send_courier(data, time, "fallback_trip")


class Simulation:
    def __init__(self, net: Network, road: Road, params: Params, demand: Demand, states: np.ndarray,
                 grounded: np.ndarray, n: int, policy: str, record_resources: bool = False):
        self.net, self.road, self.p, self.demand = net, road, params, demand
        self.states, self.grounded = states, grounded
        self.policy = policy if n > 0 else "P0"       # n = 0 is the road baseline by definition
        self.n = 0 if policy == "P0" else n
        self.fly = net.drone_minutes(params.detour, params.speed)
        self.drone_km = net.drone_km(params.detour)
        self.tau = net.tau(params.detour, params.speed, params.turnaround)
        cong = road.mean_arrival_congestion()
        self.c_ded = ((2 * net.lane_minutes * cong + params.courier_extra_min) / 60 * params.c_time
                      + 2 * net.lane_km * params.c_km)
        self.record = record_resources
        count, days = len(demand), len(demand.start) - 1
        self.delivered = np.full(count, np.nan)
        self.mode = np.full(count, -1, np.int8)
        self.reason = [""] * count
        self.ledger = CostLedger()
        self.resources: list = []
        self.attempts = 0
        keys = ("road_cost", "drone_cost", "overtime_premium", "road_km", "drone_km", "attempts",
                "fallback_trips", "dedicated_trips", "batch_departures", "drone_busy_min",
                "overtime_vehicle_min")
        self.daily = {k: np.zeros(days) for k in keys}
        self.days = days

    def deliver(self, i, time, mode):
        self.delivered[i] = time
        self.mode[i] = MODES.index(mode)

    def book(self, day, kind, unit, start, end, ref):
        if kind != "drone":
            self.daily["overtime_vehicle_min"][day] += minutes_after(start, end, self.road.op_to)
        if self.record:
            self.resources.append((day, kind, unit, start, end, ref))

    def run(self) -> Result:
        for day in range(self.days):
            mark = len(self.ledger.lines)
            DaySim(self, day).run()
            for line in self.ledger.lines[mark:]:
                key = "drone_cost" if line.kind == "drone_attempt" else "road_cost"
                self.daily[key][day] += line.amount
                if line.kind == "overtime_premium":
                    self.daily["overtime_premium"][day] += line.amount
        return Result(self.ledger, {"delivered": self.delivered, "mode": self.mode, "reason": self.reason},
                      self.daily, self.resources, self.summary())

    def summary(self) -> dict:
        d, road = self.demand, self.road
        arrive = d.arrive.astype(float)
        deadline = np.where(d.urgent, arrive + road.urgent_deadline,
                            np.minimum(arrive + road.standard_deadline, road.standard_cap))
        done = ~np.isnan(self.delivered)
        on_time = done & (self.delivered <= deadline + 1e-9)
        h_fly = float(((self.states[:, road.op_from // 60:road.op_to // 60] == 1)
                       & ~self.grounded[:, None]).sum())
        daily = self.daily
        courier = daily["fallback_trips"] + daily["dedicated_trips"]
        road_cost, drone_cost = float(daily["road_cost"].sum()), float(daily["drone_cost"].sum())
        share = lambda mask: float(on_time[mask].mean()) if mask.any() else 1.0
        return {
            "requests": int(len(d)), "urgent_requests": int(d.urgent.sum()),
            "delivered": int(done.sum()), "failed_not_dispatched": int((~done).sum()),
            "late": int((done & ~on_time).sum()),
            "on_time_all": share(np.ones(len(d), bool)), "on_time_urgent": share(d.urgent),
            "on_time_standard": share(~d.urgent),
            "road_cost": road_cost, "drone_cost": drone_cost, "operating_cost": road_cost + drone_cost,
            "attempts": int(self.attempts), "fallbacks": int(daily["fallback_trips"].sum()),
            "completions": int((self.mode == MODES.index("drone")).sum()),
            "abort_weather": sum("abort_weather" in r for r in self.reason),
            "aborts": sum("abort_" in r for r in self.reason),
            "aborts_unserved": sum("abort_" in r for r in self.reason) - int(daily["fallback_trips"].sum()),
            "dedicated_trips": int(daily["dedicated_trips"].sum()),
            "batch_departures": int(daily["batch_departures"].sum()),
            "p95_daily_fallback": float(np.percentile(daily["fallback_trips"], 95)),
            "p95_daily_courier": float(np.percentile(courier, 95)),
            "utilisation": (float(daily["drone_busy_min"].sum()) / (self.n * h_fly * 60)
                            if self.n and h_fly else 0.0),
            "overtime_vehicle_min": float(daily["overtime_vehicle_min"].sum()),
            "overtime_premium": float(daily["overtime_premium"].sum()),
            "late_penalty": float(self.p.lam * ((~on_time).sum())),
            "emissions_kg": float(daily["road_km"].sum() * self.p.road_kg_per_km
                                  + daily["drone_km"].sum() * self.p.drone_kg_per_km),
        }


def simulate(net, road, params, demand, states, grounded, n, policy, record_resources=False) -> Result:
    return Simulation(net, road, params, demand, states, grounded, n, policy, record_resources).run()


def ledger_digest(result: Result) -> str:
    """Content hash of what happened to every shipment and every cost line."""
    import hashlib

    h = hashlib.sha256()
    h.update(np.nan_to_num(result.shipments["delivered"], nan=-1).round(6).tobytes())
    h.update(result.shipments["mode"].tobytes())
    for line in result.ledger.lines:
        h.update(f"{line.kind}:{line.amount:.6f};".encode())
    return h.hexdigest()
