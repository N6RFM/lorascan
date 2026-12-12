#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Every logged frame of the named Tianqi satellites, with the reception details.

    .venv/bin/python tools/tianqi_sat.py 37 38 --elements active.json --lat 32.94 --lon -97.13 --alt 210

The satellite is found the way the scanner names it: byte 7 of the frame, intersected with the TIANQI satellites above
the horizon at every frame (see docs/how-it-works.md, Tianqi frames).  For each frame it prints the receive time (UTC), frequency, SNR, the
bytes 1-2 (the frame counter, in the high bits) and the clock (bytes 4-6), the group byte, the elevation / azimuth / range of that satellite at
that moment, and the whole frame in hex on the next line.  --csv prints only "satellite,UTC,MHz,SNR,hex" lines
(one per frame, the full hex), for pasting or saving to a file.  Only satellites named beyond doubt
(one candidate, two or more passes) are listed; for any other number the candidates are shown instead.
"""
import argparse
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sats", nargs="*", type=int, help="TIANQI numbers, e.g. 37 38 (satellites named beyond doubt)")
    ap.add_argument("--byte7", nargs="+", type=int, default=[], metavar="N",
                    help="the byte-7 values shown in the live table ('Tianqi byte 7=29'), named or not")
    ap.add_argument("--detections", default="detections.jsonl")
    ap.add_argument("--elements", required=True, help="orbital elements (CelesTrak JSON/CSV or TLE text)")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--csv", action="store_true", help="only satellite,UTC,MHz,SNR,hex lines")
    a = ap.parse_args()

    import classify
    import tianqi_id

    rows = classify.load_log(a.detections)
    tq = tianqi_id.Tianqi(a.elements, a.lat, a.lon, a.alt)
    tq.seed(rows)
    tqs = tq._load()
    if not tqs:
        sys.exit("No TIANQI satellites in the elements file (or skyfield is missing).")
    frames = {}
    for r in rows:
        if r.get("crc_ok") and r.get("payload_hex"):
            pb = bytes.fromhex(r["payload_hex"])
            p = tianqi_id.parse(pb)
            if p:
                frames.setdefault(p["sid"], []).append((r, pb, p))
    conf = {c["n"]: c for c in tq.confirmed()}
    if not a.sats and not a.byte7:
        sys.exit("Give TIANQI numbers (e.g. 37 38) or --byte7 values (e.g. 29).")
    for b7 in a.byte7:
        L = sorted(frames.get(b7, []), key=lambda x: x[0]["t"])
        cand = tq.candidates(b7)
        st = tq.state.get(b7)
        if not L:
            print(("# " if a.csv else "") + f"byte 7 = {b7}: no CRC-ok frames in the Tianqi layout.")
            continue
        verdict = (f"{tq.name(b7)}  ({'confirmed' if len(cand) == 1 and st['passes'] >= 2 else 'not named beyond doubt'}; "
                   f"candidates {', '.join('TIANQI-%d' % n for n in cand) or 'none'}; {st['passes']} pass(es))")
        if a.csv:
            print(f"# byte 7 = {b7}: {verdict}")
            for r, pb, p in L:
                snr = "" if r.get("snr") is None else f"{r['snr']:.1f}"
                print(f"byte7={b7},{r['t']},{r['f_hz'] / 1e6:.4f},{snr},{pb.hex()}")
            continue
        print("=" * 100)
        print(f"byte 7 = {b7} (0x{b7:02x}): {len(L)} CRC-ok frames; {verdict}")
        print(f"  {'UTC':<23}{'MHz':>9}{'SNR':>8}  {'b1-2':>5} {'clock':>9} grp  elevation of each candidate")
        for r, pb, p in L:
            t = datetime.fromisoformat(r["t"].replace("Z", "+00:00"))
            tt = tq._ts.from_datetime(t)
            els = "  ".join(f"TQ-{n}:{max(float((s - tq._obs).at(tt).altaz()[0].degrees) for s in tqs[n]):.0f}"
                            for n in (cand or sorted(tqs)[:0]) if n in tqs)
            snr = "" if r.get("snr") is None else f"{r['snr']:.1f}dB"
            print(f"  {r['t'][:23]:<23}{r['f_hz'] / 1e6:>9.4f}{snr:>8}  {pb[1:3].hex():>5} {p['clock']:>9}  0x{p['grp']:02x} {els}")
            print(f"    {pb.hex()}")
    for n in a.sats:
        sid = next((s for s in tq.state if tq.candidates(s) == [n] and tq.state[s]["passes"] >= 2), None)
        if not a.csv:
            print("=" * 100)
        if sid is None:
            cand = [f"byte 7 = {s}: {tq.name(s)} ({tq.state[s]['frames']} frames, {tq.state[s]['passes']} pass(es))"
                    for s in sorted(tq.state) if n in tq.candidates(s)]
            print(("# " if a.csv else "") + f"TIANQI-{n}: not named beyond doubt."
                  + ("  Possible: " + "; ".join(cand) if cand else "  No frames."))
            continue
        L = sorted(frames.get(sid, []), key=lambda x: x[0]["t"])
        sats = tqs[n]
        if a.csv:
            for r, pb, p in L:
                snr = "" if r.get("snr") is None else f"{r['snr']:.1f}"
                print(f"TIANQI-{n},{r['t']},{r['f_hz'] / 1e6:.4f},{snr},{pb.hex()}")
            continue
        print(f"TIANQI-{n}  (NORAD {conf[n]['norad'] if n in conf else '?'}): byte 7 = {sid} (0x{sid:02x}), "
              f"{len(L)} CRC-ok frames, {tq.state[sid]['passes']} pass(es)")
        print(f"  {'UTC':<23}{'MHz':>9}{'SNR':>8}  {'b1-2':>5} {'clock':>9} grp {'el':>5} {'az':>5} {'km':>6}  frame")
        for r, pb, p in L:
            t = datetime.fromisoformat(r["t"].replace("Z", "+00:00"))
            tt = tq._ts.from_datetime(t)
            best = max(((s - tq._obs).at(tt).altaz() for s in sats), key=lambda x: float(x[0].degrees))
            el, az, dist = best
            hexs = pb.hex()
            snr = "" if r.get("snr") is None else f"{r['snr']:.1f}dB"
            print(f"  {r['t'][:23]:<23}{r['f_hz'] / 1e6:>9.4f}{snr:>8}  {pb[1:3].hex():>5} "
                  f"{p['clock']:>9}  0x{p['grp']:02x} {float(el.degrees):>5.1f} {float(az.degrees):>5.0f} "
                  f"{float(dist.km):>6.0f}  ({len(pb)} bytes)")
            print(f"    {hexs}")
    if a.csv:
        return
    print()
    print("b1-2 = bytes 1-2 in hex (frame counter in the high bits, steps every 15 s); clock = bytes 4-6 in seconds; el/az/km = elevation, "
          "azimuth and range of the named satellite from your station at the frame time.")


if __name__ == "__main__":
    main()
