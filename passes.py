#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""When can I hear it?  List upcoming passes of satellites whose name contains a word.

    python3 passes.py --elements active.json --lat 40.0 --lon -90.0 --alt 200 --name PROVES

Times are printed in this computer's local time zone.  Elements older than a few days drift by minutes,
so re-download the catalog first (celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json).
"""
import argparse
from datetime import datetime, timedelta, timezone

from skyfield.api import load, wgs84

from retune_scheduler import load_elements


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--elements", required=True)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--name", default="PROVES", help="case-insensitive part of the satellite name")
    ap.add_argument("--hours", type=float, default=24.0)
    ap.add_argument("--min-el", type=float, default=5.0)
    a = ap.parse_args(argv)

    ts = load.timescale()
    sats = {n: s for n, s in load_elements(a.elements, ts).items() if a.name.lower() in (s.name or "").lower()}
    if not sats:
        print(f"no object with '{a.name}' in its name in {a.elements}")
        return 1
    me = wgs84.latlon(a.lat, a.lon, a.alt)
    now = datetime.now(timezone.utc)
    t0, t1 = ts.from_datetime(now), ts.from_datetime(now + timedelta(hours=a.hours))
    rows = []
    for n, s in sats.items():
        age = (t0 - s.epoch)
        times, events = s.find_events(me, t0, t1, altitude_degrees=a.min_el)
        rise = peak = None
        for t, e in zip(times, events):
            if e == 0:
                rise = t
            elif e == 1:
                peak = t
            elif e == 2 and rise is not None and peak is not None:
                el = (s - me).at(peak).altaz()[0].degrees
                rows.append((rise.utc_datetime(), peak.utc_datetime(), t.utc_datetime(), el, s.name, n, age))
                rise = peak = None
    for n, s in sats.items():
        print(f"{s.name} (NORAD {n}): elements are {(t0 - s.epoch):.1f} days old")
    print(f"\npasses above {a.min_el:g} deg in the next {a.hours:g} h  (local time)")
    print(f"{'rise':<9} {'peak':<9} {'set':<9} {'max el':>6}  satellite")
    for r in sorted(rows):
        f = lambda d: d.astimezone().strftime("%a %H:%M")             # noqa: E731
        print(f"{f(r[0]):<9} {f(r[1]):<9} {f(r[2]):<9} {r[3]:5.0f}d  {r[4]}")
    if not rows:
        print("  none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
