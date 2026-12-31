#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Fit all passes of one transmitter together, for a satellite that is heard only once or twice per pass.

tools/passfit.py fits each pass on its own and needs several frames in a pass.  A satellite that sends one or two frames per pass
never gets a fit that way.  This pools the CRC-ok frames of every pass (every day) into ONE fit with ONE carrier constant:
each frame is compared with the Doppler shift each candidate would have had at that moment, using the elements nearest in time
to its pass.  Only the right satellite follows all the frames, on many days and at many angles, and it must also have been above
the horizon at every frame, so a handful of frames is enough.

    python3 tools/poolfit.py --byte 35 --family 2023-091 --elements-dir elements-archive --lat 40.0 --lon -90.0 --alt 200
    python3 tools/poolfit.py --byte 35 --family 2023-091,2024-199,2025-155,2025-313 ...     # several launches
    python3 tools/poolfit.py --mhz 435.03 435.07 --len 130 --norad 57191 ...                # a channel, one candidate

Without --family or --norad every object in the elements is tried (slow: use it only to look for a surprise).
Read it as: a small rms (tens to a few hundred Hz) over many frames and passes, the same candidate first with a clear gap to the
next one, and visible at (nearly) every frame.  A good fit of a few frames is a lead, not an identification.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np
from skyfield.api import load, wgs84

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import epochs  # noqa: E402
import identify  # noqa: E402
import passfit  # noqa: E402
from retune_scheduler import load_elements  # noqa: E402

C_KM_S = 299792.458


def object_ids(path):
    """{norad: OBJECT_ID} from an OMM JSON elements file ({} for other formats)."""
    try:
        with open(path) as fh:
            return {int(r["NORAD_CAT_ID"]): str(r.get("OBJECT_ID", "")) for r in json.load(fh)}
    except Exception:                                                   # noqa: BLE001  (TLE text or CSV: no OBJECT_ID)
        return {}


