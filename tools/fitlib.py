# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Doppler fits with a free frequency offset per pass: the shared core of scoreboard.py and calib.py.

A satellite explains a pass if   f_measured = f_expected(object) + offset   with ONE offset for the whole pass (the transmitter's
and the receiver's clock error).  The object that leaves the smallest scatter about its own offset wins; the ratio
rms(runner-up) / rms(winner) says how clearly.  Two bursts always fit anything, so a pass needs MIN_BURSTS to count.
"""
import json
import os
import statistics
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dopcheck import doppler_hz, parse_t        # noqa: E402

MIN_BURSTS = 3          # bursts above the horizon for a pass to count
PASS_GAP_S = 900.0      # bursts further apart than this belong to different passes


def load_detections(path, t0, t1, f0, span_hz, hdr=None, bw=None):
    """Detections of one channel in a window, each identical (t, f, payload) line counted once, optionally one frame family."""
    out, seen = [], set()
    with open(path) as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                d = json.loads(ln)
                d["_t"] = parse_t(d["t"])
            except (ValueError, KeyError):
                continue
            key = (d.get("t"), round(d.get("f_hz") or 0), d.get("payload_hex"))
            if key in seen:
                continue
            seen.add(key)
            if hdr and not (d.get("payload_hex") or "").lower().startswith(hdr.lower()):
                continue
            if bw is not None and d.get("bw") != bw:
                continue
            if t0 <= d["_t"] <= t1 and (not span_hz or abs((d.get("f_hz") or 0) - f0) <= span_hz):
                out.append(d)
    out.sort(key=lambda d: d["_t"])
    return out


def split_passes(dets, gap_s=PASS_GAP_S):
    groups, cur = [], []
    for d in dets:
        if cur and (d["_t"] - cur[-1]["_t"]).total_seconds() > gap_s:
            groups.append(cur)
            cur = []
        cur.append(d)
    if cur:
        groups.append(cur)
    return groups


def fit_pass(sats, me, ts, dets, f0):
    """{norad: dict(n, offset, rms)} for the objects that were above the horizon for at least MIN_BURSTS of these bursts."""
    res = {}
    for n, s in sats.items():
        errs = []
        for d in dets:
            el, fx = doppler_hz(s, me, ts, d["_t"], f0)
            if el > 0:
                errs.append(d["f_hz"] - fx)
        if len(errs) >= MIN_BURSTS:
            off = statistics.median(errs)
            rms = (sum((e - off) ** 2 for e in errs) / len(errs)) ** 0.5
            res[n] = dict(n=len(errs), offset=off, rms=rms)
    return res


def summarize(per_pass, cal_hz=0.0):
    """Roll the per-pass fits up per object.

    -> list sorted best first of dict(norad, passes, bursts, rms (median of the pass rms), offset (median, calibration removed),
    spread (stdev of the pass offsets, None for one pass), wins (passes in which it had the smallest rms)).
    """
    objs = {}
    for fits in per_pass:
        if not fits:
            continue
        best = min(fits, key=lambda k: fits[k]["rms"])
        for n, r in fits.items():
            o = objs.setdefault(n, dict(norad=n, passes=0, bursts=0, rms_l=[], off_l=[], wins=0))
            o["passes"] += 1
            o["bursts"] += r["n"]
            o["rms_l"].append(r["rms"])
            o["off_l"].append(r["offset"] - cal_hz)
            o["wins"] += n == best
    out = []
    for o in objs.values():
        out.append(dict(norad=o["norad"], passes=o["passes"], bursts=o["bursts"], rms=statistics.median(o["rms_l"]),
                        offset=statistics.median(o["off_l"]),
                        spread=statistics.pstdev(o["off_l"]) if len(o["off_l"]) > 1 else None, wins=o["wins"]))
    out.sort(key=lambda r: (r["rms"], -r["passes"]))
    return out


def verdict(rows, n_passes):
    """One honest word for the top of a scoreboard: (label, ratio).

    SUPPORTED needs: at least 2 passes and 8 bursts for the leader, it wins at least 2 passes and every pass it is in, the
    runner-up's rms at least 3x worse, and a leader whose offset repeats between passes (spread under 1.5 kHz).
    LEADING = ahead but not that clear.  OPEN = nothing yet.  A single pass can never be SUPPORTED.
    """
    if not rows:
        return "NO FIT", None
    lead = rows[0]
    ratio = None
    if len(rows) > 1 and lead["rms"] > 0:
        ratio = rows[1]["rms"] / lead["rms"]
    if (lead["passes"] >= 2 and lead["bursts"] >= 8 and lead["wins"] == lead["passes"] and lead["wins"] >= 2
            and (ratio is None or ratio >= 3.0) and (lead["spread"] is not None and lead["spread"] < 1500.0)):
        return "SUPPORTED", ratio
    if lead["wins"] >= 1 and (ratio is None or ratio >= 1.5):
        return "LEADING", ratio
    return "OPEN", ratio
