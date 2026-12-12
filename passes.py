#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""When can I hear it?  List upcoming passes of satellites whose name contains a word.

    python3 passes.py --elements active.json --lat 40.0 --lon -90.0 --alt 200 --name PROVES
    python3 passes.py --elements active.json --lat 40.0 --lon -90.0 --alt 200 --norad 67272,67278,101391 --hours 24

Times are printed in this computer's local time zone.  Elements older than a few days drift by minutes,
so re-download the catalog first (celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json).
"""
import argparse
import re
from datetime import datetime, timedelta, timezone

from skyfield.api import load, wgs84

from retune_scheduler import load_elements


_GENERIC = re.compile(r"^(object|unknown|tba|n/?a)\b[\s-]*[A-Z0-9]{0,4}$|^\d{4}-\d{3}[A-Z]{1,3}$", re.I)


def is_generic_name(name):
    """True for the placeholder names new objects carry in the catalogue ('OBJECT D', 'UNKNOWN', a bare designator like 2026-257D), as
    opposed to a name somebody gave the satellite."""
    n = (name or "").strip()
    return not n or bool(_GENERIC.match(n))


def compass(az):
    """16-point compass name of an azimuth in degrees."""
    return ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"][int((az % 360) / 22.5 + 0.5) % 16]


def _sep(az1, el1, az2, el2):
    """Angle in degrees between two sky directions (azimuth, elevation), vectorised."""
    import numpy as np
    a1, e1, a2, e2 = (np.radians(np.asarray(x, dtype=float)) for x in (az1, el1, az2, el2))
    c = np.sin(e1) * np.sin(e2) + np.cos(e1) * np.cos(e2) * np.cos(a1 - a2)
    return np.degrees(np.arccos(np.clip(c, -1.0, 1.0)))


def beam_window(path, step_s, az, el, width):
    """How long a pass stays inside a fixed beam pointed at (az, el) with full width `width` degrees (to the -3 dB points).

    path = [[azimuth, elevation], ...] sampled every step_s seconds.  Returns dict(seconds, first, last, closest) where
    first/last are the sample indices (times = rise + index*step_s) of the first and last sample inside the beam and
    closest is the smallest angle between the beam axis and the satellite; seconds is 0 when it never enters.
    """
    import numpy as np
    if not path:
        return dict(seconds=0.0, first=None, last=None, closest=None)
    a = np.asarray(path, dtype=float)
    sep = _sep(a[:, 0], a[:, 1], az, el)
    inside = np.nonzero(sep <= width / 2.0)[0]
    return dict(seconds=float(len(inside) * step_s), first=int(inside[0]) if len(inside) else None,
                last=int(inside[-1]) if len(inside) else None, closest=float(sep.min()))


def best_pointing(path, step_s, width, el_range=(5, 85)):
    """The fixed (azimuth, elevation) that keeps this pass inside a beam of full width `width` for the longest time."""
    import numpy as np
    if not path:
        return None
    a = np.asarray(path, dtype=float)
    best = None
    for az in range(0, 360, 5):
        for el in range(el_range[0], el_range[1] + 1, 5):
            n = int(np.count_nonzero(_sep(a[:, 0], a[:, 1], az, el) <= width / 2.0))
            if best is None or n > best[0]:
                best = (n, az, el)
    return dict(az=best[1], el=best[2], seconds=best[0] * step_s)


def predict(sats, me, start, hours=24.0, min_el=5.0, step_s=20.0, ts=None):
    """Passes of {norad: EarthSatellite} over the observer `me` (wgs84.latlon) from the datetime `start` for `hours`.

    Returns a list sorted by rise time; each pass is a dict: norad, name, rise/peak/set (UTC datetimes), max_el, az (azimuth
    at rise, peak, set), dir ("ASC" heading north or "DESC"), age_days (age of the elements at `start`) and path
    ([[azimuth, elevation], ...] every `step_s` seconds from rise to set, for a sky plot).
    """
    ts = ts or load.timescale()
    t0, t1 = ts.from_datetime(start), ts.from_datetime(start + timedelta(hours=hours))
    out = []
    for n, s in sats.items():
        age = float(t0 - s.epoch)
        times, events = s.find_events(me, t0, t1, altitude_degrees=min_el)
        rise = peak = None
        for t, e in zip(times, events):
            if e == 0:
                rise = t
            elif e == 1:
                peak = t
            elif e == 2 and rise is not None and peak is not None:
                el = (s - me).at(peak).altaz()[0].degrees
                az = [(s - me).at(x).altaz()[1].degrees for x in (rise, peak, t)]
                lat0, lat1 = (wgs84.subpoint(s.at(x)).latitude.degrees for x in (rise, t))
                path = []
                if step_s:
                    n_pts = max(2, int((t.tt - rise.tt) * 86400.0 / step_s) + 1)
                    tt = ts.tt_jd([rise.tt + (t.tt - rise.tt) * i / (n_pts - 1) for i in range(n_pts)])
                    alt, azm, _ = (s - me).at(tt).altaz()
                    path = [[round(float(b), 1), round(float(a), 1)] for a, b in zip(alt.degrees, azm.degrees)]
                out.append(dict(norad=n, name=s.name or f"{n}", rise=rise.utc_datetime(), peak=peak.utc_datetime(),
                                set=t.utc_datetime(), max_el=float(el), az=[float(x) for x in az],
                                dir="ASC" if lat1 > lat0 else "DESC", age_days=age, path=path))
                rise = peak = None
    out.sort(key=lambda r: r["rise"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--elements", required=True)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--name", default="PROVES", help="case-insensitive part of the satellite name")
    ap.add_argument("--norad", default="", help="comma-separated NORAD numbers (used instead of --name; unnamed objects such as 2025-313AA need this)")
    ap.add_argument("--hours", type=float, default=24.0)
    ap.add_argument("--min-el", type=float, default=5.0)
    a = ap.parse_args(argv)

    ts = load.timescale()
    allsats = load_elements(a.elements, ts)
    if a.norad:
        want = {int(x) for x in a.norad.replace(" ", "").split(",") if x}
        sats = {n: s for n, s in allsats.items() if n in want}
    else:
        sats = {n: s for n, s in allsats.items() if a.name.lower() in (s.name or "").lower()}
    if not sats:
        print(f"no object {'numbered ' + a.norad if a.norad else 'with ' + repr(a.name) + ' in its name'} in {a.elements}")
        return 1
    me = wgs84.latlon(a.lat, a.lon, a.alt)
    now = datetime.now(timezone.utc)
    t0 = ts.from_datetime(now)
    rows = predict(sats, me, now, a.hours, a.min_el, step_s=0, ts=ts)
    for n, s in sats.items():
        print(f"{s.name} (NORAD {n}): elements are {(t0 - s.epoch):.1f} days old")
    print(f"\npasses above {a.min_el:g} deg in the next {a.hours:g} h  (local time)")
    # same style as N6RFM/groundtrack's plan_passes.py listing: "ASC  SE 135 > E 82 > NE 40" = heading north, rises south-east,
    # peaks east, sets north-east.  The elevation at rise and set is the --min-el threshold by definition, so only the peak is shown.
    print(f"{'rise':<10}{'peak':<10}{'set':<10}{'max el':>7}  {'':<5}{'rises > peaks > sets (azimuth)':<34}satellite")
    for r in rows:
        f = lambda d: d.astimezone().strftime("%a %H:%M")             # noqa: E731
        trk = " > ".join(f"{compass(x)} {x:.0f}" for x in r["az"])
        print(f"{f(r['rise']):<10}{f(r['peak']):<10}{f(r['set']):<10}{r['max_el']:5.0f} d  {r['dir']:<5}{trk:<34}{r['name']} ({r['norad']})")
    if not rows:
        print("  none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
