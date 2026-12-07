#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Evidence scoreboard: for each target, which candidate object explains the bursts, and how clearly.

    python3 tools/scoreboard.py active.json detections.jsonl --lat 32.94 --lon -97.13 --alt 210 \\
        [--targets targets.json] [--name 257F] [--since ISO] [--until ISO] [--cal calibration.json]

Per target it fits every candidate with one free frequency offset per pass (tools/fitlib.py), then rolls the passes up:
rms is the scatter about the fitted offset (a right answer gives ~3-25 Hz), offset is what is left after the receiver
calibration (tools/calib.py), spread is how much that offset moves between passes.  Verdicts: SUPPORTED / LEADING / OPEN
(thresholds in fitlib.verdict).  Two bursts never count; a single pass is never SUPPORTED.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import fitlib                                    # noqa: E402
import targets as tg                             # noqa: E402
from retune_scheduler import load_elements       # noqa: E402
from skyfield.api import load, wgs84             # noqa: E402


def load_cal(path):
    try:
        with open(path) as f:
            return float(json.load(f).get("offset_hz", 0.0))
    except (OSError, ValueError, TypeError):
        return 0.0


def score(target, elements, detections, me, t0, t1, cal_hz=0.0, ts=None):
    """-> dict(target, bursts, passes, rows, verdict, ratio, per_pass) for one target."""
    ts = ts or load.timescale()
    sats = load_elements(elements, ts)
    cands = {n: sats[n] for n in target["norad"] if n in sats}
    f0 = float(target["f0_mhz"]) * 1e6
    dets = fitlib.load_detections(detections, t0, t1, f0, float(target["span_khz"]) * 1e3, target.get("hdr"))
    groups = fitlib.split_passes(dets)
    per_pass = [fitlib.fit_pass(cands, me, ts, g, f0) for g in groups]
    rows = fitlib.summarize(per_pass, cal_hz)
    label, ratio = fitlib.verdict(rows, len(groups))
    return dict(target=target["name"], bursts=len(dets), passes=len(groups), rows=rows, verdict=label, ratio=ratio,
                per_pass=per_pass, missing=[n for n in target["norad"] if n not in sats],
                names={n: (sats[n].name if n in sats else "?") for n in target["norad"]})


def show(r, goal=""):
    print("%s: %s%s" % (r["target"], r["verdict"], "" if r["ratio"] is None else "  (runner-up %.1fx worse)" % r["ratio"]))
    if goal:
        print("  goal: " + goal)
    print("  %d bursts in %d pass(es) in the window" % (r["bursts"], r["passes"]))
    if r["missing"]:
        print("  not in the elements file: %s" % ", ".join(map(str, r["missing"])))
    if not r["rows"]:
        print("  no pass had %d+ bursts above the horizon for any candidate" % fitlib.MIN_BURSTS)
    else:
        print("    NORAD  name                passes bursts  rms Hz  offset Hz  spread Hz  wins")
        for x in r["rows"]:
            sp = "     -" if x["spread"] is None else "%6.0f" % x["spread"]
            print("    %-6d %-19s %5d %6d %7.0f %10.0f  %9s %5d" % (x["norad"], r["names"].get(x["norad"], "?")[:19], x["passes"],
                  x["bursts"], x["rms"], x["offset"], sp, x["wins"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("elements"); ap.add_argument("detections")
    ap.add_argument("--lat", type=float, required=True); ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--targets", default=tg.DEFAULT)
    ap.add_argument("--name", help="only this target")
    ap.add_argument("--since", help="UTC start (default: 7 days ago)")
    ap.add_argument("--until", help="UTC end (default: now)")
    ap.add_argument("--cal", default="calibration.json", help="receiver calibration file (default calibration.json; missing = 0 Hz)")
    a = ap.parse_args(argv)
    rows = tg.load(a.targets)
    if a.name:
        rows = [tg.find(rows, a.name)]
    t1 = fitlib.parse_t(a.until) if a.until else datetime.now(timezone.utc)
    t0 = fitlib.parse_t(a.since) if a.since else t1 - timedelta(days=7)
    me = wgs84.latlon(a.lat, a.lon, a.alt)
    cal = load_cal(a.cal)
    print("window %s to %s UTC;  receiver calibration %+.0f Hz\n" % (t0.strftime("%Y-%m-%d %H:%M"), t1.strftime("%Y-%m-%d %H:%M"), cal))
    ts = load.timescale()
    for t in rows:
        if not t["norad"] or "f0_mhz" not in t:
            print("%s: needs norad and f0_mhz in the targets file\n" % t["name"])
            continue
        show(score(t, a.elements, a.detections, me, t0, t1, cal, ts), t.get("goal", ""))
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
