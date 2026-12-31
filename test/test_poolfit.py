# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/poolfit.py: one frame per pass, many passes, one carrier: the right object comes first, a wrong one does not."""
import io, json, os, sys, tempfile
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
import numpy as np
from skyfield.api import load, wgs84
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "tools"))
sys.path.insert(0, os.path.join(here, ".."))
import poolfit
from retune_scheduler import load_elements

ts = load.timescale()
tle = os.path.join(here, "cat.tle")
els = load_elements(tle, ts)
obs = wgs84.latlon(40.0, -90.0, 200.0)
sat = els[25544]
t0 = datetime(2019, 12, 9, 12, 0, 0, tzinfo=timezone.utc)
times = [t0 + timedelta(seconds=30 * k) for k in range(2 * 60 * 36)]          # 36 hours
tt = ts.from_datetimes(times)
diff = (sat - obs).at(tt)
alt = diff.altaz()[0].degrees
pos, vel = diff.position.km, diff.velocity.km_per_s
rr = (pos * vel).sum(axis=0) / np.linalg.norm(pos, axis=0)
f = 435.05e6 - 435.05e6 * rr / 299792.458
frames, last = [], None
for k in range(len(times)):                                                    # one frame near the middle of each visible window
    if alt[k] > 25 and (last is None or (times[k] - last).total_seconds() > 3600):
        frames.append((times[k], f[k] + 15.0 * (len(frames) % 3 - 1))); last = times[k]
assert len(frames) >= 5, len(frames)
d = tempfile.mkdtemp()
det = os.path.join(d, "det.jsonl")
with open(det, "w") as fh:
    for t, hz in frames:
        fh.write(json.dumps(dict(t=t.strftime("%Y-%m-%dT%H:%M:%S.000Z"), f_hz=hz, crc_ok=True, payload_hex="35" + "00" * 129)) + "\n")
args = ["--byte", "35", "--detections", det, "--elements", tle, "--lat", "40", "--lon", "-90", "--alt", "200", "--min-frames", "4"] + \
       sum((["--norad", str(n)] for n in sorted(els)), [])
buf = io.StringIO()
with redirect_stdout(buf):
    assert poolfit.main(args) == 0
out = buf.getvalue()
first = [l for l in out.splitlines() if l.split() and l.split()[0] == "1" and "rms" in l][0]
assert " 25544  " in first and "rms" in first, out                              # ISS first
rms = float(first.split("rms")[1].split("Hz")[0])
assert rms < 40, out
assert "%d CRC-ok frames in %d passes" % (len(frames), len(frames)) in out, out    # one frame per pass: pooled, no per-pass fit possible
buf = io.StringIO()
with redirect_stdout(buf):
    assert poolfit.main(args + ["--detail", "25544", "30002"]) == 0
tab = buf.getvalue().split("frame by frame")[1].strip().splitlines()
rows = [l for l in tab if l[:2] == '20']
assert len(rows) == len(frames), tab                                               # one row per frame
assert abs(float(rows[0].split()[4])) < 60 and "25544 el  res" in tab[1], tab[:3]   # ISS residual is small
# --clock: only CSTP-header frames whose own clock lies in the window (2023 clock kept, 2026 clock left out)
old = (1684000000).to_bytes(4, "little").hex(); new = (1790000000).to_bytes(4, "little").hex()
det2 = os.path.join(d, "det2.jsonl")
with open(det2, "w") as fh:
    for i, (t, hz) in enumerate(frames):
        pl = "00027ec03e00" + (old if i % 2 == 0 else new) + "00" * 54
        fh.write(json.dumps(dict(t=t.strftime("%Y-%m-%dT%H:%M:%S.000Z"), f_hz=hz, crc_ok=True, payload_hex=pl)) + "\n")
buf = io.StringIO()
with redirect_stdout(buf):
    poolfit.main(["--clock", "2023-03-15", "2023-07-13", "--mhz", "435.0", "435.2", "--detections", det2, "--elements", tle, "--lat", "40", "--lon", "-90", "--alt", "200",
                  "--min-frames", "2", "--norad", "25544"])
n_old = (len(frames) + 1) // 2
assert "%d CRC-ok frames in %d passes" % (n_old, n_old) in buf.getvalue(), buf.getvalue()
print("poolfit ok (%d frames in %d passes, rms %.0f Hz)" % (len(frames), len(frames), rms))
