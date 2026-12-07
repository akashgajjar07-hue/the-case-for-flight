"""A run killed part-way resumes: identical outputs, and finished units are not run again."""
import json
import subprocess
import sys
import textwrap

import pytest

from caseforflight.checkpoint import ROOT, Registry

HARNESS = textwrap.dedent("""
    import json, os, sys
    from pathlib import Path
    import numpy as np
    from caseforflight.checkpoint import Registry, atomic_write, unit_id
    from caseforflight.demand import generate

    root, die_after = Path(sys.argv[1]), int(sys.argv[2])
    registry = Registry(root / "units.jsonl", root)
    ran = []
    for seed in range(6):
        uid = unit_id("demo", {"seed": seed}, seed, "cfg", "code")
        if registry.valid(uid):
            continue
        if len(ran) == die_after:
            os._exit(9)                      # killed with no chance to clean up
        d = generate(seed, 30, 0.2, 8, days=5)
        out = root / f"unit{seed}.json"
        atomic_write(out, json.dumps([d.arrive.tolist(), d.lane.tolist()]))
        registry.record(uid, "demo", out)
        ran.append(seed)
    print(json.dumps(ran))
""")


def run(root, die_after):
    return subprocess.run([sys.executable, "-c", HARNESS, str(root), str(die_after)],
                          capture_output=True, text=True, cwd=ROOT)


def outputs(root):
    return {p.name: p.read_bytes() for p in sorted(root.glob("unit*.json"))}


def test_resume_after_a_kill(tmp_path):
    clean, broken = tmp_path / "clean", tmp_path / "broken"
    clean.mkdir()
    broken.mkdir()
    assert json.loads(run(clean, 99).stdout) == list(range(6))
    assert run(broken, 3).returncode == 9
    assert len(outputs(broken)) == 3
    resumed = run(broken, 99)
    assert json.loads(resumed.stdout) == [3, 4, 5]
    assert outputs(broken) == outputs(clean)


def test_a_damaged_output_or_torn_registry_line_is_recomputed(tmp_path):
    run(tmp_path, 99)
    (tmp_path / "unit2.json").write_text("corrupt")
    with open(tmp_path / "units.jsonl", "a") as fh:
        fh.write('{"unit_id": "tor')
    assert json.loads(run(tmp_path, 99).stdout) == [2]
    assert len(Registry(tmp_path / "units.jsonl", tmp_path).rows) == 6
