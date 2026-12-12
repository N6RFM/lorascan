#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Fit every pass of one transmitter on its own: is the same object first on each pass?

A short burst fits several objects almost equally well (a lone satellite and a dense shell of others), so one good fit is a lead,
not an identification.  An identification holds when the same object is first on separate passes, ideally on different days.
This groups the 130-byte frames that start with one first byte into passes (a gap of more than 20 minutes starts a new one),
and runs fit_group.py on each pass that has enough frames.

    python3 tools/passfit.py --byte 4b --elements active.json --lat 40.0 --lon -90.0 --alt 200
    python3 tools/passfit.py --byte 4b --list              # only list the passes and their frame counts (no elements needed)

Only frames with a valid CRC are fitted (a bad CRC can change the first byte).  Passes with fewer than --min-frames are listed and skipped.
"""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))


def load_frames(path, byte):
    """[(time, MHz, crc_ok)] of the 130-byte frames whose first byte is `byte` (two hex digits), sorted by time."""
    out = []
    with open(path) as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            p = r.get("payload_hex") or ""
            if len(p) == 260 and p[:2].lower() == byte.lower():
                out.append((datetime.strptime(r["t"], "%Y-%m-%dT%H:%M:%S.%fZ"), r["f_hz"] / 1e6, bool(r.get("crc_ok"))))
    out.sort(key=lambda x: x[0])
    return out


def split_passes(frames, gap_min=20.0):
    """Group time-sorted frames into passes: a gap longer than gap_min minutes starts a new pass."""
    passes = []
    for fr in frames:
        if passes and fr[0] - passes[-1][-1][0] <= timedelta(minutes=gap_min):
            passes[-1].append(fr)
        else:
            passes.append([fr])
    return passes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--byte", required=True, help="first byte of the frames, two hex digits (for example 4b)")
    ap.add_argument("--detections", default="detections.jsonl")
    ap.add_argument("--elements", default="active.json")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--min-frames", type=int, default=4, help="fit passes with at least this many CRC-ok frames (default 4)")
    ap.add_argument("--gap", type=float, default=20.0, help="minutes of silence that start a new pass (default 20)")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--list", action="store_true", help="only list the passes")
    a = ap.parse_args(argv)
    frames = load_frames(a.detections, a.byte)
    if not frames:
        print("no 130-byte frames with first byte %s in %s" % (a.byte, a.detections))
        return 1
    if not a.list and (a.lat is None or a.lon is None):
        ap.error("--lat and --lon are needed to fit (or use --list)")
    for ps in split_passes([f for f in frames if f[2]], a.gap):
        t0, t1 = ps[0][0], ps[-1][0]
        head = "%s .. %s UTC  %d frame(s)  %.4f-%.4f MHz" % (t0.strftime("%Y-%m-%d %H:%M:%S"), t1.strftime("%H:%M:%S"), len(ps),
                                                            min(f for _, f, _ in ps), max(f for _, f, _ in ps))
        if len(ps) < a.min_frames:
            print("skip  " + head + "  (fewer than %d)" % a.min_frames)
            continue
        print("\n=== " + head)
        if a.list:
            continue
        lo, hi = min(f for _, f, _ in ps) - 0.003, max(f for _, f, _ in ps) + 0.003
        s, e = t0 - timedelta(seconds=30), t1 + timedelta(seconds=30)
        cmd = [sys.executable, os.path.join(HERE, "..", "fit_group.py"), "--detections", a.detections, "--elements", a.elements,
               "--lat", str(a.lat), "--lon", str(a.lon), "--alt", str(a.alt), "--mhz", "%.4f" % lo, "%.4f" % hi,
               "--utc", s.strftime("%H:%M:%S"), e.strftime("%H:%M:%S"), "--top", str(a.top)]
        out = subprocess.run(cmd, capture_output=True, text=True).stdout
        print("\n".join(x for x in out.splitlines() if "rms" in x or "best" in x)[:700])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
