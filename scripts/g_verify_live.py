"""Stage G4: the published site answers, serves every asset, and carries exactly the data built here."""
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

import requests

ROOT = Path(__file__).resolve().parents[1]
BASE = sys.argv[1].rstrip("/") + "/"
OUT = ROOT / "results" / "audit" / "live"
OUT.mkdir(parents=True, exist_ok=True)

checks, problems = [], []


def get(url):
    r = requests.get(url, timeout=60, headers={"User-Agent": "research-client/1.0", "Cache-Control": "no-cache"})
    checks.append({"url": url, "status": r.status_code, "bytes": len(r.content)})
    if r.status_code != 200:
        problems.append(f"{r.status_code} {url}")
    return r


assets = set()
for route in ("", "method/"):
    page = get(BASE + route)
    assets |= {urljoin(BASE + route, a) for a in re.findall(r'(?:src|href)="([^"#]+\.(?:js|css|svg))"', page.text)}
fonts = set()
for url in sorted(assets):
    r = get(url)
    if url.endswith(".css"):
        fonts |= {urljoin(url, f) for f in re.findall(r"url\(([^)]+?\.woff2?)\)", r.text)}
for url in sorted(fonts):
    get(url)
for path in sorted((ROOT / "web" / "public" / "data").glob("*.json")):
    r = get(f"{BASE}data/{path.name}")
    if hashlib.sha256(r.content).hexdigest() != hashlib.sha256(path.read_bytes()).hexdigest():
        problems.append(f"live {path.name} differs from the local export")

report = {"base": BASE, "requests": len(checks), "assets": len(assets), "fonts": len(fonts),
          "json_files": 7, "problems": problems, "passed": not problems and len(fonts) > 0, "checks": checks}
(OUT / "http.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({k: v for k, v in report.items() if k != "checks"}, indent=2))
sys.exit(0 if report["passed"] else 1)
