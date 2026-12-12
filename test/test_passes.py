# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""passes.py: pass prediction, the fixed-beam window and the best fixed pointing."""
import json
import os
import sys
import tempfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import passes
from retune_scheduler import load_elements
from skyfield.api import load, wgs84

RAAN_OFFSET = float(os.environ.get("RAAN_OFFSET", 0))        # the orbit plane follows the sidereal time, so the geometry is the same at any hour
ep = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000")
omm = dict(OBJECT_NAME="OBJECT AA", OBJECT_ID="2025-313AA", EPOCH=ep, MEAN_MOTION=15.245, ECCENTRICITY=0.0012, INCLINATION=97.39,
           RA_OF_ASC_NODE=(load.timescale().now().gmst * 15.0 + RAAN_OFFSET) % 360.0, ARG_OF_PERICENTER=245.0, MEAN_ANOMALY=114.9, EPHEMERIS_TYPE=0, CLASSIFICATION_TYPE="U",
           NORAD_CAT_ID=67272, ELEMENT_SET_NO=999, REV_AT_EPOCH=3000, BSTAR=0.0001, MEAN_MOTION_DOT=0.0001, MEAN_MOTION_DDOT=0)
path = os.path.join(tempfile.mkdtemp(), "e.json")
json.dump([omm], open(path, "w"))
ts = load.timescale()
sats = load_elements(path, ts)
me = wgs84.latlon(40.0, -90.0, 200)
rows = passes.predict(sats, me, datetime.now(timezone.utc), 48, 5.0, step_s=10, ts=ts)
assert len(rows) >= 4, len(rows)                                                  # a sun-synchronous orbit passes this site several times in two days
for r in rows:
    assert r["rise"] < r["peak"] < r["set"] and r["max_el"] >= 5.0 and r["dir"] in ("ASC", "DESC")
    assert len(r["path"]) >= 2 and abs(r["path"][0][1] - 5.0) < 1.5               # the path starts at the elevation threshold
    assert max(p[1] for p in r["path"]) <= r["max_el"] + 0.5
assert [r["rise"] for r in rows] == sorted(r["rise"] for r in rows)
# a beam pointed at the peak direction holds the satellite; one pointed the other way never does
r = max(rows, key=lambda x: x["max_el"])
pk = r["path"][len(r["path"]) // 2]
on = passes.beam_window(r["path"], 10, pk[0], pk[1], 40)
assert on["seconds"] > 0 and on["closest"] < 3, on
off = passes.beam_window(r["path"], 10, (pk[0] + 180) % 360, 45, 20)
assert off["seconds"] == 0 and off["first"] is None, off
best = passes.best_pointing(r["path"], 10, 40)
assert best["seconds"] >= on["seconds"] - 10, (best, on)
assert passes.compass(0) == "N" and passes.compass(90) == "E" and passes.compass(359) == "N" and passes.compass(135) == "SE"
assert passes.is_generic_name("OBJECT D") and passes.is_generic_name("Object AG") and passes.is_generic_name("2026-257D") and passes.is_generic_name("") and passes.is_generic_name("UNKNOWN")
assert not passes.is_generic_name("POLYTECH UNIVERSE-3") and not passes.is_generic_name("FOSSASAT-2E24") and not passes.is_generic_name("ISS (ZARYA)")
print("passes OK")
