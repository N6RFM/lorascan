#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Read the Tianqi frames (400.265 MHz, SF10/125k, LDRO) and test which satellite number each one names.

    .venv/bin/python tools/tianqi.py tianqi.jsonl active.json --lat 32.94 --lon -97.13 --alt 210

The Doppler fit cannot be used on these frames (the carrier frequency jumps by tens of kHz between frames), so the
payload is read instead.  Layout seen so far (100 bytes, the rest zero):

    byte 0      0xeb
    bytes 1-2   frame counter in the high bits, steps by 1 every 15 s
    bytes 4-6   clock in seconds (+1 per second; checked against real time across a whole night)
    byte 7      satellite number?  (0x1b = 27 matches TIANQI-27, the satellite reported at 400.265 MHz)
    byte 8      group / plane?  (0x00, 0x10, 0x20, 0x30)

Byte 7 is a hypothesis, so this tool checks it: for each frame it computes the elevation of TIANQI-<byte 7> from your
station at the frame time.  If the hypothesis is right the elevation is above the horizon every time.
"""
import argparse
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("frames", help="detection-format jsonl (tools/iqrescue.py --out) or detections.jsonl")
    ap.add_argument("elements", help="orbital elements: Celestrak OMM .json/.csv or 3-line TLE text")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    a = ap.parse_args()

    import numpy as np
    from skyfield.api import load, wgs84
    from retune_scheduler import load_elements
    ts = load.timescale()
    elements = load_elements(a.elements, ts)
    tq = {}
    for norad, sat in elements.items():
        m = re.search(r"TIANQI[\s_-]*0*(\d+)", getattr(sat, "name", "") or "", re.I)
        if m:
            tq.setdefault(int(m.group(1)), []).append((norad, sat))
    print(f"{len(elements)} objects, {sum(len(v) for v in tq.values())} named TIANQI "
          f"(numbers {', '.join(str(k) for k in sorted(tq)) or 'none'})")
    obs = wgs84.latlon(a.lat, a.lon, a.alt)

    rows = []
    for line in open(a.frames):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        ph = d.get("payload_hex")
        if not d.get("crc_ok") or not ph or len(ph) < 18:
            continue
        p = bytes.fromhex(ph)
        if p[0] != 0xEB:
            continue
        t = d["t"]
        t = datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() if isinstance(t, str) else float(t)
        rows.append(dict(t=t, sid=p[7], grp=p[8], clk=int.from_bytes(p[4:7], "big"), cnt=((p[1] & 0x0F) << 2) | (p[2] >> 6)))
    rows.sort(key=lambda r: r["t"])
    print(f"{len(rows)} frames\n")

    def elev(sat, t):
        tt = ts.from_datetime(datetime.fromtimestamp(t, timezone.utc))
        return float((sat - obs).at(tt).altaz()[0].degrees)

    per = defaultdict(list)
    print("UTC          byte7  byte8  clock     TIANQI-n elevation")
    for r in rows:
        el = None
        if r["sid"] in tq:
            el = max(elev(s, r["t"]) for _, s in tq[r["sid"]])
        r["el"] = el
        per[r["sid"]].append(r)
        txt = "no elements" if el is None else f"{el:6.1f} deg" + ("" if el >= 0 else "  BELOW HORIZON")
        print(f"{datetime.fromtimestamp(r['t'], timezone.utc):%H:%M:%S}   0x{r['sid']:02x} {r['sid']:3d}  0x{r['grp']:02x}  {r['clk']:8d}  {txt}")

    print("\nper byte-7 value:")
    for sid in sorted(per):
        v = per[sid]
        els = [x["el"] for x in v if x["el"] is not None]
        t0 = datetime.fromtimestamp(v[0]["t"], timezone.utc)
        t1 = datetime.fromtimestamp(v[-1]["t"], timezone.utc)
        if els:
            below = sum(1 for e in els if e < 0)
            print(f"  0x{sid:02x} = TIANQI-{sid}: {len(v)} frames {t0:%H:%M}..{t1:%H:%M} UTC, elevation {min(els):.0f}..{max(els):.0f} deg, "
                  f"{below} below the horizon")
        else:
            print(f"  0x{sid:02x} = {sid}: {len(v)} frames {t0:%H:%M}..{t1:%H:%M} UTC, no TIANQI-{sid} in the elements")
    candidates(per, tq, ts, obs, elev)


def candidates(per, tq, ts, obs, elev):
    """For each byte-7 value: the TIANQI satellites that were above the horizon at EVERY frame carrying it."""
    print("\nwhich TIANQI was above the horizon at every frame of each byte-7 value (min elevation, deg):")
    for sid in sorted(per):
        v = per[sid]
        ok = []
        for n, lst in tq.items():
            els = [max(elev(s, r["t"]) for _, s in lst) for r in v]
            if min(els) >= -2.0:
                ok.append((min(els), n, [norad for norad, _ in lst][0]))
        ok.sort(reverse=True)
        txt = ", ".join(f"TIANQI-{n} ({m:.0f})" for m, n, _ in ok[:4]) or "none"
        print(f"  byte 7 = {sid:2d} (0x{sid:02x}), {len(v):2d} frames: {txt}")


if __name__ == "__main__":
    main()
