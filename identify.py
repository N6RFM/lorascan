#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Offline identification of logged LoRa detections from orbital elements.

Input  : detections.jsonl, one JSON object per detection, e.g.
         {"t": "2026-11-21T02:15:07Z", "f_hz": 436350312.0, "sf": 8, "bw": 62500,
          "snr": -9.5, "crc_ok": true, "payload_hex": "34..."}
         t     = UTC of packet start (ISO string or epoch seconds); keep it accurate,
                 because a 0.5 s error is about 100 Hz of Doppler near closest approach
         f_hz  = refined absolute carrier estimate (center frequency + offset, per packet,
                 taken from the same block so retunes do not confuse it)
Elements: the whole catalog you want to test: 3-line TLE text, or Celestrak OMM .json/.csv.

For each group of detections (same SF/BW, one pass), every catalog object is tested:
  1. it must be above the horizon at every detection time,
  2. Doppler curve:  f_meas(t) = A - (f / c) * range_rate(t), with one free constant A
     (A absorbs the transmitter's true frequency and your SDR's frequency error),
  3. objects are ranked by the rms of the residual.
A single short pass cannot separate close orbital neighbours, so the output reports the
margin to the runner-up and the Doppler span covered. Decoded payload text is printed too.
"""
import argparse
import json
import sys
from datetime import datetime, timezone

import numpy as np
from skyfield.api import load, wgs84

from retune_scheduler import load_elements   # TLE / OMM loader

C_KM_S = 299792.458


def parse_time(x):
    if isinstance(x, (int, float)):
        return datetime.fromtimestamp(x, timezone.utc)
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def load_detections(path):
    out = []
    with open(path) as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                d = json.loads(ln)
                d["_t"] = parse_time(d["t"])
                out.append(d)
    return sorted(out, key=lambda d: (d["sf"], d["bw"], d["_t"]))


def group_detections(dets, max_gap_s=900, base_hz=300.0, rate_hz_s=200.0, cap_hz=25e3):
    """Chain detections into passes: same SF/BW, small time gap, frequency step the Doppler
    rate could explain. Nearest-frequency group wins if several qualify."""
    groups = []
    for d in sorted(dets, key=lambda d: d["_t"]):
        best, best_df = None, None
        for g in groups:
            last = g[-1]
            if (last["sf"], last["bw"]) != (d["sf"], d["bw"]):
                continue
            dt = (d["_t"] - last["_t"]).total_seconds()
            if dt > max_gap_s:
                continue
            df = abs(d["f_hz"] - last["f_hz"])
            if df <= min(base_hz + rate_hz_s * dt, cap_hz) and (best is None or df < best_df):
                best, best_df = g, df
        if best is None:
            groups.append([d])
        else:
            best.append(d)
    return groups


def fit_candidate(sat, observer, ts, tt, f_meas):
    diff = (sat - observer).at(tt)
    alt = diff.altaz()[0].degrees
    pos, vel = diff.position.km, diff.velocity.km_per_s
    rr = (pos * vel).sum(axis=0) / np.linalg.norm(pos, axis=0)      # km/s, + = receding
    shape = -float(np.median(f_meas)) * rr / C_KM_S
    A = float(np.mean(f_meas - shape))
    resid = f_meas - (A + shape)
    return {
        "rms": float(np.sqrt(np.mean(resid**2))),
        "A": A,
        "min_el": float(alt.min()),
        "max_el": float(alt.max()),
        "span": float(shape.max() - shape.min()),
    }


def identify_group(group, elements, observer, ts, min_el=-1.0, top=5):
    tt = ts.from_datetimes([d["_t"] for d in group])
    f = np.array([d["f_hz"] for d in group], dtype=float)
    rows, rejected = [], 0
    for norad, sat in elements.items():
        try:
            r = fit_candidate(sat, observer, ts, tt, f)
        except Exception:            # decayed / propagation error for this epoch
            continue
        if r["min_el"] < min_el:
            rejected += 1
            continue
        r.update(norad=norad, name=getattr(sat, "name", "") or str(norad))
        rows.append(r)
    rows.sort(key=lambda r: r["rms"])
    return rows[:top], len(rows), rejected


def merge_overlapping(groups, min_overlap=0.5):
    """Merge groups (same SF/BW) whose time spans overlap: a hopping transmitter shows up as several
    frequency tracks that share one Doppler curve."""
    spans = [(g[0]["_t"], g[-1]["_t"]) for g in groups]
    used, merged = set(), []
    for i, g in enumerate(groups):
        if i in used:
            continue
        cur, (a0, a1) = [g], spans[i]
        used.add(i)
        changed = True
        while changed:
            changed = False
            for j, h in enumerate(groups):
                if j in used or (h[0]["sf"], h[0]["bw"]) != (g[0]["sf"], g[0]["bw"]):
                    continue
                b0, b1 = spans[j]
                ov = (min(a1, b1) - max(a0, b0)).total_seconds()
                short = min((a1 - a0).total_seconds(), (b1 - b0).total_seconds())
                if ov > 0 and ov >= min_overlap * max(short, 1.0):
                    cur.append(h)
                    used.add(j)
                    a0, a1 = min(a0, b0), max(a1, b1)
                    changed = True
        merged.append(cur)
    return merged


def identify_multi(tracks, elements, observer, ts, min_el=-1.0, top=5):
    """One orbit for several frequency tracks: each track gets its own constant."""
    dets = [d for g in tracks for d in g]
    tt = ts.from_datetimes([d["_t"] for d in dets])
    f = np.array([d["f_hz"] for d in dets], dtype=float)
    lab = np.concatenate([[k] * len(g) for k, g in enumerate(tracks)])
    rows, rejected = [], 0
    for norad, sat in elements.items():
        try:
            diff = (sat - observer).at(tt)
            alt = diff.altaz()[0].degrees
            pos, vel = diff.position.km, diff.velocity.km_per_s
            rr = (pos * vel).sum(axis=0) / np.linalg.norm(pos, axis=0)
        except Exception:
            continue
        if alt.min() < min_el:
            rejected += 1
            continue
        shape = -f * rr / C_KM_S
        resid = np.empty_like(f)
        A = []
        for k in range(len(tracks)):
            m = lab == k
            ak = float(np.mean(f[m] - shape[m]))
            A.append(ak)
            resid[m] = f[m] - shape[m] - ak
        rows.append(dict(norad=norad, name=getattr(sat, "name", "") or str(norad),
                         rms=float(np.sqrt(np.mean(resid**2))), A=A,
                         min_el=float(alt.min()), max_el=float(alt.max()),
                         span=float(shape.max() - shape.min())))
    rows.sort(key=lambda r: r["rms"])
    return rows[:top], len(rows), rejected


def payload_text(d):
    h = d.get("payload_hex")
    if not h:
        return None
    b = bytes.fromhex(h)
    s = "".join(chr(c) if 32 <= c < 127 else "." for c in b)
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--detections", required=True)
    ap.add_argument("--elements", required=True)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0, help="metres")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--min-el", type=float, default=-1.0, help="reject if below this at any detection")
    ap.add_argument("--crc-only", action="store_true", help="use only detections with crc_ok true")
    ap.add_argument("--merge", action="store_true",
                    help="also fit overlapping frequency tracks together (frequency-hopping transmitters)")
    a = ap.parse_args(argv)

    ts = load.timescale()
    obs = wgs84.latlon(a.lat, a.lon, a.alt)
    dets = load_detections(a.detections)
    if a.crc_only:
        dets = [d for d in dets if d.get("crc_ok")]
    elements = load_elements(a.elements, ts)
    print(f"{len(dets)} detections, {len(elements)} catalog objects", file=sys.stderr)
    try:
        import elemage
        _ts = [d["_t"].timestamp() for d in dets]
        _r = elemage.assess(a.elements, ref_times=_ts or None)
        if _r["level"] != "ok":
            print("WARNING: " + _r["text"], file=sys.stderr)
    except Exception as e:                        # noqa: BLE001
        print(f"(could not check element age: {e})", file=sys.stderr)

    groups = group_detections(dets)
    print(f"{len(groups)} groups to fit", file=sys.stderr)
    for gi, g in enumerate(groups, 1):
        t0, t1 = g[0]["_t"], g[-1]["_t"]
        fs = np.array([d["f_hz"] for d in g])
        print(f"\n=== group {gi}/{len(groups)}: {len(g)} detections  SF{g[0]['sf']} BW{g[0]['bw']/1e3:g}k  "
              f"{t0:%Y-%m-%d %H:%M:%S}..{t1:%H:%M:%S} UTC  "
              f"{fs.min()/1e6:.4f}-{fs.max()/1e6:.4f} MHz")
        for d in g:
            p = payload_text(d)
            if p and d.get("crc_ok"):
                print(f"    decoded @ {d['_t']:%H:%M:%S}: {p}")
        rows, n_ok, n_rej = identify_group(g, elements, obs, ts, a.min_el, a.top)
        if not rows:
            print("    no candidate above the horizon fits")
            continue
        print(f"    {n_ok} objects were up at every detection time ({n_rej} ruled out by visibility)")
        print(f"    {'object':<22}{'NORAD':>8}{'rms Hz':>9}{'tx f0 MHz':>12}{'el range':>12}")
        for r in rows:
            print(f"    {r['name'][:21]:<22}{r['norad']:>8}{r['rms']:>9.1f}"
                  f"{r['A']/1e6:>12.4f}{r['min_el']:>6.0f}-{r['max_el']:.0f} deg")
        span = rows[0]["span"]
        notes = []
        if len(g) < 3:
            notes.append(f"only {len(g)} detection(s): ranking is weak")
        if span < 500:
            notes.append(f"Doppler span only {span:.0f} Hz")
        if len(rows) > 1 and rows[1]["rms"] < 1.5 * max(rows[0]["rms"], 1.0):
            notes.append("runner-up is within 1.5x of the best: not separable")
        if notes:
            print("    caution: " + "; ".join(notes))

    if a.merge:
        allg = group_detections(dets)
        for mi, tracks in enumerate(merge_overlapping(allg), 1):
            if len(tracks) < 2:
                continue
            n = sum(len(g) for g in tracks)
            d0 = min(g[0]["_t"] for g in tracks)
            d1 = max(g[-1]["_t"] for g in tracks)
            print(f"\n=== merged pass {mi}: {len(tracks)} frequency tracks, {n} detections  "
                  f"{d0:%H:%M:%S}..{d1:%H:%M:%S} UTC  (one orbit, one constant per track)")
            rows, n_ok, n_rej = identify_multi(tracks, elements, obs, ts, a.min_el, a.top)
            if not rows:
                print("    no candidate above the horizon fits")
                continue
            print(f"    {n_ok} objects up at every detection time ({n_rej} ruled out)")
            print(f"    {'object':<22}{'NORAD':>8}{'rms Hz':>9}{'el range':>12}   track constants (MHz)")
            for r in rows:
                print(f"    {r['name'][:21]:<22}{r['norad']:>8}{r['rms']:>9.1f}"
                      f"{r['min_el']:>6.0f}-{r['max_el']:.0f} deg   "
                      + " ".join(f"{x/1e6:.4f}" for x in r["A"]))
            if len(rows) > 1 and rows[1]["rms"] < 1.5 * max(rows[0]["rms"], 1.0):
                print("    caution: runner-up within 1.5x of the best: not separable")


if __name__ == "__main__":
    main()
