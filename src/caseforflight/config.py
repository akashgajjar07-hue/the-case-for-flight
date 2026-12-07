"""Typed access to the frozen configuration and the freeze check (v1.1 §2.3)."""
from __future__ import annotations

import json
from functools import lru_cache

import yaml
from pydantic import BaseModel, field_validator

from .checkpoint import ROOT, sha256_bytes, sha256_file, utcnow, write_json

FROZEN = ("assumptions", "envelopes", "road", "policies", "protocol", "verdicts")
HASHES = ROOT / "results" / "audit" / "frozen_config_hashes.json"
LEVELS = ("low", "base", "high")


class Levelled(BaseModel):
    values: list[float]
    unit: str

    @field_validator("values")
    @classmethod
    def three_ascending(cls, v):
        if len(v) != 3 or sorted(v) != v:
            raise ValueError("need ascending low/base/high")
        return v

    @property
    def base(self) -> float:
        return self.values[1]


class Assumptions(BaseModel):
    status: str
    inputs: dict[str, Levelled]
    eligible_per_day: dict
    salvage_share: dict
    turnaround_min: float
    grounding: dict
    emissions: dict

    def base(self, name: str) -> float:
        return self.inputs[name].base

    def values(self, name: str) -> list[float]:
        return self.inputs[name].values


@lru_cache
def raw(name: str) -> dict:
    return yaml.safe_load((ROOT / "config" / f"{name}.yml").read_text())


@lru_cache
def assumptions() -> Assumptions:
    data = raw("assumptions")
    return Assumptions(**{k: v for k, v in data.items() if k in Assumptions.model_fields})


def current_hashes() -> dict[str, str]:
    return {f"{n}.yml": sha256_file(ROOT / "config" / f"{n}.yml") for n in FROZEN}


def config_hash() -> str:
    return sha256_bytes(json.dumps(current_hashes(), sort_keys=True).encode())[:16]


def freeze() -> None:
    if assumptions().status != "frozen":
        raise RuntimeError("assumptions.yml is not marked frozen")
    if HASHES.exists():
        raise RuntimeError("already frozen; a change needs a logged integrity exception")
    write_json(HASHES, {"frozen_utc": utcnow(), "files": current_hashes()})


def verify_frozen() -> str:
    """Every stage after A calls this first."""
    frozen = json.loads(HASHES.read_text())["files"]
    changed = [k for k, v in current_hashes().items() if frozen.get(k) != v]
    if changed:
        raise RuntimeError(f"frozen configuration changed: {changed}")
    return config_hash()
