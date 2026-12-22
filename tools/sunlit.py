#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Was the satellite in sunlight when a first byte was heard, and when it was not?

For an intermittent sender such as 2026-257G (first byte 49): takes the pass list written by tools/separate.py (--all),
the detections log and the first byte, and for each pass prints the share of the pass the satellite was in sunlight (the
rest is Earth's shadow, a cylinder, no penumbra) and whether a frame with that first byte was heard in it.  Frames heard
outside the listed passes (low passes) are listed with their own sunlight state.  Elements come from the archive set
nearest each pass (--elements-dir) or one file.

    .venv/bin/python tools/separate.py --norad 101394 101393 --elements active.json --lat 40.0 --lon -90.0 \\
        --from 2026-12-04T00:00:00 --hours 400 --all > passes.txt
    .venv/bin/python tools/sunlit.py --norad 101394 --passes passes.txt --detections detections.jsonl --byte 49 \\
        --elements-dir elements-archive
"""
import argparse
import json
import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
from skyfield.api import load

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import epochs  # noqa: E402
from retune_scheduler import load_elements  # noqa: E402

RE_EARTH = 6378.137
PASS_LINE = re.compile(r"^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d) \.\. (\d\d:\d\d:\d\d) UTC\s+max el\s+(\d+)")


def sun_vector(jd):
    """Unit vector to the Sun in the equatorial frame (low-precision formula, about 0.01 degree)."""
    n = np.asarray(jd) - 2451545.0
    L = np.radians(280.460 + 0.9856474 * n)
    g = np.radians(357.528 + 0.9856003 * n)
    lam = L + np.radians(1.915) * np.sin(g) + np.radians(0.020) * np.sin(2 * g)
    eps = np.radians(23.439 - 0.0000004 * n)
    return np.array([np.cos(lam), np.cos(eps) * np.sin(lam), np.sin(eps) * np.sin(lam)])


def sunlit(sat, ts, times):
    """Boolean array: True where the satellite is outside Earth's cylindrical shadow."""
    t = ts.utc(
        [x.year for x in times], [x.month for x in times], [x.day for x in times],
        [x.hour for x in times], [x.minute for x in times], [x.second + x.microsecond / 1e6 for x in times])
    pos = sat.at(t).position.km
    s = sun_vector(t.tt)
    along = (pos * s).sum(axis=0)
    perp = np.sqrt(np.maximum((pos * pos).sum(axis=0) - along ** 2, 0.0))
    return ~((along < 0) & (perp < RE_EARTH))


def read_passes(path):
    out = []
    for line in open(path):
        m = PASS_LINE.match(line.strip())
        if not m:
            continue
        a = datetime.fromisoformat(m.group(1) + "T" + m.group(2)).replace(tzinfo=timezone.utc)
        b = datetime.fromisoformat(m.group(1) + "T" + m.group(3)).replace(tzinfo=timezone.utc)
        if b < a:
            b += timedelta(days=1)
        out.append((a, b, int(m.group(4))))
    return out


def read_frames(path, byte):
    out = []
    for line in open(path):
        try:
            d = json.loads(line)
        except Exception:
            continue
        h = d.get("payload_hex") or ""
        if d.get("crc_ok") and len(h) == 260 and h[:2] == byte:
            out.append(datetime.fromisoformat(d["t"].replace("Z", "+00:00")))
    return sorted(out)


def sat_at(a, mid, ts, cache):
    path, _ = epochs.elements_for(a.elements, a.elements_dir, mid.replace(tzinfo=None))
    if path not in cache:
        cache[path] = load_elements(path, ts)
    return cache[path].get(a.norad)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--norad", type=int, required=True)
    ap.add_argument("--passes", required=True, help="the output of tools/separate.py --all")
    ap.add_argument("--detections", default="detections.jsonl")
    ap.add_argument("--byte", required=True, help="first byte, two hex digits")
    ap.add_argument("--elements", default="active.json")
    ap.add_argument("--elements-dir", default=None)
    ap.add_argument("--slack", type=float, default=300.0, help="seconds either side of a pass that count as in it")
    a = ap.parse_args(argv)
    a.byte = a.byte.lower()
    ts = load.timescale()
    frames = read_frames(a.detections, a.byte)
    passes = read_passes(a.passes)
    cache = {}
    slack = timedelta(seconds=a.slack)
    rows, used = [], set()
    for start, end, el in passes:
        mid = start + (end - start) / 2
        sat = sat_at(a, mid, ts, cache)
        if sat is None:
            print("%d not in the elements for %s" % (a.norad, mid.strftime("%Y-%m-%d %H:%M")))
            return 1
        n = max(int((end - start).total_seconds() // 20), 4)
        times = [start + (end - start) * i / (n - 1) for i in range(n)]
        lit = sunlit(sat, ts, times)
        heard = [i for i, f in enumerate(frames) if start - slack <= f <= end + slack]
        used.update(heard)
        rows.append((start, end, el, float(lit.mean()), len(heard)))
    print("%d frames with first byte %s, %d passes in %s\n" % (len(frames), a.byte, len(passes), os.path.basename(a.passes)))
    print("pass start (UTC)      max el  in sunlight  frames heard")
    for start, end, el, share, k in rows:
        print("%s   %3d     %5.0f %%     %s" % (start.strftime("%Y-%m-%d %H:%M"), el, share * 100, ("%d  <== heard" % k) if k else "-"))
    h = [r for r in rows if r[4]]
    q = [r for r in rows if not r[4]]
    mean = lambda L: (100 * sum(r[3] for r in L) / len(L)) if L else float("nan")
    print("\nheard on %d of %d listed passes; mean share in sunlight: heard %.0f %%, silent %.0f %%" % (len(h), len(rows), mean(h), mean(q)))
    lone = [f for i, f in enumerate(frames) if i not in used]
    if lone:
        print("\nframes outside the listed passes (low passes):")
        for f in lone:
            sat = sat_at(a, f, ts, cache)
            print("  %s UTC  %s" % (f.strftime("%Y-%m-%d %H:%M:%S"), "in sunlight" if bool(sunlit(sat, ts, [f])[0]) else "IN SHADOW"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
