"""Claims checker (v1.1 §7.6): forbidden phrases, and every number traced to a file."""
from __future__ import annotations

import json
import re
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

import yaml

from .checkpoint import ROOT

# ---------- (a) forbidden phrases ----------
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")
FORBIDDEN = [
    ("AI-powered", r"AI[- ]powered", None),
    ("novelty claim", r"\bnovel (?:method|approach|framework|model)\b", None),
    ("priority claim", r"\bfirst[- ](?:ever|of[- ]its[- ]kind)\b|\bworld[- ]first\b", None),
    ("proof claim", r"\bprov(?:es|ed|en)\b", lambda s, m: re.search(
        r"\b(?:not|cannot|does not)\b(?:\W+\w+){0,2}\W*$", s[:m.start()], re.I)),
    ("guarantee", r"\bguarantee", None),
    ("safety claim", r"\bsafe to fly\b", None),
    ("endorsement", r"\bapproved by\b", None),
    ("unqualified robust", r"\brobust", lambda s, m: re.search(r"\bacross\b", s, re.I)),
    ("absolute absence", r"\bdoes not exist\b", None),
    ("nationwide grounding", r"\bnationwide grounding\b", None),
    ("grounding duration", r"\b(?:122|186)[- ]day", lambda s, m: re.search(r"\bscenario", s, re.I)),
]


def lint_phrases(text: str) -> list[str]:
    problems = []
    for sentence in _SENTENCE.findall(re.sub(r"<!--.*?-->", "", text)):
        for label, pattern, excuse in FORBIDDEN:
            for match in re.finditer(pattern, sentence, re.I):
                if not (excuse and excuse(sentence, match)):
                    problems.append(f"{label}: {sentence.strip()[:100]}")
    return problems


# ---------- (b) numbers ----------
MONTHS = "(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
IGNORE = [
    r"https?://\S+", r"\bdoi:\S+", r"`[^`]*`",
    r"\b\d{4}-\d{2}(?:-\d{2})?\b", rf"\b\d{{1,2}} {MONTHS}(?: \d{{4}})?\b", rf"\b{MONTHS} \d{{4}}\b",
    r"\b\d{1,2}:\d{2}\b",
    r"\b(?:19|20)\d{2}\s*(?:to|–|-)\s*(?:19|20)\d{2}\b",
    r"(?<=[\(\s])(?:19|20)\d{2}(?=\))", r"\b(?:in|of|since|from|during|year) (?:19|20)\d{2}\b",
    r"\b(?:Project|Stage|Issue|Safety Decision|Law|Decree-Law|Section|Part|WMO|Level|Version)\s+[\w./-]*\d[\w./-]*",
    r"\b(?:[FHSRDWGNPL]\d{1,2})(?:[–-][FHSRDWGNPL]?\d{1,2})?\b", r"§\s*[\d.]+", r"\bv\d+(?:\.\d+)*\b",
    r"\b(?:ODbL|CC BY|WCAG|OFL)\s*\d(?:\.\d)?", r"\bSHA-256\b|\bERA5\b|\bWGS84\b|\b7X\b|\bCO2\b|\bD3\b",
    r"^\s*\d+\.\s", r"\bn\s*=\s*0\b",
]
_IGNORE = re.compile("|".join(f"(?:{p})" for p in IGNORE), re.M)
NUMBER = re.compile(r"(?<![\w.])[−-]?\d[\d,]*(?:\.\d+)?")


def format_value(value, fmt: str) -> str:
    """Independent re-implementation of the website's number formats."""
    if fmt == "str":
        return str(value)
    if fmt in ("aedkabs", "d1abs"):  # magnitude only; the sign is carried by the words around it
        return format_value(abs(float(value)), fmt[:-3])
    x = Decimal(repr(float(value)))

    def num(v: Decimal, places: int) -> str:
        q = v.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
        body = f"{abs(q):,.{places}f}"
        return ("−" if q < 0 else "") + body

    if fmt == "int":
        return num(x, 0)
    if fmt in ("d1", "d2", "d3"):
        return num(x, int(fmt[1]))
    if fmt in ("pct0", "pct1"):
        return num(x * 100, int(fmt[3])) + "%"
    if fmt in ("aed", "aedk"):
        sign = "−" if x < 0 else ""
        v = abs(x)
        if fmt == "aedk" and v >= 999_500:
            return f"{sign}AED {num(v / 1_000_000, 1)}m"
        if fmt == "aedk" and v >= 1000:
            return f"{sign}AED {num(v / 1000, 0)}k"
        return f"{'' if num(v, 0) == '0' else sign}AED {num(v, 0)}"
    raise ValueError(f"unknown format {fmt}")


