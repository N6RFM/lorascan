#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Doppler check of detections against named candidate objects: which satellite explains which burst?

For every detection in a time window it prints, for each candidate NORAD object, the elevation and the
frequency error against   f_expected = F0 * (1 - range_rate / c)   (F0 = the nominal transmit frequency, 437.400 MHz
for PROVES).  A constant offset shared by every burst is your radio / the transmitter's error; a burst that
sits far from the others cannot be the same satellite.

    python3 tools/dopcheck.py active.json detections.jsonl --lat 32.94 --lon -97.13 --alt 210 \\
        --minutes 60 [--f0 437.4e6] [--norad 69795 69796 69797 69798 69799] [--bw 125000]
"""
import argparse
import json
import os
import statistics
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np                                   # noqa: E402
from skyfield.api import load, wgs84                 # noqa: E402

from retune_scheduler import load_elements           # noqa: E402

C = 299792.458


def parse_t(x):
    if isinstance(x, (int, float)):
        return datetime.fromtimestamp(x, timezone.utc)
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def doppler_hz(sat, me, ts, when, f0):
    """(elevation_deg, expected received frequency) for one object at one datetime."""
    t = ts.from_datetime(when)
    diff = (sat - me).at(t)
    alt, _, dist = diff.altaz()
    pos, vel = diff.position.km, diff.velocity.km_per_s
    rr = float(np.dot(pos, vel) / np.linalg.norm(pos))
    return float(alt.degrees), f0 * (1.0 - rr / C)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("elements"); ap.add_argument("detections")
    ap.add_argument("--lat", type=float, required=True); ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--minutes", type=float, default=60.0, help="look back this far from now (default 60)")
    ap.add_argument("--since", help="UTC start instead of --minutes, e.g. 2026-12-04T15:10:00")
    ap.add_argument("--until", help="UTC end, default now")
    ap.add_argument("--f0", type=float, default=437.4e6, help="nominal transmit frequency, Hz (PROVES 437.4e6)")
    ap.add_argument("--norad", type=int, nargs="+", default=[69795, 69796, 69797, 69798, 69799])
    ap.add_argument("--bw", type=int, help="only detections with this bandwidth, Hz")
    ap.add_argument("--hdr", help="only frames whose payload starts with this hex (e.g. 4a, 00027ec03e): fits one frame family "
                    "at a time when several satellites share a channel")
    ap.add_argument("--span-khz", type=float, default=150.0,
                    help="only detections within this many kHz of --f0 (default 150; 0 = all)")
    a = ap.parse_args(argv)

    ts = load.timescale()
    els = load_elements(a.elements, ts)
    cands = {n: els[n] for n in a.norad if n in els}
    for n in a.norad:
        if n not in els:
            print(f"(NORAD {n} is not in {a.elements})", file=sys.stderr)
    me = wgs84.latlon(a.lat, a.lon, a.alt)
    t1 = parse_t(a.until) if a.until else datetime.now(timezone.utc)
    t0 = parse_t(a.since) if a.since else t1 - timedelta(minutes=a.minutes)

    dets = []
    seen = set()
    with open(a.detections) as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            d = json.loads(ln); d["_t"] = parse_t(d["t"])
            key = (d.get("t"), round(d.get("f_hz") or 0), d.get("payload_hex"))
            if key in seen:                    # overlapping archive files repeat lines
                continue
            seen.add(key)
            if a.hdr and not (d.get("payload_hex") or "").lower().startswith(a.hdr.lower()):
                continue
            if (t0 <= d["_t"] <= t1 and (a.bw is None or d.get("bw") == a.bw)
                    and (not a.span_khz or abs((d.get("f_hz") or 0) - a.f0) <= a.span_khz * 1e3)):
                dets.append(d)
    dets.sort(key=lambda d: d["_t"])
    if not dets:
        print("no detections in the window"); return 1
    try:
        import classify
    except Exception:                                  # noqa: BLE001
        classify = None

    print(f"{len(dets)} detections {t0:%Y-%m-%d %H:%M:%S} to {t1:%H:%M:%S} UTC; nominal {a.f0/1e6:.4f} MHz; "
          "err = measured - expected (Hz)")
    hdr = f"{'UTC':8} {'f_meas MHz':>11} {'SF/BW':>8} {'snr':>5} {'crc':>3} {'hdr':>14}"
    for n in cands:
        hdr += f" | {n}: el   err"
    print(hdr)
    errs = {n: [] for n in cands}
    rows = []
    for d in dets:
        h = ""
        if classify and d.get("payload_hex"):
            try:
                r = classify.proves_header(bytes.fromhex(d["payload_hex"]))
                h = "-" if r is None else (r[1] if r[0] == "exact" else "dmg:" + "/".join(r[1]))
            except Exception:                          # noqa: BLE001
                h = "?"
        line = f"{d['_t']:%H:%M:%S} {d['f_hz']/1e6:11.5f} {str(d.get('sf'))+'/'+str(int((d.get('bw') or 0)/1000))+'k':>8} " \
               f"{(d.get('snr') if d.get('snr') is not None else float('nan')):5.1f} {'Y' if d.get('crc_ok') else 'n':>3} {h[:14]:>14}"
        row = {}
        for n, s in cands.items():
            el, fx = doppler_hz(s, me, ts, d["_t"], a.f0)
            e = d["f_hz"] - fx
            row[n] = (el, e)
            line += f" | {el:5.1f} {e:+8.0f}"
            if el > 0:
                errs[n].append(e)
        rows.append((d, row)); print(line)
    print("\nper object, over the bursts it could see (el > 0):")
    for n, e in errs.items():
        if len(e) >= 2:
            med = statistics.median(e)
            rms = (sum((x - med) ** 2 for x in e) / len(e)) ** 0.5
            print(f"  {n} {cands[n].name:20} n={len(e):2}  common offset {med:+8.0f} Hz   rms about it {rms:6.0f} Hz")
        else:
            print(f"  {n} {cands[n].name:20} above the horizon for {len(e)} burst(s)")
    # which burst is an outlier relative to the others, whatever the object
    best = min((n for n in errs if len(errs[n]) >= 3), key=lambda n: statistics.pstdev(errs[n]), default=None)
    if best:
        med = statistics.median(errs[best])
        print(f"\nbest-fitting object: {best} ({cands[best].name}), common offset {med:+.0f} Hz")
        for d, row in rows:
            el, e = row[best]
            dev = e - med
            flag = "   <-- does NOT fit" if abs(dev) > 3000 else ""
            print(f"  {d['_t']:%H:%M:%S}  deviation {dev:+9.0f} Hz{flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
