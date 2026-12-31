#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""List the passes of one satellite over your station and count what the log heard in each.

For a satellite that TinyGS or SatNOGS lists but we never matched: did it pass overhead, and was anything logged on its channels
during those passes?  Frames are counted when their frequency lies in a --mhz window (repeat it for more channels; none = any frame).

    python3 tools/passlist.py --norad 64886 --since 2026-12-04 --mhz 435.80 435.93 --mhz 437.30 437.42 \
        --elements-dir elements-archive --lat 40.0 --lon -90.0 --alt 200
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

from skyfield.api import load, wgs84

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import epochs  # noqa: E402
from retune_scheduler import load_elements  # noqa: E402


def passes_of(sat, obs, ts, t0, t1, min_el):
    """[(rise, set, max elevation)] as datetimes (UTC) for the passes reaching min_el degrees."""
    times, events = sat.find_events(obs, t0, t1, altitude_degrees=0.0)
    out, rise, peak = [], None, 0.0
    for t, e in zip(times, events):
        if e == 0:
            rise, peak = t, 0.0
        elif e == 1:
            peak = float((sat - obs).at(t).altaz()[0].degrees)
        elif e == 2 and rise is not None:
            if peak >= min_el:
                out.append((rise.utc_datetime(), t.utc_datetime(), peak))
            rise = None
    return out


def count_frames(path, windows, t_from, t_to):
    """(all, crc_ok) frames logged between two UTC datetimes with a frequency in one of the windows (MHz)."""
    n = ok = 0
    a, b = t_from.strftime("%Y-%m-%dT%H:%M:%S"), t_to.strftime("%Y-%m-%dT%H:%M:%S")
    with open(path) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            f = d.get("f_hz")
            if f is None or not (a <= d["t"][:19] <= b):
                continue
            if windows and not any(lo <= f / 1e6 <= hi for lo, hi in windows):
                continue
            n += 1
            ok += bool(d.get("crc_ok"))
    return n, ok


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--norad", type=int, required=True)
    ap.add_argument("--since", required=True, help="first day, YYYY-MM-DD (UTC)")
    ap.add_argument("--until", help="last day, YYYY-MM-DD (UTC); default now")
    ap.add_argument("--mhz", type=float, nargs=2, action="append", metavar=("LO", "HI"))
    ap.add_argument("--min-el", type=float, default=10.0)
    ap.add_argument("--detections", default="detections.jsonl")
    ap.add_argument("--elements", default="active.json")
    ap.add_argument("--elements-dir")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    a = ap.parse_args(argv)
    d0 = datetime.strptime(a.since, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    d1 = datetime.strptime(a.until, "%Y-%m-%d").replace(tzinfo=timezone.utc) if a.until else datetime.now(timezone.utc)
    ts = load.timescale()
    obs = wgs84.latlon(a.lat, a.lon, a.alt)
    path, note = epochs.elements_for(a.elements, a.elements_dir, d0.replace(tzinfo=None), d1.replace(tzinfo=None))
    sats = load_elements(path, ts)
    if a.norad not in sats:
        print("%d is not in %s" % (a.norad, path))
        return 1
    print("%s (%d)  %s" % (getattr(sats[a.norad], "name", ""), a.norad, note))
    ps = passes_of(sats[a.norad], obs, ts, ts.from_datetime(d0), ts.from_datetime(d1), a.min_el)
    print("%d passes above %.0f degrees, %s to %s UTC; frames counted in %s" % (
        len(ps), a.min_el, d0.strftime("%Y-%m-%d"), d1.strftime("%Y-%m-%d"),
        ", ".join("%.2f-%.2f MHz" % tuple(w) for w in a.mhz) if a.mhz else "any frequency"))
    heard = 0
    print("%-17s %5s  %s" % ("rise UTC", "max el", "frames (CRC ok)"))
    for r, s, el in ps:
        n, ok = count_frames(a.detections, a.mhz, r, s)
        heard += bool(n)
        print("%-17s %5.0f   %d (%d)" % (r.strftime("%m-%d %H:%M"), el, n, ok))
    print("passes with any frame: %d of %d" % (heard, len(ps)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
