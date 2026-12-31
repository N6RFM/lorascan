# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/passlist.py: lists the passes of a satellite and counts the logged frames inside each."""
import json, os, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, "..")
out = subprocess.run([sys.executable, os.path.join(root, "tools/passlist.py"), "--norad", "25544", "--since", "2019-12-10", "--until", "2019-12-12",
                      "--elements", os.path.join(here, "cat.tle"), "--lat", "40", "--lon", "-90", "--detections", os.devnull],
                     capture_output=True, text=True).stdout
line = next(l for l in out.splitlines() if l[:2] == "12" and l.split()[2].isdigit())   # first pass row: "12-10 HH:MM el n (ok)"
day, hm = line.split()[:2]
with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
    fh.write(json.dumps(dict(t="2019-%sT%s:30.000Z" % (day, hm.replace("\u00a0", "")), f_hz=435.865e6, crc_ok=True)) + "\n")
    fh.write(json.dumps(dict(t="2019-%sT%s:30.000Z" % (day, hm), f_hz=437.0e6, crc_ok=False)) + "\n")
    p = fh.name
out2 = subprocess.run([sys.executable, os.path.join(root, "tools/passlist.py"), "--norad", "25544", "--since", "2019-12-10", "--until", "2019-12-12",
                       "--elements", os.path.join(here, "cat.tle"), "--lat", "40", "--lon", "-90", "--detections", p, "--mhz", "435.8", "435.9"],
                      capture_output=True, text=True).stdout
os.unlink(p)
assert "passes with any frame: 1 of" in out2, out2
assert "1 (1)" in out2, out2
print("passlist ok")
