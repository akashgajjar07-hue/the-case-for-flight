"""Run the test suite for its report, then export the website data."""
import subprocess
import sys

from caseforflight import export
from caseforflight.checkpoint import ROOT

subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                f"--junitxml={ROOT / 'results' / 'tmp' / 'junit.xml'}"], cwd=ROOT, check=True)
export.build()
for path in sorted(export.OUT.glob("*.json")):
    print(f"{path.name:20s} {path.stat().st_size / 1024:8.1f} KB")
