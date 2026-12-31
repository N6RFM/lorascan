#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Screen every object in an elements file against the bursts of one transmitter, across all its passes.

For a transmitter heard only one or two frames per pass (too few for passfit), this uses all of its frames together:
an object is a candidate only if it was above the horizon at (nearly) every burst, and its Doppler then explains the
measured frequencies with one constant offset (the transmitter's own error).  Objects are ranked by the rms about that offset.

    python3 tools/screen.py active.json detections.jsonl --lat 40.0 --lon -90.0 --alt 200 --hdr 35 --f0 435.05e6 \\
        --since 2026-12-07T00:00:00 [--until ...] [--span-khz 60] [--min-visible 1.0] [--top 15]

A tight rms over many bursts on different days is a lead, not a proof: a transmitter whose carrier drifts from day to day
will spread, and a dense shell of similar orbits will give several equal candidates.
"""
import argparse
import json
import os
import statistics
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np                                   # noqa: E402
from skyfield.api import load, wgs84                 # noqa: E402

from retune_scheduler import load_elements           # noqa: E402

C = 299792.458


def parse_t(x):
    if isinstance(x, (int, float)):
        return datetime.fromtimestamp(x, timezone.utc)
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def screen(els, ts, me, dets, f0, min_visible=1.0):
    """[(norad, name, visible, n, offset_hz, rms_hz)] best first; dets = [(datetime, f_hz)]."""
    t = ts.from_datetimes([d[0] for d in dets])
    meas = np.array([d[1] for d in dets])
    out = []
    for n, s in els.items():
        try:
            diff = (s - me).at(t)
            alt = diff.altaz()[0].degrees
            pos, vel = diff.position.km, diff.velocity.km_per_s
            rr = np.sum(pos * vel, axis=0) / np.linalg.norm(pos, axis=0)
        except Exception:                              # noqa: BLE001  (a decayed or broken element set)
            continue
        vis = alt > 0
        k = int(vis.sum())
        if k < max(3, int(np.ceil(min_visible * len(dets)))):
            continue
        err = meas[vis] - f0 * (1.0 - rr[vis] / C)
        med = float(np.median(err))
        rms = float(np.sqrt(np.mean((err - med) ** 2)))
        out.append((n, getattr(s, "name", ""), k, len(dets), med, rms))
    out.sort(key=lambda r: r[5])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("elements"); ap.add_argument("detections")
    ap.add_argument("--lat", type=float, required=True); ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--hdr", required=True, help="payload starts with this hex (the first byte, for example 35)")
    ap.add_argument("--f0", type=float, required=True, help="nominal transmit frequency, Hz (for example 435.05e6)")
    ap.add_argument("--span-khz", type=float, default=60.0, help="only detections within this many kHz of --f0")
    ap.add_argument("--since"); ap.add_argument("--until")
    ap.add_argument("--include-bad", action="store_true", help="also use frames whose CRC failed")
    ap.add_argument("--min-visible", type=float, default=1.0, help="fraction of the bursts an object must have been above the horizon for (default 1.0)")
    ap.add_argument("--top", type=int, default=15)
    a = ap.parse_args(argv)

    ts = load.timescale()
    els = load_elements(a.elements, ts)
    me = wgs84.latlon(a.lat, a.lon, a.alt)
    t0 = parse_t(a.since) if a.since else None
    t1 = parse_t(a.until) if a.until else None
    dets, seen = [], set()
    with open(a.detections) as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            d = json.loads(ln)
            key = (d.get("t"), round(d.get("f_hz") or 0), d.get("payload_hex"))
            if key in seen:
                continue
            seen.add(key)
            if not (d.get("payload_hex") or "").lower().startswith(a.hdr.lower()):
                continue
            if not (d.get("crc_ok") or a.include_bad) or abs((d.get("f_hz") or 0) - a.f0) > a.span_khz * 1e3:
                continue
            t = parse_t(d["t"])
            if (t0 and t < t0) or (t1 and t > t1):
                continue
            dets.append((t, float(d["f_hz"])))
    dets.sort()
    if len(dets) < 3:
        print("only %d matching frames" % len(dets)); return 1
    days = sorted(set(d[0].strftime("%m-%d") for d in dets))
    print("%d frames on %d days, %s to %s UTC; %d objects in %s; nominal %.4f MHz"
          % (len(dets), len(days), dets[0][0].strftime("%m-%d %H:%M"), dets[-1][0].strftime("%m-%d %H:%M"), len(els), a.elements, a.f0 / 1e6))
    rows = screen(els, ts, me, dets, a.f0, a.min_visible)
    print("objects above the horizon at %s of the bursts: %d" % ("all" if a.min_visible >= 1 else "%.0f%%" % (a.min_visible * 100), len(rows)))
    print("%-7s %-24s %7s %10s %9s" % ("NORAD", "name", "visible", "offset Hz", "rms Hz"))
    for n, name, k, tot, med, rms in rows[:a.top]:
        print("%-7d %-24s %3d/%-3d %+10.0f %9.0f" % (n, name[:24], k, tot, med, rms))
    return 0


if __name__ == "__main__":
    sys.exit(main())
