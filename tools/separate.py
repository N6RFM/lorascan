#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Which coming passes can tell one object from its rivals?

When a first byte is only "likely" an object, the rival objects (the other satellites of the launch, or a chance fit like a
Flock) fly Doppler curves that are almost the same, and a fit cannot tell them apart.  This lists the coming passes at your station
and, for each, how far apart the curves are: the rms difference between the target's predicted Doppler and each rival's,
after the best constant is taken out (the fit leaves the carrier free).  A pass whose separation is well above the usual fit rms
(10 to 60 Hz for a good fit) is worth recording; a pass under it is not.  A rival that is below the horizon while the target is
up cannot be heard, so it counts as separated.

    python3 tools/separate.py --norad 64883 64895 64882 64884 --elements active.json --lat 40.0 --lon -90.0 --alt 200 --mhz 435.5
    python3 tools/separate.py --norad 67275 66718 --elements active.json --lat 40.0 --lon -90.0 --alt 200 --mhz 435.84 --hours 72

The first --norad is the target; the others are its rivals (--all-pairs compares every pair, for four units of one launch).
It prints each pass of the target above --min-el, the age of the elements at the pass (under about 12 hours at 500 km, or the
along-track error is as large as the separation), and the separation against each rival.  Passes under --need Hz are left out
unless --all.  --from gives a start time (default now).
"""
import argparse
import itertools
import os
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
from skyfield.api import load, wgs84

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from retune_scheduler import load_elements  # noqa: E402

C_KMS = 299792.458


def doppler(sat, obs, tt, f0_hz):
    """(Doppler in Hz at the receiver, elevation in degrees) for a satellite at the times tt."""
    topo = (sat - obs).at(tt)
    pos = topo.position.km
    vel = topo.velocity.km_per_s
    rng = np.sqrt((pos ** 2).sum(axis=0))
    rr = (pos * vel).sum(axis=0) / rng
    el = topo.altaz()[0].degrees
    return -f0_hz * rr / C_KMS, el


def separation(fa, ea, fb, eb, min_samples=6):
    """rms of the difference of two Doppler curves, one constant removed, where both are above the horizon (None: not enough)."""
    both = (ea > 0) & (eb > 0)
    if both.sum() < min_samples:
        return None
    d = (fa - fb)[both]
    return float(np.sqrt(((d - d.mean()) ** 2).mean()))


def passes(sat, obs, ts, t0, t1, min_el):
    """[(rise, set, culmination elevation)] of a satellite above the horizon between two skyfield times."""
    t, ev = sat.find_events(obs, t0, t1, altitude_degrees=0.0)
    out, cur = [], {}
    for ti, e in zip(t, ev):
        if e == 0:
            cur = {"rise": ti}
        elif e == 1 and "rise" in cur:
            cur["culm"] = ti
        elif e == 2 and "rise" in cur and "culm" in cur:
            el = (sat - obs).at(cur["culm"]).altaz()[0].degrees
            if el >= min_el:
                out.append((cur["rise"], ti, float(el)))
            cur = {}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--norad", type=int, nargs="+", required=True, help="the target first, then its rivals")
    ap.add_argument("--elements", default="active.json")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--mhz", type=float, default=436.0, help="the transmitter's frequency (the separation hardly depends on it)")
    ap.add_argument("--hours", type=float, default=48.0, help="how far ahead to look (default 48)")
    ap.add_argument("--from", dest="start", help="start time, ISO UTC (default now)")
    ap.add_argument("--min-el", type=float, default=20.0, help="leave out passes whose highest point is lower than this (default 20)")
    ap.add_argument("--need", type=float, default=150.0, help="smallest separation worth a pass, Hz rms (default 150)")
    ap.add_argument("--all", action="store_true", help="print every pass, also those under --need")
    ap.add_argument("--all-pairs", action="store_true", help="compare every pair of the listed objects, not only the target against each rival")
    ap.add_argument("--step", type=float, default=5.0, help="seconds between samples (default 5)")
    a = ap.parse_args(argv)
    if len(a.norad) < 2:
        ap.error("give the target and at least one rival after --norad")

    ts = load.timescale()
    els = load_elements(a.elements, ts)
    miss = [n for n in a.norad if n not in els]
    if miss:
        print("not in %s: %s" % (a.elements, " ".join(map(str, miss))))
        return 1
    obs = wgs84.latlon(a.lat, a.lon, a.alt)
    start = datetime.now(timezone.utc) if not a.start else datetime.fromisoformat(a.start.replace("Z", "+00:00"))
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    t0 = ts.from_datetime(start)
    t1 = ts.from_datetime(start + timedelta(hours=a.hours))
    target = els[a.norad[0]]
    pairs = list(itertools.combinations(a.norad, 2)) if a.all_pairs else [(a.norad[0], r) for r in a.norad[1:]]
    f0 = a.mhz * 1e6
    name = lambda n: (getattr(els[n], "name", "") or str(n))[:14]
    print("target %d %s, %s UTC for %g h, %.3f MHz, passes above %g deg; separation = rms Hz after one constant is removed" % (
        a.norad[0], name(a.norad[0]), start.strftime("%Y-%m-%d %H:%M"), a.hours, a.mhz, a.min_el))
    shown = 0
    for rise, sett, el in passes(target, obs, ts, t0, t1, a.min_el):
        n = max(int((sett.tt - rise.tt) * 86400 / a.step), 8)
        tt = ts.tt_jd(np.linspace(rise.tt, sett.tt, n))
        curves = {k: doppler(els[k], obs, tt, f0) for k in a.norad}
        seps = []
        for p, q in pairs:
            s = separation(curves[p][0], curves[p][1], curves[q][0], curves[q][1])
            seps.append((p, q, s))
        worst = min((s for _, _, s in seps if s is not None), default=None)
        if worst is not None and worst < a.need and not a.all:
            continue
        shown += 1
        age = (rise.utc_datetime() - els[a.norad[0]].epoch.utc_datetime()).total_seconds() / 3600.0
        flag = "" if age < 12 else "   elements %.0f h old at the pass: refresh first" % age
        print("\n%s .. %s UTC  max el %3.0f deg%s" % (rise.utc_datetime().strftime("%Y-%m-%d %H:%M:%S"),
                                                     sett.utc_datetime().strftime("%H:%M:%S"), el, flag))
        for p, q, s in seps:
            who = "%d %s vs %d %s" % (p, name(p), q, name(q))
            print("    %-44s %s" % (who, "one is below the horizon: separated" if s is None else "%7.0f Hz" % s))
    if not shown:
        print("no pass in the window separates them by %g Hz (try --hours 96, a lower --min-el or --need, or --all)" % a.need)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
