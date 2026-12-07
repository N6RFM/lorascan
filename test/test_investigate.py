# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""scoreboard / calib / advise on synthetic data: the right object wins, the offset is recovered and then calibrated out."""
import json
import os
import random
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import advise
import calib
import fitlib
import scoreboard
import targets as tg
from dopcheck import doppler_hz
from retune_scheduler import load_elements
from skyfield.api import load, wgs84

ep = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000")
base = dict(OBJECT_NAME="OBJECT A", OBJECT_ID="2026-257A", EPOCH=ep, MEAN_MOTION=15.245, ECCENTRICITY=0.0012, INCLINATION=97.39,
            RA_OF_ASC_NODE=275.1, ARG_OF_PERICENTER=245.0, MEAN_ANOMALY=114.9, EPHEMERIS_TYPE=0, CLASSIFICATION_TYPE="U",
            NORAD_CAT_ID=70001, ELEMENT_SET_NO=999, REV_AT_EPOCH=3000, BSTAR=0.0001, MEAN_MOTION_DOT=0.0001, MEAN_MOTION_DDOT=0)
d = tempfile.mkdtemp()
elpath = os.path.join(d, "e.json")
# the real one, and a decoy on a different plane, and a reference
json.dump([dict(base), dict(base, OBJECT_NAME="OBJECT B", NORAD_CAT_ID=70002, RA_OF_ASC_NODE=280.0, MEAN_ANOMALY=100.0),
           dict(base, OBJECT_NAME="REF", NORAD_CAT_ID=70003, MEAN_ANOMALY=130.0)], open(elpath, "w"))
ts = load.timescale()
sats = load_elements(elpath, ts)
me = wgs84.latlon(32.94, -97.13, 210)
F0 = 436.905e6
rng = random.Random(5)

# find three passes of 70001 and synthesize bursts every 51 s with a +258 Hz receiver offset and 10 Hz noise
start = datetime.now(timezone.utc)
ps = [p for p in advise.pz.predict({70001: sats[70001]}, me, start, 96, 20.0, 0, ts)][:3]
assert len(ps) >= 3, "need 3 passes in 96 h"
RX_OFF, TX_OFF = 258.0, -11600.0
lines, ref_lines = [], []
for p in ps:
    t = p["rise"] + timedelta(seconds=30)
    while t < p["set"] - timedelta(seconds=30):
        el, fx = doppler_hz(sats[70001], me, ts, t, F0)
        lines.append(dict(t=t.isoformat(), f_hz=fx + RX_OFF + TX_OFF + rng.gauss(0, 10), bw=62500, sf=8, crc_ok=True,
                          payload_hex="00027ec03e" + "00" * 60))
        t += timedelta(seconds=51)
        # a reference sat 70003 transmitting 436.35 with only the receiver offset
    # the reference only helps if 70003 is up; calibrate on the same object instead (see below)
det = os.path.join(d, "det.jsonl")
open(det, "w").write("\n".join(json.dumps(x) for x in lines) + "\n")
tfile = os.path.join(d, "targets.json")
json.dump([dict(name="T", norad=[70001, 70002], f0_mhz=436.905, span_khz=60, hdr="00027ec03e", goal="test")], open(tfile, "w"))

t0, t1 = start - timedelta(hours=1), start + timedelta(hours=100)
r = scoreboard.score(tg.load(tfile)[0], elpath, det, me, t0, t1, 0.0, ts)
assert r["rows"] and r["rows"][0]["norad"] == 70001, r["rows"]
assert r["rows"][0]["rms"] < 40, r["rows"][0]
assert abs(r["rows"][0]["offset"] - (RX_OFF + TX_OFF)) < 30, r["rows"][0]
assert r["verdict"] == "SUPPORTED", (r["verdict"], r["ratio"], r["rows"])

# calibration: pretend the RX_OFF is known; the leftover offset is the transmitter's
cal = RX_OFF
r2 = scoreboard.score(tg.load(tfile)[0], elpath, det, me, t0, t1, cal, ts)
assert abs(r2["rows"][0]["offset"] - TX_OFF) < 30, r2["rows"][0]

# calib.py on a reference that fits: the same synthetic object stands in, with its transmitter error removed from the lines
ref = [dict(x, f_hz=x["f_hz"] - TX_OFF) for x in lines]
refp = os.path.join(d, "ref.jsonl")
open(refp, "w").write("\n".join(json.dumps(x) for x in ref) + "\n")
c = calib.calibrate(elpath, refp, me, 70001, F0, t0, t1, 60e3, "00027ec03e", ts)
assert c and abs(c["offset_hz"] - RX_OFF) < 30 and c["passes"] >= 2, c

# one pass alone must never be SUPPORTED
one = scoreboard.score(tg.load(tfile)[0], elpath, det, me, t0, ps[0]["set"] + timedelta(minutes=5), 0.0, ts)
assert one["verdict"] != "SUPPORTED", one["verdict"]
# two bursts never count
two = os.path.join(d, "two.jsonl")
open(two, "w").write("\n".join(json.dumps(x) for x in lines[:2]) + "\n")
none = scoreboard.score(tg.load(tfile)[0], elpath, two, me, t0, t1, 0.0, ts)
assert none["rows"] == [] and none["verdict"] == "NO FIT"

# the advisor finds those passes and a pointing
items, missing = advise.collect(tg.load(tfile), elpath, me, start, 96, 10.0, ts)
assert items and not missing
best = advise.best_single(items, 30.0)
assert best and best[0][0] > 0
print("investigate OK: winner 70001 offset %+.0f Hz rms %.1f, verdict %s, ratio %s, calibration %.0f, %d passes, aim az %d el %d" % (
    r["rows"][0]["offset"], r["rows"][0]["rms"], r["verdict"], "%.1f" % r["ratio"] if r["ratio"] else "-", c["offset_hz"], len(items), best[0][1], best[0][2]))
