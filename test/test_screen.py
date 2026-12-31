# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/screen.py: a transmitter heard a few frames per pass is found by the object that was up at every burst."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import numpy as np                                   # noqa: E402
from skyfield.api import load, wgs84                 # noqa: E402

import screen                                        # noqa: E402
from retune_scheduler import load_elements          # noqa: E402

ts = load.timescale()
els = load_elements(os.path.join(HERE, "cat.tle"), ts)
me = wgs84.latlon(40.0, -90.0, 200)
sat = els[25544]
t0 = ts.from_datetime(datetime(2026, 12, 20, tzinfo=timezone.utc))
t1 = ts.from_datetime(datetime(2026, 12, 23, tzinfo=timezone.utc))
times, ev = sat.find_events(me, t0, t1, altitude_degrees=10.0)
rise = [t for t, e in zip(times, ev) if e == 1][:6]
dets = []
for t in rise:                                       # two frames a minute apart on each of six passes
    for dm in (1.0, 2.0):
        when = t.utc_datetime() + timedelta(minutes=dm)
        diff = (sat - me).at(ts.from_datetime(when))
        rr = float(np.dot(diff.position.km, diff.velocity.km_per_s) / np.linalg.norm(diff.position.km))
        dets.append((when, 435.05e6 * (1 - rr / screen.C) + 3000.0))     # transmitter 3 kHz off nominal
rows = screen.screen(els, ts, me, dets, 435.05e6, 1.0)
assert rows and rows[0][0] == 25544, rows[:3]
assert abs(rows[0][4] - 3000) < 50 and rows[0][5] < 50, rows[0]
assert all(r[2] == r[3] for r in rows)               # min_visible 1.0 keeps only objects up at every burst
# through the command line
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "d.jsonl")
    with open(p, "w") as f:
        for w, hz in dets:
            f.write(json.dumps(dict(t=w.strftime("%Y-%m-%dT%H:%M:%S.000Z"), f_hz=hz, crc_ok=True, payload_hex="35" + "00" * 129)) + "\n")
        f.write(json.dumps(dict(t="2026-12-21T00:00:00Z", f_hz=435.05e6, crc_ok=True, payload_hex="36" + "00" * 129)) + "\n")   # other first byte
    assert screen.main([os.path.join(HERE, "cat.tle"), p, "--lat", "40.0", "--lon", "-90.0", "--alt", "200", "--hdr", "35", "--f0", "435.05e6"]) == 0
print("screen ok")
