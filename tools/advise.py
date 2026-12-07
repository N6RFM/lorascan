#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Pointing advisor: which passes of your targets are worth having, and where to point the beam.

    python3 tools/advise.py active.json --lat 32.94 --lon -97.13 --alt 210 [--hours 72] [--targets targets.json]
        [--name 257F] [--az 85 --el 35] [--width 30] [--min-el 10]

For every pass of a target's candidate objects it prints the time, the elevation, the sky track and how long it stays in a
fixed beam at --az/--el (what you have now).  Then it searches for the single fixed pointing that holds the most target
pass-time over the window ("where to aim once"), and the best pointing for each pass alone (what a rotor would do).
Rotor control stays in groundtrack: approve the passes you want with its plan_passes.py.
"""
import argparse
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np                               # noqa: E402
import passes as pz                              # noqa: E402
import targets as tg                             # noqa: E402
from retune_scheduler import load_elements       # noqa: E402
from skyfield.api import load, wgs84             # noqa: E402

STEP_S = 20.0


def collect(rows, elements, me, start, hours, min_el, ts=None):
    """[(target name, pass dict)] for every pass of every target's candidates, sorted by rise time."""
    ts = ts or load.timescale()
    allsats = load_elements(elements, ts)
    out, missing = [], []
    for t in rows:
        sats = {n: allsats[n] for n in t["norad"] if n in allsats}
        missing += [(t["name"], n) for n in t["norad"] if n not in allsats]
        for p in pz.predict(sats, me, start, hours, min_el, STEP_S, ts):
            out.append((t["name"], p))
    out.sort(key=lambda x: x[1]["rise"])
    return out, missing


def best_single(items, width, el_range=(5, 85)):
    """The fixed (az, el) that holds the most pass-seconds over all items: [(seconds, az, el, {target: seconds})], best first."""
    paths = [(n, np.asarray(p["path"], dtype=float)) for n, p in items if p["path"]]
    res = []
    for az in range(0, 360, 5):
        for el in range(el_range[0], el_range[1] + 1, 5):
            per = {}
            for n, a in paths:
                k = int(np.count_nonzero(pz._sep(a[:, 0], a[:, 1], az, el) <= width / 2.0))
                per[n] = per.get(n, 0.0) + k * STEP_S
            res.append((sum(per.values()), az, el, per))
    res.sort(key=lambda r: -r[0])
    out = []
    for r in res:                       # skip near-duplicates of an earlier pick
        if all(abs(r[1] - o[1]) > 20 or abs(r[2] - o[2]) > 15 for o in out):
            out.append(r)
        if len(out) == 3:
            break
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("elements")
    ap.add_argument("--lat", type=float, required=True); ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--targets", default=tg.DEFAULT)
    ap.add_argument("--name", help="only this target")
    ap.add_argument("--hours", type=float, default=72.0)
    ap.add_argument("--min-el", type=float, default=10.0)
    ap.add_argument("--width", type=float, default=30.0, help="beam full width, degrees (the 11-element M2 yagi: about 30)")
    ap.add_argument("--az", type=float, help="your current beam azimuth")
    ap.add_argument("--el", type=float, help="your current beam elevation")
    a = ap.parse_args(argv)
    rows = tg.load(a.targets)
    if a.name:
        rows = [tg.find(rows, a.name)]
    rows = [t for t in rows if t["norad"]]
    me = wgs84.latlon(a.lat, a.lon, a.alt)
    now = datetime.now(timezone.utc)
    items, missing = collect(rows, a.elements, me, now, a.hours, a.min_el)
    for n, norad in missing:
        print("(%s: NORAD %d is not in %s)" % (n, norad, a.elements))
    if not items:
        print("no passes above %g deg in the next %g h" % (a.min_el, a.hours))
        return 1
    fixed = a.az is not None and a.el is not None
    print("passes above %g deg, next %g h (local time)%s\n" % (a.min_el, a.hours,
          "; in-beam = seconds inside a %g deg beam at az %g el %g" % (a.width, a.az, a.el) if fixed else ""))
    print("%-7s %-10s %-10s %-10s %6s  %-24s %s" % ("target", "rise", "peak", "set", "max el", "rises > peaks > sets", "in-beam" if fixed else ""))
    for n, p in items:
        f = lambda d: d.astimezone().strftime("%a %H:%M")                    # noqa: E731
        trk = " > ".join("%s %.0f" % (pz.compass(x), x) for x in p["az"])
        ib = ""
        if fixed:
            w = pz.beam_window(p["path"], STEP_S, a.az, a.el, a.width)
            ib = "%4.0f s" % w["seconds"] if w["seconds"] else "   -"
        print("%-7s %-10s %-10s %-10s %5.0f d  %-24s %s" % (n, f(p["rise"]), f(p["peak"]), f(p["set"]), p["max_el"], trk, ib))
    print("\nwhere to aim ONCE (a fixed beam holding the most target pass-time over the window):")
    for sec, az, el, per in best_single(items, a.width):
        print("  az %3d el %2d: %4.0f s total   %s" % (az, el, sec, "  ".join("%s %.0f s" % (k, v) for k, v in sorted(per.items()))))
    print("\nbest fixed aim for each pass alone (what a rotor would do) is in groundtrack: it points at AOS and leads the pass.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
