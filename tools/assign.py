#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Which first byte belongs to which satellite of one launch?  Fit them together, one object to one byte.

Satellites of one launch fly within a few hundred Hz of each other, so a fit of one first byte at a time often cannot tell them
apart: the winner flips between passes.  But the first bytes are different satellites, so each object can match only one byte.
This runs the same fit as tools/passfit.py for every first byte of a pass, then adds up the rms of every one-to-one assignment of
objects to bytes and prints the lowest totals.  The assignment that wins on every pass, or on the sum of all of them, is the answer.

    python3 tools/assign.py --bytes 3c 3d 3e 3f --norad 64895 64883 64882 64884 --elements active.json --lat 40.0 --lon -90.0 --alt 200

--bytes and --norad are in the same order: the first object is the one you expect for the first byte, and so on.  The expected
assignment is marked, so you can see how far it is from the best.  Only passes where every byte has --min-frames CRC-ok frames
count towards the combined total; a pass with fewer bytes is still printed on its own.
"""
import argparse
import itertools
import os
import re
import subprocess
import sys
from datetime import timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import epochs  # noqa: E402
import passfit  # noqa: E402

MISSING_HZ = 1500.0                       # an object that is not in the fit's ranking at all counts as a bad fit
_ROW = re.compile(r"^\s*\d+\s+(.+?)\s+(\d{3,7})\s+rms\s+(\d+(?:\.\d+)?)\s+Hz")


def parse_ranking(text, norads):
    """{norad: rms Hz} from fit_group's ranking for the NORADs asked for (the first line for each wins)."""
    want = set(norads)
    out = {}
    for line in text.splitlines():
        m = _ROW.match(line)
        if m and int(m.group(2)) in want and int(m.group(2)) not in out:
            out[int(m.group(2))] = float(m.group(3))
    return out


def best_assignments(costs, norads, top=3):
    """costs: {byte: {norad: rms or None}} for the bytes fitted on one pass.  Every one-to-one assignment of distinct objects to
    those bytes, lowest total first: [(total, {byte: norad})]."""
    bytes_ = list(costs)
    out = []
    for perm in itertools.permutations(norads, len(bytes_)):
        t = 0.0
        for b, n in zip(bytes_, perm):
            v = costs[b].get(n)
            t += MISSING_HZ if v is None else v
        out.append((t, dict(zip(bytes_, perm))))
    out.sort(key=lambda x: x[0])
    return out[:top] if top else out


def fit_pass(frames, a):
    """fit_group.py's text for one set of frames: every object in the elements file ranked by rms."""
    t0, t1 = frames[0][0], frames[-1][0]
    lo, hi = min(f for _, f, _ in frames) - 0.003, max(f for _, f, _ in frames) + 0.003
    s, e = t0 - timedelta(seconds=30), t1 + timedelta(seconds=30)
    cmd = [sys.executable, os.path.join(HERE, "..", "fit_group.py"), "--detections", a.detections, "--elements", getattr(a, "elements_in_use", None) or a.elements,
           "--lat", str(a.lat), "--lon", str(a.lon), "--alt", str(a.alt), "--mhz", "%.4f" % lo, "%.4f" % hi,
           "--utc", s.strftime("%H:%M:%S"), e.strftime("%H:%M:%S"), "--top", "100000"]
    if getattr(a, "min_el", None) is not None:
        cmd += ["--min-el", str(a.min_el)]
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def sessions_of(frames_by_byte, gap_min):
    """Passes of the whole group: every CRC-ok frame of every byte, a gap of more than gap_min minutes starts a new one."""
    allf = sorted((f for fr in frames_by_byte.values() for f in fr), key=lambda x: x[0])
    return passfit.split_passes(allf, gap_min)


