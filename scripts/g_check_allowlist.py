"""Every tracked or staged path must match publish_allowlist.txt and carry no local paths."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANNED_PARTS = ("private/", "data/raw/", "data/interim/", "node_modules/", "web/dist/", "results/logs/")
# assembled so that this file does not trip its own rule
LOCAL_PATH = re.compile("/" + r"Users/|/home/[a-z]|(?<![\w.])~" + "/")
# compressed geometry is random bytes, where the two-character home shorthand appears by chance
FULL_PATH = re.compile("/" + r"Users/|/home/[a-z]")


def has_local_path(path: Path) -> bool:
    if path.suffix in {".webp", ".avif"}:  # compressed images: only a full home path would be a real leak
        return bool(FULL_PATH.search(path.read_bytes().decode(errors="ignore")))
    if path.suffix != ".glb":
        return bool(LOCAL_PATH.search(path.read_text(errors="ignore")))
    data = path.read_bytes()
    end = 20 + int.from_bytes(data[12:16], "little")  # header, then the readable JSON chunk
    text, binary = data[20:end].decode(errors="ignore"), data[end:].decode(errors="ignore")
    return bool(LOCAL_PATH.search(text) or FULL_PATH.search(binary))


def pattern(glob: str) -> re.Pattern:
    out = re.escape(glob).replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
    return re.compile(out + r"\Z")


def main() -> int:
    allow = [pattern(x.strip()) for x in (ROOT / "publish_allowlist.txt").read_text().splitlines()
             if x.strip() and not x.startswith("#")]
    files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True,
                           check=True).stdout.split("\0")
    problems = []
    for f in filter(None, files):
        if f.startswith(BANNED_PARTS) or "/node_modules/" in f or not any(p.match(f) for p in allow):
            problems.append(f"not allowed: {f}")
            continue
        path = ROOT / f
        if path.suffix in {".woff", ".woff2", ".png", ".jpg", ".parquet", ".ico"} or not path.exists():
            continue
        if has_local_path(path):
            problems.append(f"local path string in: {f}")
        if path.stat().st_size > 20 * 1024 * 1024:
            problems.append(f"over 20 MB: {f}")
    print("\n".join(problems) or f"allowlist OK ({len(list(filter(None, files)))} tracked files)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
