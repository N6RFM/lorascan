# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""A satellite whose elements are a few seconds along-track is recovered by the time-offset fit."""
import os
import sys

import numpy as np
from skyfield.api import EarthSatellite, load, wgs84

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import identify  # noqa: E402

ts = load.timescale()
obs = wgs84.latlon(41.68, -71.27, 20)
L = [l.rstrip() for l in open(os.path.join(os.path.dirname(__file__), "cat.tle")) if l.strip()]
sat = EarthSatellite(L[1], L[2], L[0], ts)
t0 = ts.utc(2026, 12, 8, 3, 40)
tt = ts.tt_jd(t0.tt + np.arange(0, 600, 20) / 86400.0)
TRUE = 12.0
d = (sat - obs).at(ts.tt_jd(tt.tt + TRUE / 86400.0))
rr = (d.position.km * d.velocity.km_per_s).sum(axis=0) / np.linalg.norm(d.position.km, axis=0)
f = 436.55e6 * (1 - rr / identify.C_KM_S)
plain = identify.fit_candidate(sat, obs, ts, tt, f)
b = identify.best_offset(sat, obs, ts, tt, f, span=30, step=2)
assert abs(b["dt"] - TRUE) <= 2 and b["rms"] < plain["rms"] / 3, (b, plain)
print("offset OK", b["dt"], round(plain["rms"]), "->", round(b["rms"]))
