#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Fit one group of CRC-ok frames (a frequency range and a time window) against every object in an elements file
and print the best matches, plus where each 2026-257 satellite ranks.

  python fit_group.py --detections detections.jsonl --elements active.json --lat 40.0 --lon -90.0 --alt 200 \
      --mhz 436.50 436.60 --utc 03:49:00 03:56:00
"""
import argparse
import json

import numpy as np
from skyfield.api import load, wgs84

import identify
from retune_scheduler import load_elements


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--detections", default="detections.jsonl")
    ap.add_argument("--elements", default="active.json")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--mhz", type=float, nargs=2, required=True, metavar=("LO", "HI"))
    ap.add_argument("--utc", nargs=2, action="append", required=True, metavar=("START", "END"),
                    help="HH:MM:SS, UTC; repeat for more windows (several passes share one carrier constant)")
    ap.add_argument("--byte", help="only frames that start with this first byte (two hex digits): other transmitters inside the same frequency window are left out")
    ap.add_argument("--len", dest="length", type=int, help="only frames of this length in bytes (130 = the 130-byte family, 68 = CSTP beacon)")
    ap.add_argument("--include-bad", action="store_true", help="also use detections whose CRC failed (frequency is less sure)")
    ap.add_argument("--min-frames", type=int, default=3, help="2 allows a two-frame fit (weak: one frequency constant is free)")
    ap.add_argument("--family", default="2026-257", help="OBJECT_ID prefix to rank separately")
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--min-el", type=float, default=None, metavar="DEG",
                    help="leave out objects that were lower than DEG degrees above the horizon at any frame (0: visible only; they cannot have been heard). Default: keep all")
    ap.add_argument("--dt", type=float, default=0.0, help="also try a time offset of up to +-DT seconds (old elements put a satellite along-track)")
    a = ap.parse_args(argv)

    ts = load.timescale()
    obs = wgs84.latlon(a.lat, a.lon, a.alt)
    g = []
    with open(a.detections) as fh:
        for line in fh:
            if not line.strip():
                continue
            d = json.loads(line)
            d["_t"] = identify.parse_time(d["t"])
            hx = d.get("payload_hex") or ""
            if a.byte and hx[:2].lower() != a.byte.lower():
                continue
            if a.length is not None and len(hx) != 2 * a.length:
                continue
            if (a.mhz[0] * 1e6 <= d["f_hz"] <= a.mhz[1] * 1e6 and any(w[0] <= d["t"][11:19] <= w[1] for w in a.utc)
                    and (d.get("crc_ok") or (a.include_bad and d.get("f_hz")))):
                g.append(d)
    g.sort(key=lambda d: d["_t"])
    print(len(g), "frames:", [(d["t"][11:19], round(d["f_hz"] / 1e3, 1), "" if d.get("crc_ok") else "bad") for d in g])
    if len(g) < max(2, a.min_frames):
        print("need at least %d frames to fit (--min-frames 2 allows two)" % max(2, a.min_frames))
        return 1
    if len(g) == 2:
        print("two frames only: a weak test, one constant is free; read the ranking as a hint")
    els = load_elements(a.elements, ts)
    try:
        with open(a.elements) as fh:
            raw = {int(r["NORAD_CAT_ID"]): r for r in json.load(fh)}
    except Exception:                                            # noqa: BLE001  (TLE or CSV elements: no OBJECT_ID)
        raw = {}
    tt = ts.from_datetimes([d["_t"] for d in g])
    f = np.array([d["f_hz"] for d in g], dtype=float)
    out = []
    hidden = 0
    for n, sat in els.items():
        try:
            r = identify.fit_candidate(sat, obs, ts, tt, f)
        except Exception:                                        # noqa: BLE001
            continue
        if a.min_el is not None and r["min_el"] < a.min_el:
            hidden += 1
            continue
        r.update(norad=n, name=getattr(sat, "name", "") or str(n), oid=str(raw.get(n, {}).get("OBJECT_ID", "")))
        out.append(r)
    out.sort(key=lambda r: r["rms"])
    print("best %d of %d objects:" % (a.top, len(out)) + ("  (%d below %g deg at some frame left out)" % (hidden, a.min_el) if a.min_el is not None else ""))
    for i, r in enumerate(out[:a.top]):
        print("%3d %-22s %6d  rms %6.0f Hz  carrier %.4f MHz  el %3.0f-%3.0f" % (
            i + 1, r["name"][:22], r["norad"], r["rms"], r["A"] / 1e6, r["min_el"], r["max_el"]))
    if a.dt:
        print("with a time offset of up to +-%g s (one extra free parameter: trust it only when the offset is small and the same on every pass):" % a.dt)
        ref = []
        for r in out[:a.top] + [r for r in out if r["oid"].startswith(a.family)][:a.top]:
            b = identify.best_offset(els[r["norad"]], obs, ts, tt, f, span=a.dt)
            if b:
                ref.append((b["rms"], r, b))
        seen = set()
        for rms, r, b in sorted(ref, key=lambda x: x[0]):
            if r["norad"] in seen:
                continue
            seen.add(r["norad"])
            print("    %-22s %6d  rms %6.0f -> %6.0f Hz  offset %+5.0f s" % (r["name"][:22], r["norad"], r["rms"], b["rms"], b["dt"]))
    print("%s family:" % a.family)
    n = 0
    for i, r in enumerate(out):
        if r["oid"].startswith(a.family):
            n += 1
            print("%4d %-22s %6d  rms %7.0f Hz  carrier %.4f MHz  el %3.0f-%3.0f" % (
                i + 1, r["name"][:22], r["norad"], r["rms"], r["A"] / 1e6, r["min_el"], r["max_el"]))
    if not n:
        print("  none in the elements file")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
