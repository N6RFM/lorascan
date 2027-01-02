#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Power-on moment of every CSTP beacon spacecraft in the log, grouped by channel and power-on time.  Fast: no Doppler fit.

A CSTP beacon carries its total uptime, so (time received - total uptime) is the moment the spacecraft first powered on, the
same for every beacon it ever sends (see the survey repository, docs/results.md).  Spacecraft of one launch power on within minutes of
each other, so a power-on a few hours off is a different spacecraft.  The table has one line per group of beacons that
share a channel (50 kHz) and a power-on time (within 20 minutes).

    python3 tools/poweron.py --log detections.jsonl
    python3 tools/poweron.py --log detections.jsonl --launch 2025-313 --min-frames 3
"""
import argparse
import os
import statistics
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import beaconfit  # noqa: E402


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def groups(rows, gap_s=1200.0, chan_mhz=0.05):
    """[(channel bucket, [(power-on, mhz, received)])] : by channel, then split where power-on jumps by more than gap_s."""
    by = {}
    for t, mhz, up, resets, frame, on, line in rows:
        if on is None:
            continue
        by.setdefault(round(mhz / chan_mhz), []).append((on, mhz, t))
    out = []
    for ch, lst in sorted(by.items()):
        lst.sort()
        cur = [lst[0]]
        for x in lst[1:]:
            if x[0] - cur[-1][0] > gap_s:
                out.append((ch, cur))
                cur = []
            cur.append(x)
        out.append((ch, cur))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", default="detections.jsonl")
    ap.add_argument("--launch", help="only power-on times near this launch, for example 2025-313")
    ap.add_argument("--min-frames", type=int, default=3, help="hide groups with fewer frames (default 3)")
    a = ap.parse_args(argv)
    rows = beaconfit.load(a.log)
    res = []
    for ch, lst in groups(rows):
        if len(lst) < a.min_frames:
            continue
        on = statistics.median(x[0] for x in lst)
        launch = beaconfit.launch_of(on) or "-"
        if a.launch and launch != a.launch:
            continue
        res.append((on, statistics.median(x[1] for x in lst), len(lst), min(x[0] for x in lst), max(x[0] for x in lst), launch))
    res.sort()
    print("%-19s %-8s %-9s %7s %12s  %s" % ("power-on (UTC)", "launch", "MHz", "frames", "spread (s)", "channel by 50 kHz"))
    for on, mhz, n, lo, hi, launch in res:
        print("%-19s %-8s %-9.4f %7d %12.0f" % (utc(on), launch, mhz, n, hi - lo))
    if not res:
        print("no CSTP beacons with a usable total uptime in %s" % a.log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
