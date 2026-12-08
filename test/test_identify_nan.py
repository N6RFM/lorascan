# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""An object whose position is NaN at the detection times must not scramble the ranking."""
import datetime as dt
import os
import sys

import numpy as np
from skyfield.api import EarthSatellite, load, wgs84

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import identify  # noqa: E402

ts = load.timescale()
obs = wgs84.latlon(41.68, -71.27, 20)
L = [l.rstrip() for l in open(os.path.join(os.path.dirname(__file__), "cat.tle")) if l.strip()]
sats = {}
for i in range(0, len(L) - 2, 3):
    s = EarthSatellite(L[i + 1], L[i + 2], L[i], ts)
    sats[int(L[i + 1][2:7])] = s


class Nan:                                   # stands in for a decayed object: Skyfield returns NaN, no exception
    name = "DECAYED"

    def __sub__(self, other):
        return self

    def at(self, tt):
        class D:
            def altaz(s):
                return (type("A", (), {"degrees": np.full(len(tt.tt), np.nan)})(), None, None)
            position = type("P", (), {"km": np.full((3, len(tt.tt)), np.nan)})()
            velocity = type("V", (), {"km_per_s": np.full((3, len(tt.tt)), np.nan)})()
        return D()


t0 = ts.from_datetime(dt.datetime(2026, 12, 8, 3, 40, tzinfo=dt.timezone.utc))
tt = ts.tt_jd(t0.tt + np.arange(0, 0.5, 1 / 1440))
sat = sats[25544]
alt = (sat - obs).at(tt).altaz()[0].degrees
i0 = int(np.where(alt > 10)[0][0])
ti = ts.tt_jd(tt.tt[i0] + np.arange(6) / 1440)
d = (sat - obs).at(ti)
rr = (d.position.km * d.velocity.km_per_s).sum(axis=0) / np.linalg.norm(d.position.km, axis=0)
f = 436.55e6 * (1 - rr / 299792.458)
group = [dict(_t=t, f_hz=float(x), crc_ok=True) for t, x in zip(ti.utc_datetime(), f)]
els = dict(sats)
for k in range(1, 40):                       # many poisoned objects, placed first
    els = {900000 + k: Nan(), **els}
out, n, _ = identify.identify_group(group, els, obs, ts)
assert out[0]["norad"] == 25544, [(r["norad"], r["rms"]) for r in out]
assert all(np.isfinite(r["rms"]) for r in out)
print("identify nan OK")
