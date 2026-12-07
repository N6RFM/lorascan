#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Receiver calibration: the frequency offset of THIS receiver, measured on a satellite whose identity is certain.

    python3 tools/calib.py active.json detections.jsonl --lat .. --lon .. --alt .. \\
        --norad 101391 --f0 436.350 [--hdr 4d] [--since ISO] [--until ISO] [--out calibration.json]

Fits the reference satellite per pass (free offset), takes the median offset over the passes that fit well, and writes it to
calibration.json.  scoreboard.py then subtracts it, so a target's offset shows the transmitter's own error and two stations
can be compared.  The reference must be a satellite you are sure of (the Texas fits of 257D were used for this): the offset
is the receiver clock plus that transmitter's error, so a drifting transmitter gives a drifting calibration.
"""
import argparse
import json
import os
import statistics
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import fitlib                                    # noqa: E402
from retune_scheduler import load_elements       # noqa: E402
from skyfield.api import load, wgs84             # noqa: E402

GOOD_RMS_HZ = 60.0       # a pass fits the reference well enough to calibrate on
MIN_PASSES = 2


def calibrate(elements, detections, me, norad, f0, t0, t1, span_hz=30e3, hdr=None, ts=None):
    """-> dict(offset_hz, passes, spread_hz, offsets) or None if fewer than MIN_PASSES good passes."""
    ts = ts or load.timescale()
    sats = load_elements(elements, ts)
    if norad not in sats:
        raise SystemExit("NORAD %d is not in %s" % (norad, elements))
    dets = fitlib.load_detections(detections, t0, t1, f0, span_hz, hdr)
    offs = []
    for g in fitlib.split_passes(dets):
        r = fitlib.fit_pass({norad: sats[norad]}, me, ts, g, f0).get(norad)
        if r and r["rms"] <= GOOD_RMS_HZ:
            offs.append(r["offset"])
    if len(offs) < MIN_PASSES:
        return None
    return dict(offset_hz=statistics.median(offs), passes=len(offs),
                spread_hz=statistics.pstdev(offs), offsets=[round(o) for o in offs])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("elements"); ap.add_argument("detections")
    ap.add_argument("--lat", type=float, required=True); ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--norad", type=int, required=True, help="the reference satellite")
    ap.add_argument("--f0", type=float, required=True, help="its nominal frequency, MHz")
    ap.add_argument("--hdr", help="frame-header hex filter")
    ap.add_argument("--span-khz", type=float, default=30.0)
    ap.add_argument("--since"); ap.add_argument("--until")
    ap.add_argument("--out", default="calibration.json")
    ap.add_argument("--station", default="", help="label stored in the file (e.g. Texas)")
    a = ap.parse_args(argv)
    t1 = fitlib.parse_t(a.until) if a.until else datetime.now(timezone.utc)
    t0 = fitlib.parse_t(a.since) if a.since else t1 - timedelta(days=14)
    r = calibrate(a.elements, a.detections, wgs84.latlon(a.lat, a.lon, a.alt), a.norad, a.f0 * 1e6, t0, t1,
                  a.span_khz * 1e3, a.hdr)
    if r is None:
        print("fewer than %d passes fitted the reference to under %g Hz rms: nothing written" % (MIN_PASSES, GOOD_RMS_HZ))
        return 1
    r.update(norad=a.norad, f0_mhz=a.f0, station=a.station, when=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    with open(a.out, "w") as f:
        json.dump(r, f, indent=1)
    print("calibration %+.0f Hz (%d passes, spread %.0f Hz; per pass %s) -> %s" % (
        r["offset_hz"], r["passes"], r["spread_hz"], r["offsets"], a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
