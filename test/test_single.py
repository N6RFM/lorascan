# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/single.py: candidates for one detection come from the predicted Doppler."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import single
from retune_scheduler import load_elements
from skyfield.api import load, wgs84

ep = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000")
omm = dict(OBJECT_NAME="OBJECT AA", OBJECT_ID="2025-313AA", EPOCH=ep, MEAN_MOTION=15.245, ECCENTRICITY=0.0012, INCLINATION=97.39,
           RA_OF_ASC_NODE=275.1, ARG_OF_PERICENTER=245.0, MEAN_ANOMALY=114.9, EPHEMERIS_TYPE=0, CLASSIFICATION_TYPE="U",
           NORAD_CAT_ID=67272, ELEMENT_SET_NO=999, REV_AT_EPOCH=3000, BSTAR=0.0001, MEAN_MOTION_DOT=0.0001, MEAN_MOTION_DDOT=0)
path = os.path.join(tempfile.mkdtemp(), "e.json")
json.dump([omm, dict(omm, OBJECT_NAME="STARLINK-1", NORAD_CAT_ID=5)], open(path, "w"))
ts = load.timescale()
sats = load_elements(path, ts)
me = wgs84.latlon(32.94, -97.13, 210)
t0 = datetime.now(timezone.utc)
# find a moment with the satellite up, then check the Doppler fit is recovered from a synthetic measurement
for k in range(0, 3 * 86400, 30):
    when = t0 + timedelta(seconds=k)
    rows = single.candidates(sats, me, when, 436.703e6, 436.703e6, tol_hz=1e6, ts=ts)
    if rows:
        break
assert rows and rows[0][1] == 67272 and all(r[2] != "STARLINK-1" for r in rows), rows
dop = rows[0][4]
assert abs(dop) < 12000, dop                                                   # LEO Doppler at 437 MHz is under about 10 kHz
hit = single.candidates(sats, me, when, 436.703e6 + dop + 400.0, 436.703e6, tol_hz=1000.0, ts=ts)
assert [r[1] for r in hit] == [67272] and abs(hit[0][0] - 400.0) < 1.0, hit    # a measurement 400 Hz off its predicted Doppler
miss = single.candidates(sats, me, when, 436.703e6 + dop + 8000.0, 436.703e6, tol_hz=1000.0, ts=ts)
assert miss == [], miss                                                        # 8 kHz off: ruled out
assert len(single.candidates(sats, me, when, 436.703e6, 436.703e6, tol_hz=1e6, starlink=True, ts=ts)) == 2
print("single OK")
