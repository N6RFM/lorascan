# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Version control checks: one version number, matching the changelog, and an author header on every source file."""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from version import __version__   # noqa: E402

assert re.fullmatch(r"\d+\.\d+\.\d+", __version__), __version__

# the newest changelog heading must be this version, or "Unreleased" (work after the last release)
cl = open(os.path.join(ROOT, "CHANGELOG.md")).read()
heads = re.findall(r"^## (\S+)", cl, re.M)
assert heads, "CHANGELOG.md has no version headings"
newest = next((h for h in heads if h != "Unreleased"), None)
assert newest == __version__, f"version.py says {__version__} but newest released changelog heading is {newest}"

# every tracked source file carries the author line
try:
    files = subprocess.check_output(["git", "-C", ROOT, "ls-files"], text=True).split()
except Exception:
    files = [os.path.relpath(os.path.join(d, f), ROOT) for d, _, fs in os.walk(ROOT) for f in fs
             if ".venv" not in d and ".git" not in d]
missing = []
for f in files:
    if not re.search(r"\.(py|sh|html)$", f):
        continue
    head = open(os.path.join(ROOT, f), errors="replace").read(600)
    if "Authors: N6RFM" not in head:
        missing.append(f)
assert not missing, "missing author header: " + ", ".join(missing)
print("version", __version__, "OK; author headers OK on", sum(1 for f in files if re.search(r"\.(py|sh|html)$", f)), "files")
