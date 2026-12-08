"""Stage G1: nothing private, secret, local, oversized or coordinate-bearing is about to be published.

Checks the tracked files and every blob in every commit. Writes results/audit/prepublish.json.
"""
import json
import re
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
git = lambda *a, binary=False: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, check=True,
                                              text=not binary).stdout
BINARY = (".woff", ".woff2", ".png", ".jpg", ".parquet", ".ico", ".webp", ".avif", ".glb")  # scanned separately for full paths
PRIVATE = ("private/", "data/raw/", "data/interim/", ".env", "results/des/ledgers/", "results/grid/shards/")
PATTERNS = {
    "local path": re.compile("/" + r"Users/|/home/[a-z]|(?<![\w.])~" + "/"),
    "token or key": re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{20,}"
                               + "|-----BEGIN [A-Z ]*PRIVATE" + " KEY-----"),
    "email address": re.compile(r"[\w.+-]+@(?!users\.noreply\.github\.com|anthropic\.com)[\w-]+\.(?:com|org|net|ae|io)\b"),
}
host = socket.gethostname().split(".")[0]
if len(host) > 5:
    PATTERNS["hostname"] = re.compile(re.escape(host), re.I)


def main() -> int:
    problems: list[str] = []
    if subprocess.run([sys.executable, "scripts/g_check_allowlist.py"], cwd=ROOT).returncode:
        problems.append("allowlist check failed")

    history = set(filter(None, git("log", "--all", "--name-only", "--pretty=format:").splitlines()))
    problems += [f"private path in history: {f}" for f in sorted(history) if f.startswith(PRIVATE)]

    for line in git("log", "--all", "--pretty=format:%ae|%ce").splitlines():
        for email in line.split("|"):
            if not email.endswith("users.noreply.github.com"):
                problems.append("a commit carries a non-noreply email address")

    # every blob ever committed
    blobs = {}
    for line in git("rev-list", "--all", "--objects").splitlines():
        sha, _, name = line.partition(" ")
        if name:
            blobs[sha] = name
    largest, total, scanned = 0, 0, 0
    with tempfile.TemporaryDirectory(dir=ROOT / "results" / "tmp") as tmp:
        for sha, name in blobs.items():
            if git("cat-file", "-t", sha).strip() != "blob":
                continue
            data = git("cat-file", "blob", sha, binary=True)
            largest, total, scanned = max(largest, len(data)), total + len(data), scanned + 1
            if name.endswith(BINARY) or name.startswith("web/public/fonts/"):
                if re.search(rb"/" + rb"Users/|/home/[a-z]", data):
                    problems.append(f"full local path inside binary blob of {name}")
                continue
            text = data.decode("utf-8", "replace")
            for label, pattern in PATTERNS.items():
                if pattern.search(text):
                    problems.append(f"{label} in history blob of {name}")
            target = Path(tmp) / f"{sha[:10]}_{Path(name).name}"
            target.write_text(text)
        scan = subprocess.run([str(Path(sys.executable).parent / "detect-secrets"), "scan", "--all-files",
                               "--disable-plugin", "HexHighEntropyString", "."],
                              cwd=tmp, capture_output=True, text=True, check=True)
        found = json.loads(scan.stdout)["results"]
        secrets = [{"blob": k, "type": v[0]["type"], "line": v[0]["line_number"]} for k, v in found.items()
                   if not k.endswith("package-lock.json")]  # integrity digests, not secrets
        problems += [f"possible secret: {s['blob']} line {s['line']} ({s['type']})" for s in secrets]
    if largest > 20 * 1024 * 1024:
        problems.append("a file is over 20 MB")
    if total > 100 * 1024 * 1024:
        problems.append("history is over 100 MB")

    import pyarrow.parquet as pq
    for path in (ROOT / "data" / "processed").glob("*.parquet"):
        if {"lat", "lon", "latitude", "longitude"} & set(pq.read_schema(path).names):
            problems.append(f"coordinate column in {path.name}")
    for folder in ("data/processed", "web/public/data", "results"):
        for path in (ROOT / folder).rglob("*.json"):
            if "tmp" not in path.parts and "ledgers" not in path.parts and re.search(r'"(lat|lon)(itude)?"\s*:', path.read_text()):
                problems.append(f"coordinate key in {path.relative_to(ROOT)}")

    docs = ["README.md", *[f"research/{p.name}" for p in (ROOT / "research").glob("*.md")]]
    claims = subprocess.run([sys.executable, "-m", "caseforflight.claims", *docs], cwd=ROOT, capture_output=True, text=True)
    if claims.returncode:
        problems.append("claims check failed:\n" + claims.stdout)

    report = {"blobs_scanned": scanned, "history_bytes": total, "largest_file_bytes": largest,
              "documents_claim_checked": docs, "problems": problems, "passed": not problems}
    (ROOT / "results" / "audit" / "prepublish.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
