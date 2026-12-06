#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Which CSTP telemetry frames come from the SAME physical satellite?  Group them by boot time.

    .venv/bin/python tools/boots.py                    # reads detections.jsonl here
    .venv/bin/python tools/boots.py --mhz 436.8 437.0  # only frames in that range

The CSTP telemetry beacon (00 02 7e c0 3e ...) has no satellite number, but every frame carries the uptime since the last
reset.  Boot time = time received - uptime stays the same for one satellite until it resets, however many days or channels
lie between the frames, so frames with the same boot time (within --tol seconds) are one satellite.  Several satellites
sharing a channel (436.9, 437.89) show up as separate boot times.  A reset moves the boot time: the same satellite can then
appear as a new group (the resets counter, shown, goes up by one).
"""
import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import classify                                           # noqa: E402
from identify import parse_time                           # noqa: E402  (the log's t is a number or an ISO string)


def frames(path, lo=0.0, hi=1e4, stats=None):
    """[(t, mhz, uptime_s, resets, frame#)] for the CRC-ok CSTP beacon frames of a detections log."""
    out = []
    st = stats if stats is not None else {}
    st.update(lines=0, crc_ok=0, cstp=0, errors=0)
    with open(path) as f:
        for line in f:
            try:
                d = json.loads(line)
                st["lines"] += 1
                if not d.get("crc_ok") or not d.get("payload_hex") or not d.get("t"):
                    continue
                st["crc_ok"] += 1
                pb = bytes.fromhex(d["payload_hex"])
                if classify.family(pb) != "cstp-tlm":
                    continue
                st["cstp"] += 1
                r = classify.decode_cstp(pb)
                mhz = d["f_hz"] / 1e6
                if r and lo <= mhz <= hi and r.get("uptime_s") is not None:
                    out.append((parse_time(d["t"]).timestamp(), mhz, int(r["uptime_s"]), int(r.get("resets", 0)), int(r.get("frame", 0))))
            except (ValueError, KeyError, TypeError):
                st["errors"] += 1
                continue
    return out


def group(fr, tol=30.0):
    """Frames whose boot time (t - uptime) lies within tol seconds of the group's first: [[(boot, frame tuple)]]."""
    items = sorted(((t - up, (t, mhz, up, rs, n)) for t, mhz, up, rs, n in fr), key=lambda x: x[0])
    groups = []
    for b, f in items:
        if groups and b - groups[-1][0][0] <= tol:
            groups[-1].append((b, f))
        else:
            groups.append([(b, f)])
    return groups


def named_passes(path):
    """[(t0, t1, mhz, name, grade)] of the passes the last Identify run named (identify-last.json), or []."""
    try:
        rows = json.load(open(path))
    except (OSError, ValueError):
        return []
    out = []
    for r in rows if isinstance(rows, list) else []:
        try:
            out.append((parse_time(r["t0"]).timestamp(), parse_time(r["t1"]).timestamp(), float(r["f_mhz"]),
                        r.get("tinygs") or r.get("name") or "", r.get("grade", "")))
        except (KeyError, ValueError, TypeError):
            continue
    return out


def label(g, named, slack=90.0, mhz_tol=0.06):
    """What Identify called the passes these frames were heard in: 'NAME grade xN; ...' (best first), or ''."""
    votes = Counter()
    for _, (t, mhz, _, _, _) in g:
        for t0, t1, f, name, gr in named:
            if t0 - slack <= t <= t1 + slack and abs(mhz - f) <= mhz_tol and name:
                votes[(name, gr)] += 1
    return "; ".join(f"{n} ({gr}) x{c}" for (n, gr), c in votes.most_common(3))


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%M:%S")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log", nargs="?", default="detections.jsonl")
    ap.add_argument("--mhz", type=float, nargs=2, default=(0.0, 1e4), metavar=("LO", "HI"))
    ap.add_argument("--tol", type=float, default=30.0, help="seconds the boot time may differ (default 30)")
    ap.add_argument("--min-frames", type=int, default=2)
    a = ap.parse_args(argv)
    st = {}
    try:
        fr = frames(a.log, *a.mhz, stats=st)
    except OSError as e:
        raise SystemExit(f"cannot read {a.log}: {e} (run it in the folder with the log, or give the path)")
    print(f"{a.log}: {st['lines']} line(s), {st['crc_ok']} CRC-ok, {st['cstp']} CSTP telemetry, {st['errors']} unreadable")
    gs = [g for g in group(fr, a.tol) if len(g) >= a.min_frames]
    print(f"{len(fr)} CSTP beacon frame(s); {len(gs)} boot-time group(s) with {a.min_frames}+ frames (one group = one satellite)")
    named = named_passes(os.path.join(os.path.dirname(os.path.abspath(a.log)), "identify-last.json"))
    print(f"  {'boot (UTC)':<15} {'frames':>6} {'resets':>6}  {'first heard':<15} {'last heard':<15} MHz range / frame# / named by Identify")
    for g in sorted(gs, key=lambda g: g[0][0]):
        ts = [f[0] for _, f in g]
        mh = [f[1] for _, f in g]
        nums = sorted(f[4] for _, f in g)
        print(f"  {utc(sum(b for b, _ in g) / len(g)):<15} {len(g):>6} {g[0][1][3]:>6}  {utc(min(ts)):<15} {utc(max(ts)):<15} "
              f"{min(mh):.4f}-{max(mh):.4f}   frame# {nums[0]}..{nums[-1]}")
        lab = label(g, named)
        if lab:
            print(f"  {'':<15} {'':>6} {'':>6}  Identify: {lab}")


if __name__ == "__main__":
    main()
