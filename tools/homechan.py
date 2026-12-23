#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Home channels per satellite, with the frames heard while the radio was shifted left out.
    python3 homechan.py [--log ~/lorascan/detections.jsonl] [--since 2026-12-04] [--show 2026-12-23] [--min 2]
CRC-ok 130-byte frames are grouped by first byte, 68-byte beacons by channel.  A frame heard during a stretch where
every satellite was off its usual channel by the same amount (see shiftcheck.py) is not counted; those are listed apart.
Channels closer than 0.03 MHz are one channel.  Skips damaged lines."""
import argparse, json, os
import datetime as d
from collections import defaultdict, Counter

HOME = {"49": 436.987, "48": 437.48, "44": 437.485, "47": 436.995}      # MHz, as in shiftcheck.py

ap = argparse.ArgumentParser()
ap.add_argument("--log", default="~/lorascan/detections.jsonl")
ap.add_argument("--since", default="2026-12-04", help="frames from this date set which stretches count as shifted")
ap.add_argument("--show", default="", help="list only frames from this date on (default: all since --since)")
ap.add_argument("--min", type=int, default=2, help="least frames for a channel to be listed")
a = ap.parse_args()
rows = []
with open(os.path.expanduser(a.log), errors="ignore") as f:
    for line in f:
        line = line.replace("\x00", "").strip()
        try:
            r = json.loads(line)
        except ValueError:
            continue
        h = r.get("payload_hex") or ""
        if r.get("crc_ok") and len(h) in (260, 136):
            try:
                t = d.datetime.strptime(r["t"], "%Y-%m-%dT%H:%M:%S.%fZ")
            except ValueError:
                continue
            rows.append((t, h[:2] if len(h) == 260 else "beacon", r["f_hz"] / 1e6))
since = d.datetime.fromisoformat(a.since)
rows = sorted(x for x in rows if x[0] >= since)

# the same stretch rule as shiftcheck.py, on the 130-byte frames
frames = [x for x in rows if x[1] != "beacon"]
by = defaultdict(Counter)
for t, b, f in frames:
    by[b][round(f * 20) / 20] += 1
usual = {b: HOME.get(b) or c.most_common(1)[0][0] for b, c in by.items()}
runs = []
for t, b, f in frames:
    off = f - usual[b]
    if abs(off) < 0.3:
        continue
    if runs and (t - runs[-1][1]).total_seconds() <= 1800 and abs(off - runs[-1][2]) < 0.05:
        runs[-1][1] = t; runs[-1][3].add(b)
    else:
        runs.append([t, t, off, {b}])
runs = [r for r in runs if len(r[3]) >= 2]      # one byte alone off its channel may be a real second channel
pad = d.timedelta(minutes=2)
def shifted(t):
    return any(a0 - pad <= t <= a1 + pad for a0, a1, _, _ in runs)

show = d.datetime.fromisoformat(a.show) if a.show else since
good = [x for x in rows if not shifted(x[0]) and x[0] >= show]
print("%d CRC-ok frames since %s; %d heard while the radio was shifted are left out (%d stretches)\n"
      % (len(rows), a.since, sum(1 for x in rows if shifted(x[0])), len(runs)))

def channels(fs):
    fs = sorted(fs)
    out, cur = [], [fs[0]]
    for f in fs[1:]:
        if f - cur[-1] > 0.03:
            out.append(cur); cur = []
        cur.append(f)
    out.append(cur)
    return out

groups = defaultdict(list)
for t, b, f in good:
    groups[b].append((t, f))
print("%-7s %-9s %6s %5s   %s" % ("byte", "channel", "frames", "days", "heard (UTC)"))
for b in sorted(groups, key=lambda k: (k == "beacon", k)):
    pts = sorted(groups[b], key=lambda p: p[1])
    cl, cur = [], [pts[0]]
    for p in pts[1:]:
        if p[1] - cur[-1][1] > 0.03:
            cl.append(cur); cur = []
        cur.append(p)
    cl.append(cur)
    cl = [c for c in cl if len(c) >= a.min]
    for c in sorted(cl, key=lambda c: -len(c)):
        fs = sorted(p[1] for p in c); ts = sorted(p[0] for p in c)
        print("%-7s %-9.3f %6d %5d   %s to %s" % (b, fs[len(fs) // 2], len(c), len({t.date() for t in ts}),
              ts[0].strftime("%d %b"), ts[-1].strftime("%d %b")))
