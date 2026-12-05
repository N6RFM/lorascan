#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Look back at what the log holds on one or more satellites.

    .venv/bin/python tools/satinfo.py SATDOS CSTP 61747            # names (any part) and/or NORAD numbers
    .venv/bin/python tools/satinfo.py CSTP --frames                # plus every decoded frame in hex
    .venv/bin/python tools/satinfo.py CSTP --detections            # plus every detection of each pass (CRC bad too)
    .venv/bin/python tools/satinfo.py 61747 --fits                 # plus unnamed passes where it was a candidate
    .venv/bin/python tools/satinfo.py CSTP --csv > cstp.csv        # satellite,UTC,MHz,SNR,hex per frame

Reads, from the folder of the detection log (--dir, default the current one): identify-last.json (what the last
Identify run named), identify-fits.json (every pass it fitted, with the best candidates), detections.jsonl and
satnogs-sent.jsonl (which frames went to SatNOGS).  Run Identify once first.  A name matches the catalogue name, the
SatNOGS name or the TinyGS name, ignoring case and punctuation.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def pt(x):
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def load_jsonl(path):
    out = []
    try:
        with open(path) as f:
            for ln in f:
                try:
                    out.append(json.loads(ln))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def matches(queries, norad, *names):
    for q in queries:
        if q.isdigit() and int(q) == int(norad or -1):
            return True
        nq = norm(q)
        if nq and not q.isdigit() and any(nq in norm(n) for n in names if n):
            return True
    return False


