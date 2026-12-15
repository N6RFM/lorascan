# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""fit_group.py --min-el: objects below the horizon at some frame are left out of the ranking; without it nothing changes."""
import io, json, os, sys, tempfile
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, ".."))
import fit_group, identify

calls = []
rows = {1: dict(rms=10.0, A=435.3e6, min_el=-40.0, max_el=-5.0), 2: dict(rms=50.0, A=435.3e6, min_el=12.0, max_el=40.0),
        3: dict(rms=90.0, A=435.3e6, min_el=-0.5, max_el=30.0)}
class Sat:
    def __init__(self, n): self.name = "SAT%d" % n
orig_load, orig_fit = fit_group.load_elements, identify.fit_candidate
fit_group.load_elements = lambda path, ts: {n: Sat(n) for n in rows}
identify.fit_candidate = lambda sat, obs, ts, tt, f, dt=0.0: dict(rows[int(sat.name[3:])])
d = tempfile.mkdtemp()
det = os.path.join(d, "det.jsonl")
json.dump([dict(NORAD_CAT_ID=n, OBJECT_ID="2025-155%s" % "XYZ"[n - 1]) for n in rows], open(os.path.join(d, "el.json"), "w"))
t = datetime(2026, 12, 13, 20, 21, 0, tzinfo=timezone.utc)
with open(det, "w") as f:
    for k in range(4):
        f.write(json.dumps(dict(t=(t + timedelta(seconds=20 * k)).strftime("%Y-%m-%dT%H:%M:%S.000Z"), f_hz=435.33e6 + 100 * k, crc_ok=True)) + "\n")
args = ["--detections", det, "--elements", os.path.join(d, "el.json"), "--lat", "40", "--lon", "-90", "--mhz", "435.32", "435.34", "--utc", "20:20:00", "20:23:00", "--min-frames", "3", "--top", "5", "--family", "2025-155"]
try:
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert fit_group.main(args) == 0
    allobj = buf.getvalue()
    assert "best 5 of 3 objects:" in allobj and allobj.index("SAT1") < allobj.index("SAT2"), allobj                # default: the below-horizon object ranks first
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert fit_group.main(args + ["--min-el", "0"]) == 0
    vis = buf.getvalue()
    assert "best 5 of 1 objects:  (2 below 0 deg at some frame left out)" in vis, vis
    assert "SAT1" not in vis and "SAT3" not in vis and "SAT2" in vis                                           # SAT3 dips to -0.5 degrees: left out too
    fam = vis.split("2025-155 family:")[1]
    assert "SAT2" in fam and "SAT1" not in fam and "SAT3" not in fam, vis                                       # the family block uses the same filtered list
finally:
    fit_group.load_elements, identify.fit_candidate = orig_load, orig_fit
print("fit_group min-el OK")