def pooled_fit(passes, sets, obs, ts, f0, candidates, min_el=0.0):
    """[{norad, name, rms, A, kept, n, visible, min_el}] sorted by rms.

    passes: list of lists of (naive UTC datetime, MHz); sets: list of {norad: EarthSatellite}, one per pass (same order);
    f0: reference frequency in Hz for the Doppler scale; candidates: iterable of NORAD numbers."""
    f_all = np.array([mhz * 1e6 for ps in passes for _, mhz in ps], dtype=float)
    tts = [ts.from_datetimes([t.replace(tzinfo=timezone.utc) for t, _ in ps]) for ps in passes]
    out = []
    for n in candidates:
        if any(n not in s for s in sets):
            continue
        shapes, els = [], []
        try:
            for tt, s in zip(tts, sets):
                diff = (s[n] - obs).at(tt)
                els.append(diff.altaz()[0].degrees)
                pos, vel = diff.position.km, diff.velocity.km_per_s
                rr = (pos * vel).sum(axis=0) / np.linalg.norm(pos, axis=0)
                shapes.append(-f0 * rr / C_KM_S)
        except Exception:                                               # noqa: BLE001  (decayed / no position)
            continue
        shape, el = np.concatenate(shapes), np.concatenate(els)
        if not (np.isfinite(shape).all() and np.isfinite(el).all()):
            continue
        A, rms, kept = identify.robust_fit(f_all, shape)
        out.append(dict(norad=n, name=getattr(sets[0][n], "name", "") or str(n), rms=rms, A=A, kept=kept, n=len(f_all),
                        visible=int((el >= min_el).sum()), min_el=float(el.min()), el_all=el, res=f_all - shape - A))
    out.sort(key=lambda r: r["rms"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--byte", help="first byte of the frames, two hex digits (for example 35)")
    ap.add_argument("--mhz", type=float, nargs=2, metavar=("LO", "HI"), help="a channel instead of (or with) a first byte")
    ap.add_argument("--len", dest="length", type=int, help="only frames of this length in bytes")
    ap.add_argument("--clock", nargs=2, metavar=("FROM", "TO"), help="only CSTP-header frames whose own clock lies between two dates (YYYY-MM-DD), e.g. 2023-03-15 2023-07-13")
    ap.add_argument("--detections", default="detections.jsonl")
    ap.add_argument("--elements", default="active.json")
    ap.add_argument("--elements-dir", help="elements-archive: each pass is fitted with the set nearest in time")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--family", help="OBJECT_ID prefixes to try, comma separated (2023-091,2025-313)")
    ap.add_argument("--norad", type=int, action="append", help="a NORAD number to try (repeat for more)")
    ap.add_argument("--gap", type=float, default=20.0, help="minutes of silence that start a new pass (default 20)")
    ap.add_argument("--min-frames", type=int, default=4, help="fewest frames in all (default 4)")
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--detail", type=int, nargs="+", metavar="NORAD", help="a table of every frame: elevation and residual (Hz) of these objects")
    ap.add_argument("--min-el", type=float, default=0.0, metavar="DEG",
                    help="leave out candidates below DEG degrees at more than 10%% of the frames (default 0: it must have been above the horizon)")
    a = ap.parse_args(argv)
    if not a.byte and not a.mhz:
        ap.error("give --byte (a first byte) or --mhz LO HI (a channel); --clock narrows either")
    clock = None
    if a.clock:
        clock = tuple(int(datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()) for d in a.clock)
    frames = passfit.load_frames(a.detections, a.byte, tuple(a.mhz) if a.mhz else None, a.length, clock)
    frames = [f for f in frames if f[2]]
    passes = passfit.split_passes(frames, a.gap)
    n_frames = sum(len(p) for p in passes)
    print("%d CRC-ok frames in %d passes (%s to %s UTC)" % (
        n_frames, len(passes), frames[0][0].strftime("%Y-%m-%d") if frames else "-", frames[-1][0].strftime("%Y-%m-%d") if frames else "-"))
    if n_frames < a.min_frames:
        print("need at least %d frames in all" % a.min_frames)
        return 1
    ts = load.timescale()
    obs = wgs84.latlon(a.lat, a.lon, a.alt)
    cache, sets, ids = {}, [], {}
    for ps in passes:
        path, _note = epochs.elements_for(a.elements, a.elements_dir, ps[0][0], ps[-1][0])
        if path not in cache:
            cache[path] = load_elements(path, ts)
            ids.update(object_ids(path))
        sets.append(cache[path])
    print("%d element set(s) used" % len(cache))
    prefixes = tuple(p.strip() for p in (a.family or "").split(",") if p.strip())
    if a.norad or prefixes:
        cand = set(a.norad or []) | {n for n, oid in ids.items() if prefixes and oid.startswith(prefixes)}
    else:
        cand = set().union(*[set(s) for s in sets])
    if not cand:
        print("no candidates (does the elements file carry OBJECT_ID? use --norad)")
        return 1
    f0 = float(np.median([mhz * 1e6 for ps in passes for _, mhz, _ in ps]))
    rows = pooled_fit([[(t, mhz) for t, mhz, _ in ps] for ps in passes], sets, obs, ts, f0, sorted(cand), a.min_el)
    shown = [r for r in rows if r["visible"] >= 0.9 * r["n"]]
    print("%d candidates; %d visible at 90%% or more of the frames" % (len(rows), len(shown)))
    for i, r in enumerate(shown[:a.top]):
        print("%3d %-24s %6d  rms %6.0f Hz  carrier %.4f MHz  kept %d/%d  visible %d/%d  %s" % (
            i + 1, r["name"][:24], r["norad"], r["rms"], r["A"] / 1e6, r["kept"], r["n"], r["visible"], r["n"], ids.get(r["norad"], "")))
    if a.detail:
        by = {r["norad"]: r for r in rows}
        want = [n for n in a.detail if n in by]
        times = [t for ps in passes for t, _, _ in ps]
        mhzs = [m for ps in passes for _, m, _ in ps]
        print("\nframe by frame (el = degrees above the horizon, res = measured minus predicted, Hz):")
        print("%-19s %9s  " % ("UTC", "MHz") + "  ".join("%-17s" % ("%d el  res" % n) for n in want))
        for k, (t, m) in enumerate(zip(times, mhzs)):
            print("%-19s %9.4f  " % (t.strftime("%Y-%m-%d %H:%M:%S"), m) + "  ".join("%3.0f %+9.0f   " % (by[n]["el_all"][k], by[n]["res"][k]) for n in want))
    if len(shown) >= 2:
        print("gap between first and second: %.0f Hz (first %.0f, second %.0f)" % (shown[1]["rms"] - shown[0]["rms"], shown[0]["rms"], shown[1]["rms"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