def fmt(t):
    return pt(t).strftime("%Y-%m-%d %H:%M:%S")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sats", nargs="+", help="names (any part, any case) or NORAD numbers")
    ap.add_argument("--dir", default=".", help="folder of detections.jsonl (default: here)")
    ap.add_argument("--detections", action="store_true", help="list every detection of each pass, CRC bad too")
    ap.add_argument("--frames", action="store_true", help="list every decoded frame in hex")
    ap.add_argument("--fits", action="store_true", help="also passes where it was one of the best candidates but not named")
    ap.add_argument("--csv", action="store_true", help="only satellite,UTC,MHz,SNR,hex per decoded frame")
    a = ap.parse_args(argv)

    ident = load_json(os.path.join(a.dir, "identify-last.json"), None)
    if ident is None:
        sys.exit("No identify-last.json in %s: run identification first (or give --dir)." % os.path.abspath(a.dir))
    dets = load_jsonl(os.path.join(a.dir, "detections.jsonl"))
    sent = load_jsonl(os.path.join(a.dir, "satnogs-sent.jsonl"))
    sent_t = {int(round(pt(r["t"]).timestamp() * 1000)) for r in sent}
    for d in dets:
        d["_ts"] = pt(d["t"]).timestamp()
    dets.sort(key=lambda d: d["_ts"])

    hits = [g for g in ident if matches(a.sats, g["norad"], g["name"], g.get("db_name"), g.get("tinygs"))]
    if a.csv:
        for g in sorted(hits, key=lambda g: g["frames"][0]["t"] if g["frames"] else ""):
            for f in g["frames"]:
                d = nearest(dets, f["t"])
                print(f"{g['name']},{fmt(f['t'])},{(d['f_hz'] / 1e6) if d else g['f_mhz']:.4f},"
                      f"{'' if not d or d.get('snr') is None else '%.1f' % d['snr']},{f['hex']}")
        return
    if not hits and not a.fits:
        names = sorted({f"{g['name']} ({g['norad']})" for g in ident})
        print("Nothing in the last Identify run matches " + ", ".join(a.sats) + ".")
        print("Named there: " + (", ".join(names) if names else "nothing") + "\nTry --fits for passes where it was only a candidate.")
        return

    by_sat = {}
    for g in hits:
        by_sat.setdefault(g["norad"], []).append(g)
    for norad, gs in sorted(by_sat.items(), key=lambda kv: kv[1][0]["name"]):
        gs.sort(key=lambda g: g.get("t0") or (g["frames"][0]["t"] if g["frames"] else ""))
        g0 = gs[0]
        nf = sum(len(g["frames"]) for g in gs)
        up = sum(1 for g in gs for f in g["frames"] if norad_sent(sent_t, f["t"]))
        print("=" * 100)
        print(f"{g0['name']}  NORAD {norad}" + (f"  SatNOGS: {g0['db_name']} ({g0['sat_id']})" if g0.get("db_name") else "")
              + (f"  TinyGS: {g0['tinygs']}" if g0.get("tinygs") else ""))
        print(f"  {len(gs)} pass(es), {sum(g['n'] for g in gs)} detections, {nf} decoded frame(s), "
              f"{up} sent to SatNOGS, {nf - up} not sent; grades: {', '.join(sorted({g['grade'] for g in gs}))}")
        print(f"  {'pass start (UTC)':<20}{'end':>9}  {'MHz':>9} {'SF/BW':>8} {'dets':>5} {'frames':>6} {'rms Hz':>7}  grade")
        for g in gs:
            t0 = g.get("t0") or (g["frames"][0]["t"] if g["frames"] else None)
            t1 = g.get("t1") or (g["frames"][-1]["t"] if g["frames"] else None)
            sfbw = f"{g['sf']}/{g['bw'] / 1e3:g}k" if g.get("sf") else "?"
            print(f"  {fmt(t0) if t0 else '?':<20}{pt(t1).strftime('%H:%M:%S') if t1 else '?':>9}  {g['f_mhz']:>9.4f} {sfbw:>8} "
                  f"{g['n']:>5} {len(g['frames']):>6} {g['rms']:>7.0f}  {g['grade']}")
            if a.detections and t0:
                lo, hi = pt(t0), pt(t1)
                for d in dets:
                    if lo.timestamp() <= d["_ts"] <= hi.timestamp() and (not g.get("sf") or (d["sf"], d["bw"]) == (g["sf"], g["bw"])):
                        print(f"      {fmt(d['t'])}  {d['f_hz'] / 1e6:9.4f} MHz  "
                              f"{'' if d.get('snr') is None else '%5.1f dB' % d['snr']:>9}  "
                              f"{'CRC ok' if d.get('crc_ok') else 'crc bad'}")
            if a.frames:
                for f in g["frames"]:
                    print(f"      {fmt(f['t'])}  {'sent' if norad_sent(sent_t, f['t']) else 'not sent'}")
                    print(f"        {f['hex']}")
        if not a.frames and nf:
            print("  (add --frames for the frame hex)")

    if a.fits:
        fits = load_json(os.path.join(a.dir, "identify-fits.json"), {})
        named = {(g.get("t0"), g["norad"]) for g in hits}
        rows = []
        for v in fits.values():
            for rank, r in enumerate(v.get("rows", [])):
                if matches(a.sats, r["norad"], r["name"]):
                    best = v["rows"][0]
                    rows.append((v, rank, r, best))
                    break
        print("=" * 100)
        print(f"Passes where it was among the best candidates: {len(rows)}"
              + ("" if fits else "  (no identify-fits.json: run Identify once)"))
        print(f"  {'candidate':<22}{'rank':>5}{'rms Hz':>8}  {'best fit of the pass':<26}{'rms Hz':>7}  {'MHz':>9} {'dets':>5}  grade")
        for v, rank, r, best in sorted(rows, key=lambda x: x[0]["fmid"]):
            print(f"  {r['name'][:21]:<22}{rank + 1:>5}{r['rms']:>8.0f}  {best['name'][:25]:<26}{best['rms']:>7.0f}  "
                  f"{v['fmid'] / 1e6:>9.4f} {v['n']:>5}  {v['grade']}")


def nearest(dets, t):
    import bisect
    tt = pt(t).timestamp()
    i = bisect.bisect_left(dets, tt - 0.5, key=lambda d: d["_ts"])
    best = None
    while i < len(dets) and dets[i]["_ts"] <= tt + 0.5:
        dt = abs(dets[i]["_ts"] - tt)
        if best is None or dt < best[0]:
            best = (dt, dets[i])
        i += 1
    return best[1] if best else None


def norad_sent(sent_t, t):
    ms = int(pt(t).timestamp() * 1000)
    return any(m in sent_t for m in (ms - 1, ms, ms + 1, ms + 2))


if __name__ == "__main__":
    main()
