"""Each deliberate fault (v1.1 §7.5) must make at least one test fail. Run: python tests/mutation/run_mutations.py"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "results" / "tmp" / "mutant"

# (name, module, original, replacement, tests expected to fail)
M = [
    ("drop the fallback cost", "economics", "return c_d + p_fb * c_fb", "return c_d", "tests/fixtures"),
    ("drop the fallback cost in the ledger", "engine", "s.ledger.trip(tid, kind, base,", "s.ledger.trip(tid, kind, base if kind != 'fallback_trip' else 0.0,", "tests/reconcile"),
    ("skip c_d on failed attempts", "engine", "        s.ledger.attempt(f\"a{i}\", s.p.c_d)\n", "        if s.demand.abort_u[i] >= s.p.p_fb:\n            s.ledger.attempt(f\"a{i}\", s.p.c_d)\n", "tests/conservation"),
    ("missing visibility treated as pass", "weather_states", "(\"vis\", vis))", "(\"vis\", vis or [99.0]))", "tests/metar"),
    ("missing gust treated as zero", "weather_states", "(\"gust\", gust)", "(\"gust\", gust or [0.0])", "tests/metar"),
    ("stale hour treated as pass", "weather_states", "return UNKNOWN, [\"stale\"]", "return PASS, []", "tests/metar"),
    ("double-charge a batch departure", "costs", "        self.lines.append(Line(trip_id, kind, base))\n", "        self.lines.append(Line(trip_id, kind, base))\n        if kind == 'batch_departure':\n            self.lines.append(Line(trip_id, kind, base))\n", "tests/fixtures"),
    ("fallback also recorded as dedicated", "costs", "        self.lines.append(Line(trip_id, kind, base))\n", "        self.lines.append(Line(trip_id, kind, base))\n        if kind == 'fallback_trip':\n            self.lines.append(Line(trip_id, 'dedicated_trip', base))\n", "tests/fixtures"),
    ("whole trip at 1.5x instead of premium", "costs", "return factor * c_time * vehicle_minutes_after / 60.0", "return 1.5 * c_time * vehicle_minutes_after / 60.0", "tests/fixtures"),
    ("cancel a departure that still has parcels", "engine", "if not load and s.road.empty_departure == \"cancel\":", "if len(load) <= 2 and s.road.empty_departure == \"cancel\":", "tests/conservation"),
    ("dispatch during grounding", "engine", "if s.grounded[self.day] or time >= s.road.op_to", "if time >= s.road.op_to", "tests/conservation"),
    ("read the current hour before it ends", "engine", "return s.states[self.day, int(time // 60) - 1] == 1", "return s.states[self.day, int(time // 60)] == 1", "tests/conservation"),
    ("future reports leak into an hour", "weather_states", "hi = bisect.bisect_left(times, hour + step)", "hi = bisect.bisect_left(times, hour + step + step)", "tests/metar"),
    ("free overtime capacity", "engine", "        if end > s.road.hard_stop:\n            return None\n", "", "tests/conservation"),
    ("release the drone at delivery", "engine", "s.book(self.day, \"drone\", unit, now, now + s.tau[lane], f\"a{i}\")", "self.drones[unit] = now + s.fly[lane]\n        s.book(self.day, \"drone\", unit, now, now + s.fly[lane], f\"a{i}\")", "tests/conservation"),
    ("omit fixed cost during grounding", "grid", "npv = (-capex + (saving1 - opex) * d1", "npv = (-capex + (saving1 - opex * (saving1 / np.where(saving == 0, 1, saving))) * d1", "tests/unit"),
    ("count availability twice", "grid", "attempts1 = np.minimum(e * w1 * s, k1)", "attempts1 = np.minimum(e * w1 * (w1 / w) * s, k1)", "tests/unit"),
    ("count overlapping closed hours twice", "availability", "return np.logical_and(passing, np.logical_not(grounded))", "return passing.astype(float) - grounded.astype(float)", "tests/fixtures"),
    ("classify zero NPV as invest", "verdicts", "if best < tol:", "if best < -tol:", "tests/verdicts"),
    ("break a promised batch delivery", "engine", "return all(after[p] <= self.deadline(p) for p in load if before[p] <= self.deadline(p))", "return True", "tests/conservation"),
]


def web_mutation() -> dict:
    """The website must refuse a simulated result for a fleet that was not run."""
    shutil.rmtree(WORK, ignore_errors=True)
    for part in ("src", "tests/unit", "public/data"):
        shutil.copytree(ROOT / "web" / part, WORK / "web" / part)
    shutil.copy(ROOT / "web" / "package.json", WORK / "web")
    target = WORK / "web" / "src" / "decide.ts"
    text = target.read_text()
    old = "return n === 0 || executed.includes(n);"
    assert text.count(old) == 1
    target.write_text(text.replace(old, "return true;"))
    run = subprocess.run([shutil.which("node"), "--test", "--experimental-strip-types", "tests/unit/adapters.test.ts"],
                         cwd=WORK / "web", capture_output=True, text=True)
    return {"mutation": "simulated result for a fleet that was not run", "killed": run.returncode == 1,
            "exit": run.returncode, "tests": "web/tests/unit"}


def main() -> int:
    results = []
    for name, module, old, new, tests in M:
        shutil.rmtree(WORK, ignore_errors=True)
        for part in ("src", "config", "tests"):
            shutil.copytree(ROOT / part, WORK / part, ignore=shutil.ignore_patterns("__pycache__", "mutation", "*.egg-info"))
        shutil.copy(ROOT / "pyproject.toml", WORK)
        target = WORK / "src" / "caseforflight" / f"{module}.py"
        text = target.read_text()
        if text.count(old) != 1:
            results.append({"mutation": name, "killed": False, "note": f"pattern found {text.count(old)} times"})
            continue
        target.write_text(text.replace(old, new))
        run = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", "--rootdir", str(WORK),
                              "-c", str(WORK / "pyproject.toml"), str(WORK / tests)],
                             cwd=WORK, capture_output=True, text=True,
                             env={"PYTHONPATH": str(WORK / "src"), "PATH": "/usr/bin:/bin"})
        results.append({"mutation": name, "killed": run.returncode == 1, "exit": run.returncode, "tests": tests})
    results.append(web_mutation())
    shutil.rmtree(WORK, ignore_errors=True)
    killed = sum(r["killed"] for r in results)
    out = {"total": len(results), "killed": killed, "results": results}
    path = ROOT / "research" / "stage_reports" / "mutation.json"
    path.write_text(json.dumps(out, indent=2) + "\n")
    for r in results:
        print("KILLED " if r["killed"] else "SURVIVED", r["mutation"], r.get("note", ""))
    print(f"{killed}/{len(results)} killed")
    return 0 if killed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