def label(assign, order):
    return "  ".join("%s=%d" % (b, assign[b]) for b in order if b in assign)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bytes", nargs="+", required=True, help="first bytes (two hex digits each), in the order of --norad")
    ap.add_argument("--norad", nargs="+", type=int, required=True, help="the objects, the expected one for each byte in the same order")
    ap.add_argument("--detections", default="detections.jsonl")
    ap.add_argument("--elements", default="active.json")
    ap.add_argument("--elements-dir", help="a folder of dated element sets (elements-archive): each pass is fitted with the set nearest in time")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--min-frames", type=int, default=4, help="a byte needs this many CRC-ok frames in a pass (default 4)")
    ap.add_argument("--gap", type=float, default=20.0, help="minutes of silence that start a new pass (default 20)")
    ap.add_argument("--min-el", type=float, default=None, metavar="DEG", help="leave out objects below DEG degrees at any frame (0: visible only)")
    ap.add_argument("--top", type=int, default=3, help="assignments to print for each pass (default 3)")
    ap.add_argument("--extra", type=int, nargs="*", default=[], help="more candidate objects that may match a byte (not expected for any)")
    a = ap.parse_args(argv)
    if len(a.bytes) != len(a.norad):
        ap.error("--bytes and --norad need the same number of entries")
    bytes_ = [b.lower() for b in a.bytes]
    cands = list(a.norad) + [n for n in a.extra if n not in a.norad]
    if len(cands) > 8:
        ap.error("at most 8 candidate objects (every assignment is tried)")
    expected = dict(zip(bytes_, a.norad))
    fr = {b: [f for f in passfit.load_frames(a.detections, b) if f[2]] for b in bytes_}
    if not any(fr.values()):
        print("no CRC-ok frames with those first bytes in %s" % a.detections)
        return 1
    combined, n_full = {}, 0
    for ses in sessions_of(fr, a.gap):
        t0, t1 = ses[0][0], ses[-1][0]
        costs = {}
        a.elements_in_use, note = epochs.elements_for(a.elements, a.elements_dir, t0, t1)
        if note:
            print("%s UTC  %s" % (t0.strftime("%Y-%m-%d %H:%M"), note))
        for b in bytes_:
            mine = [f for f in ses if f in fr[b]]
            if len(mine) >= a.min_frames:
                costs[b] = parse_ranking(fit_pass(mine, a), cands)
        head = "%s .. %s UTC" % (t0.strftime("%Y-%m-%d %H:%M:%S"), t1.strftime("%H:%M:%S"))
        if len(costs) < 2:
            print("skip  %s  (fewer than two bytes with %d frames)" % (head, a.min_frames))
            continue
        print("\n=== %s  bytes %s" % (head, " ".join(costs)))
        print("  rms Hz   " + "".join("%10d" % n for n in cands))
        for b, row in costs.items():
            print("  %-8s " % b + "".join("%10s" % ("-" if row.get(n) is None else "%.0f" % row[n]) for n in cands))
        ranked = best_assignments(costs, cands, 0)
        exp_here = {b: expected[b] for b in costs}
        for i, (tot, asg) in enumerate(ranked[:a.top]):
            print("  %d  total %6.0f Hz  %s%s" % (i + 1, tot, label(asg, bytes_), "   <- expected" if asg == exp_here else ""))
        pos = [i for i, (_, asg) in enumerate(ranked) if asg == exp_here]
        if pos and pos[0] >= a.top:
            print("  expected is number %d: total %.0f Hz  %s" % (pos[0] + 1, ranked[pos[0]][0], label(exp_here, bytes_)))
        if len(costs) == len(bytes_):
            n_full += 1
            for tot, asg in ranked:
                key = tuple(sorted(asg.items()))
                combined[key] = combined.get(key, 0.0) + tot
    if n_full >= 2:
        print("\n=== all %d passes with every byte, summed" % n_full)
        rows = sorted(combined.items(), key=lambda kv: kv[1])
        exp_key = tuple(sorted(expected.items()))
        for i, (key, tot) in enumerate(rows[:a.top]):
            print("  %d  total %6.0f Hz  %s%s" % (i + 1, tot, label(dict(key), bytes_), "   <- expected" if key == exp_key else ""))
        pos = [i for i, (k, _) in enumerate(rows) if k == exp_key]
        if pos and pos[0] >= a.top:
            print("  expected is number %d: total %.0f Hz" % (pos[0] + 1, rows[pos[0]][1]))
    elif n_full == 1:
        print("\n(only one pass has every byte, so there is no combined total)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
