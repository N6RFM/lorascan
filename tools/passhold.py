#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Compare when each groundtrack beam pass's flowgraph ran with when the lorascan scanner held the radio.
    python3 passhold.py [--since 2026-12-12] [--hb HEARTBEAT_LOG] [--passlog PASS_LOG]
Skips damaged lines (NUL bytes) in either log."""
import argparse, json, os
import datetime as d

ap = argparse.ArgumentParser()
ap.add_argument("--since", default="2026-12-12")
ap.add_argument("--hb", default="~/lorascan/detections-heartbeat.log")
ap.add_argument("--passlog", default="~/groundtrack/beam/pass_log.jsonl")
a = ap.parse_args()


def parse(s):
    try:
        return d.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


hb = []
with open(os.path.expanduser(a.hb), errors="ignore") as f:
    for line in f:
        line = line.replace("\x00", "").strip()
        if not line:
            continue
        t = parse(line.split()[0])
        if t:
            hb.append((t, " HELD" in line))
ev = {}
with open(os.path.expanduser(a.passlog), errors="ignore") as f:
    for line in f:
        try:
            r = json.loads(line.replace("\x00", ""))
            ev.setdefault((r["norad"], r["aos"]), {})[r["event"]] = r
        except (ValueError, KeyError):
            pass
since = d.datetime.fromisoformat(a.since).replace(tzinfo=d.timezone.utc)
print("pass            day     flowgraph start..end   scanner held (first..last heartbeat)")
for k, e in sorted(ev.items(), key=lambda kv: kv[0][1]):
    if "started" not in e:
        continue
    s = parse(e["started"]["timestamp"])
    if s is None or s < since:
        continue
    fin = e.get("completed") or e.get("crashed") or e.get("error")
    f = parse(fin["timestamp"]) if fin else None
    end = f or s
    held = [t for t, h in hb if h and s - d.timedelta(minutes=3) <= t <= end + d.timedelta(minutes=3)]
    print("%-15s %s  %s..%s   %s..%s" % (
        e["started"]["satellite"][:15], s.strftime("%d %b"), s.strftime("%H:%M:%S"),
        f.strftime("%H:%M:%S") if f else "-",
        held[0].strftime("%H:%M:%S") if held else "-", held[-1].strftime("%H:%M:%S") if held else "-"))
