#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Cut a detections log down to one channel and one time window, so one pass (one satellite) can be fitted alone.

    python3 tools/slice.py detections.jsonl --mhz 436.87 436.93 --from 2026-12-04T04:49 --to 2026-12-04T04:56 > pass-A.jsonl
    tools/ident.sh active.json pass-A.jsonl

--from / --to are UTC and compared as text, so a prefix is enough (2026-12-04T04:49).  Either may be left out.
A channel can carry more than one satellite, so cut by pass before trusting a fit.
"""
import argparse
import json
import sys


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("detections")
    ap.add_argument("--mhz", type=float, nargs=2, metavar=("LO", "HI"), help="keep detections with LO <= f <= HI (MHz)")
    ap.add_argument("--from", dest="t0", default="", help="UTC start (prefix of an ISO time)")
    ap.add_argument("--to", dest="t1", default="", help="UTC end (prefix of an ISO time; inclusive of that minute)")
    ap.add_argument("--sf", type=int)
    ap.add_argument("--bw", type=int)
    a = ap.parse_args()
    n = 0
    for ln in open(a.detections):
        ln = ln.strip()
        if not ln:
            continue
        d = json.loads(ln)
        t = str(d["t"])
        if a.t0 and t < a.t0:
            continue
        if a.t1 and t > a.t1 + "~":                       # '~' sorts after any digit: the whole minute counts
            continue
        if a.mhz and not (a.mhz[0] * 1e6 <= (d.get("f_hz") or 0) <= a.mhz[1] * 1e6):
            continue
        if a.sf and d.get("sf") != a.sf:
            continue
        if a.bw and d.get("bw") != a.bw:
            continue
        print(json.dumps(d)); n += 1
    print(f"{n} detections kept", file=sys.stderr)


if __name__ == "__main__":
    main()
