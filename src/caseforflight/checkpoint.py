"""Atomic writes, content hashes and the per-unit checkpoint registry (v1.1 §2.2)."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UNITS = ROOT / "results" / "checkpoints" / "units.jsonl"
STATE = ROOT / "results" / "checkpoints" / "state.json"


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_write(path: Path, data: bytes | str) -> None:
    """Write to a temp file, fsync, then rename: an interruption never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as fh:
        fh.write(data.encode() if isinstance(data, str) else data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def write_json(path: Path, obj, indent: int | None = 2) -> None:
    atomic_write(path, json.dumps(obj, indent=indent, sort_keys=True, allow_nan=False) + "\n")


def unit_id(kind: str, cell, seed, config_hash: str, code_version: str) -> str:
    blob = json.dumps([kind, cell, seed, config_hash, code_version], sort_keys=True)
    return sha256_bytes(blob.encode())


def code_version(*modules: str) -> str:
    h = hashlib.sha256()
    for m in modules:
        h.update((ROOT / "src" / "caseforflight" / f"{m}.py").read_bytes())
    return h.hexdigest()[:16]


class Registry:
    """Completed units of work. A unit is valid only if its output still hashes the same."""

    def __init__(self, path: Path = UNITS, root: Path = ROOT):
        self.path, self.root = Path(path), Path(root)
        self.rows: dict[str, dict] = {}
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                try:
                    row = json.loads(line)
                    self.rows[row["unit_id"]] = row
                except (json.JSONDecodeError, KeyError):
                    continue  # a torn final line is recomputed

    def valid(self, uid: str) -> bool:
        row = self.rows.get(uid)
        if not row:
            return False
        out = self.root / row["output_path"]
        return out.exists() and sha256_file(out) == row["output_sha256"]

    def record(self, uid: str, kind: str, output: Path, inputs_hash: str = "", config_hash: str = ""):
        row = {
            "unit_id": uid,
            "kind": kind,
            "inputs_hash": inputs_hash,
            "config_hash": config_hash,
            "output_path": str(Path(output).resolve().relative_to(self.root.resolve())),
            "output_sha256": sha256_file(output),
            "completed_utc": utcnow(),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        self.rows[uid] = row


def set_stage(stage: str, status: str, evidence: str = "", commit: str = "") -> None:
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    state[stage] = {
        "status": status,
        "gate_evidence_path": evidence,
        "completed_utc": utcnow() if status == "passed" else None,
        "git_commit": commit,
    }
    write_json(STATE, state)
