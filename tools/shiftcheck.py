#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Find stretches where the radio's real center was not where the scanner thought.
    python3 shiftcheck.py [--log ~/lorascan/detections.jsonl] [--since 2026-12-04] [--show 2026-12-23]
Each satellite's 130-byte frames start with a byte that names it.  A byte's usual channel is its most common one (a few
bytes are fixed by hand below, because they were heard mostly while shifted).  Frames far from their usual channel, all by
the same amount at the same time, mean the radio itself had moved.  Skips damaged lines."""
import argparse, json, os
import datetime as d
from collections import Counter, defaultdict

HOME = {"49": 436.987, "48": 437.48, "44": 437.485, "47": 436.995}      # MHz, from 4-5 Dec (unshifted)

ap = argparse.ArgumentParser()
ap.add_argument("--log", default="~/lorascan/detections.jsonl")
ap.add_argument("--since", default="2026-12-04", help="frames from this date set each byte's usual channel")
ap.add_argument("--show", default="", help="list only stretches from this date on (default: all since --since)")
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
        if r.get("crc_ok") and len(h) == 260:
            try:
                t = d.datetime.strptime(r["t"], "%Y-%m-%dT%H:%M:%S.%fZ")
            except ValueError:
                continue
            rows.append((t, h[:2], r["f_hz"] / 1e6))
since = d.datetime.fromisoformat(a.since)
rows = [x for x in rows if x[0] >= since]
rows.sort()
mode = {}
by = defaultdict(Counter)
for t, b, f in rows:
    by[b][round(f * 20) / 20] += 1                   # 0.05 MHz bins
for b, c in by.items():
    mode[b] = HOME.get(b) or c.most_common(1)[0][0]
print("usual channel per first byte (MHz):", ", ".join("%s %.3f" % (b, m) for b, m in sorted(mode.items())))
runs = []
for t, b, f in rows:
    off = f - mode[b]
    if abs(off) < 0.3:
        continue
    if runs and (t - runs[-1]["end"]).total_seconds() <= 1800 and abs(off - runs[-1]["off"]) < 0.05:
        r = runs[-1]
        r["end"] = t; r["n"] += 1; r["bytes"].add(b)
    else:
        runs.append(dict(start=t, end=t, off=off, n=1, bytes={b}))
show = d.datetime.fromisoformat(a.show) if a.show else since
runs = [r for r in runs if r["end"] >= show]
print("\nstretches with every satellite off its usual channel by the same amount (UTC):")
for r in runs:
    print("%s - %s   %+.2f MHz   %3d frames   bytes %s" % (r["start"].strftime("%d %b %H:%M"), r["end"].strftime("%H:%M"),
          r["off"], r["n"], " ".join(sorted(r["bytes"]))))
print(len(runs), "stretches;", len(rows), "frames")