@lru_cache(maxsize=None)
def _load(rel: str):
    path = (ROOT / rel)
    if not path.exists():
        path = ROOT / "web" / "public" / "data" / rel
    return yaml.safe_load(path.read_text()) if path.suffix == ".yml" else json.loads(path.read_text())


def resolve(ref: str):
    """'file#/json/pointer' -> value."""
    rel, pointer = ref.split("#", 1)
    node = _load(rel)
    for part in pointer.strip("/").split("/"):
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def check_claim(claim: str, shown: str) -> str | None:
    """claim = '<kind>:<ref>[|fmt]'. Returns a problem description or None."""
    kind, _, rest = claim.partition(":")
    ref, _, fmt = rest.partition("|")
    shown = shown.strip()
    try:
        if kind in ("result", "config"):
            path = ref.split("#")[0]
            if kind == "config" and not path.startswith("config/"):
                ref = "config/" + ref
            expected = format_value(resolve(ref), fmt or "str")
            return None if expected == shown else f"{claim}: shows '{shown}', file says '{expected}'"
        if kind == "illustrative":
            entry = _illustrative().get(ref)
            if entry is None:
                return f"unregistered illustrative constant {ref}"
            expected = format_value(entry["value"], fmt or "str")
            return None if expected == shown else f"{claim}: shows '{shown}', register says '{expected}'"
    except (KeyError, IndexError, ValueError, FileNotFoundError) as exc:
        return f"{claim}: cannot resolve ({exc!r})"
    return f"unknown claim kind in {claim}"


@lru_cache
def _illustrative() -> dict:
    return yaml.safe_load((ROOT / "config" / "illustrative_constants.yml").read_text())["constants"]


@lru_cache
def _allowed() -> list[re.Pattern]:
    data = yaml.safe_load((ROOT / "config" / "claims_allowlist.yml").read_text())
    return [re.compile(e["pattern"]) for e in data["allow"]]


def unresolved_numbers(text: str) -> list[str]:
    """Numbers left after removing dates, identifiers, citations and allow-listed phrases."""
    for pattern in _allowed():
        text = pattern.sub(" ", text)
    return NUMBER.findall(_IGNORE.sub(" ", text))


_MD_CLAIM = re.compile(r"((?:[−-]?AED )?[−-]?\d[\d,]*(?:\.\d+)?(?:%|k|m)?|\*\*[^*]+\*\*)<!--claim:([^>]+?)-->")


def check_markdown(text: str, name: str = "") -> list[str]:
    problems = [f"{name}: {p}" for p in lint_phrases(text)]
    body = re.sub(r"```.*?```", " ", text, flags=re.S)

    def verify(match):
        issue = check_claim(match.group(2), match.group(1).strip("*"))
        if issue:
            problems.append(f"{name}: {issue}")
        return " "

    body = _MD_CLAIM.sub(verify, body)
    body = re.sub(r"<!--claim:([^>]+?)-->", lambda m: problems.append(f"{name}: dangling claim {m.group(1)}") or " ", body)
    for line in body.splitlines():
        for number in unresolved_numbers(line):
            problems.append(f"{name}: unsourced number {number} in: {line.strip()[:90]}")
    return problems


def check_rendered(entries: list[dict], name: str = "") -> list[str]:
    """Rendered web text: [{text, claim|null, noclaim|null}] segments dumped from the DOM."""
    problems, prose = [], []
    for e in entries:
        if e.get("claim"):
            issue = check_claim(e["claim"], e["text"])
            if issue:
                problems.append(f"{name}: {issue}")
        elif not e.get("noclaim"):
            for number in unresolved_numbers(e["text"]):
                problems.append(f"{name}: unsourced number {number} in: {e['text'].strip()[:90]}")
        prose.append(e["text"])
    problems += [f"{name}: {p}" for p in lint_phrases(" ".join(prose))]
    return problems


def main(paths: list[str]) -> int:
    problems = []
    for p in paths:
        path = Path(p)
        if path.suffix == ".json":
            for page, entries in json.loads(path.read_text()).items():
                problems += check_rendered(entries, page)
        else:
            problems += check_markdown(path.read_text(), path.name)
    print("\n".join(problems) or f"claims OK ({len(paths)} files)")
    return 1 if problems else 0


if __name__ == "__main__":
    import sys

    sys.exit(main(sys.argv[1:]))
