#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Which satellite sends which CSTP beacon?  Fit each beacon spacecraft (one boot-time group) against the orbits of its launch.

The CSTP beacon has no satellite number, but frames with the same boot time (time received minus uptime) are one spacecraft
(tools/boots.py).  This takes every such group, splits it into passes, runs the same Doppler fit as tools/passfit.py on only
that spacecraft's frames, and keeps the best object of the group's launch.  A spacecraft that wins the same object on several
passes is matched.  The launch comes from the power-on time (received time minus total uptime); --family overrides it.

    python3 tools/beaconfit.py --elements-dir elements-archive --lat 40.0 --lon -90.0 --alt 200
    python3 tools/beaconfit.py --elements-dir elements-archive --lat 40.0 --lon -90.0 --alt 200 --launch 2026-257 --min-frames 3

Only CRC-ok beacons are used.  A pass needs --min-frames frames (default 3; fit_group needs 3, or 2 with a weak fit).  The
table shows, for each spacecraft, its boot rhythm, channel and the objects it won, with the fit rms in Hz and how many times
better the winner is than the runner-up of the same launch.  Satellites of one launch fly close together, so read a win as
a match only when it repeats and the margin is clear (1.5x or more); a pair that never separates is printed as such.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import beacons  # noqa: E402
import classify  # noqa: E402
import epochs  # noqa: E402
from identify import parse_time  # noqa: E402

# power-on times of the launches seen so far (the whole batch powers on within about a day)
LAUNCHES = (("2024-199", "2024-11-05T07:00:00Z"), ("2025-155", "2025-07-25T10:00:00Z"),
            ("2025-313", "2025-12-28T16:10:00Z"), ("2026-257", "2026-11-14T02:13:00Z"))
_ROW = re.compile(r"^\s*(\d+)\s+(.+?)\s+(\d{3,7})\s+rms\s+(\d+(?:\.\d+)?)\s+Hz")


def _epoch(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def launch_of(on, tol_h=30.0):
    for name, t in LAUNCHES:
        if on is not None and abs(on - _epoch(t)) <= tol_h * 3600:
            return name
    return None


def load(path):
    """[(t, mhz, uptime, resets, frame#, poweron, raw line)] for every CRC-ok CSTP beacon, duplicates dropped."""
    out, seen = [], set()
    with open(path) as f:
        for line in f:
            try:
                d = json.loads(line)
                key = (d.get("t"), round(d.get("f_hz") or 0), d.get("payload_hex"))
                if key in seen or not d.get("crc_ok") or not d.get("payload_hex"):
                    continue
                seen.add(key)
                pb = bytes.fromhex(d["payload_hex"])
                if classify.family(pb) != "cstp-tlm":
                    continue
                r = classify.decode_cstp(pb)
                if not r or r.get("uptime_s") is None or r.get("layout_differs"):
                    continue
                t = parse_time(d["t"]).timestamp()
                tot = int.from_bytes(pb[20:24], "little")
                on = t - tot if int(r["uptime_s"]) <= tot <= 4000 * 86400 else None
                out.append((t, d["f_hz"] / 1e6, int(r["uptime_s"]), int(r.get("resets", 0)), int(r.get("frame", 0)), on, line))
            except (ValueError, KeyError, TypeError):
                continue
    return out


def passes(frames, gap_min):
    ps = []
    for fr in sorted(frames, key=lambda x: x[0]):
        if ps and fr[0] - ps[-1][-1][0] <= gap_min * 60:
            ps[-1].append(fr)
        else:
            ps.append([fr])
    return ps


def family_rows(text):
    """[(rank, name, norad, rms)] of the 'family:' section of fit_group's output."""
    rows, on = [], False
    for ln in text.splitlines():
        if ln.rstrip().endswith("family:"):
            on = True
            continue
        m = _ROW.match(ln) if on else None
        if m:
            rows.append((int(m.group(1)), m.group(2), int(m.group(3)), float(m.group(4))))
    return rows


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%a %m-%d %H:%M")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--detections", default="detections.jsonl")
    ap.add_argument("--elements", default="active.json")
    ap.add_argument("--elements-dir", help="a folder of dated element sets (elements-archive): each pass is fitted with the set nearest in time")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--launch", help="only this launch (2026-257, 2025-155, ...)")
    ap.add_argument("--mhz", type=float, nargs=2, metavar=("LO", "HI"), help="only spacecraft whose beacons sit in this MHz range (a quick look at one channel)")
    ap.add_argument("--min-frames", type=int, default=3, help="frames of one spacecraft in one pass (default 3)")
    ap.add_argument("--min-group", type=int, default=3, help="frames a spacecraft needs in all (default 3)")
    ap.add_argument("--gap", type=float, default=20.0, help="minutes of silence that start a new pass (default 20)")
    ap.add_argument("--min-el", type=float, default=5.0, help="leave out objects below this elevation at any frame (default 5)")
    a = ap.parse_args(argv)
    fr = load(a.detections)
    tracks = [t for t in beacons.group([x[:5] + (x[5], x[6]) for x in fr]) if len(t) >= a.min_group]
    print("%d beacon frame(s), %d spacecraft with %d+ frames" % (len(fr), len(tracks), a.min_group))
    results = []
    for tr in sorted(tracks, key=lambda t: t[0][1][0]):
        its = [it for _, it in tr]
        ons = sorted(i[5] for i in its if i[5] is not None)
        on = ons[len(ons) // 2] if ons else None
        fam = launch_of(on)
        if not fam or (a.launch and fam != a.launch):
            continue
        if a.mhz and not a.mhz[0] <= sum(i[1] for i in its) / len(its) <= a.mhz[1]:
            continue
        boot = sum(b for b, _ in tr) / len(tr)
        wins, rms_list, margins = Counter(), defaultdict(list), defaultdict(list)
        npass = 0
        for ps in passes(its, a.gap):
            if len(ps) < a.min_frames:
                continue
            t0, t1 = datetime.fromtimestamp(ps[0][0], timezone.utc), datetime.fromtimestamp(ps[-1][0], timezone.utc)
            el, _ = epochs.elements_for(a.elements, a.elements_dir, t0.replace(tzinfo=None), t1.replace(tzinfo=None))
            with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as tf:
                for p in ps:
                    tf.write(p[6] if p[6].endswith("\n") else p[6] + "\n")
                tmp = tf.name
            lo, hi = min(p[1] for p in ps) - 0.003, max(p[1] for p in ps) + 0.003
            s, e = t0 - timedelta(seconds=30), t1 + timedelta(seconds=30)
            cmd = [sys.executable, os.path.join(HERE, "..", "fit_group.py"), "--detections", tmp, "--elements", el,
                   "--lat", str(a.lat), "--lon", str(a.lon), "--alt", str(a.alt), "--mhz", "%.4f" % lo, "%.4f" % hi,
                   "--utc", s.strftime("%H:%M:%S"), e.strftime("%H:%M:%S"), "--len", "68", "--family", fam, "--top", "3",
                   "--min-el", str(a.min_el)]
            try:
                out = subprocess.run(cmd, capture_output=True, text=True).stdout
            finally:
                os.unlink(tmp)
            rows = family_rows(out)
            if not rows:
                continue
            npass += 1
            wins[rows[0][2]] += 1
            rms_list[rows[0][2]].append(rows[0][3])
            if len(rows) > 1 and rows[0][3] > 0:
                margins[rows[0][2]].append(rows[1][3] / rows[0][3])
        results.append((fam, boot, its, wins, rms_list, margins, npass))
        print(".", end="", file=sys.stderr, flush=True)                  # one dot per spacecraft: a full run takes a few minutes
    print("\nlaunch    boot (UTC)        frames  MHz               passes  best object(s): NORAD x wins (rms Hz, margin over runner-up)")
    byobj = defaultdict(list)
    for fam, boot, its, wins, rms_list, margins, npass in sorted(results, key=lambda r: (r[0], r[1])):
        mh = [i[1] for i in its]
        txt = "  ".join("%d x%d (%s Hz, %.1fx)" % (n, c, "/".join("%.0f" % r for r in rms_list[n]),
                                                  sum(margins[n]) / len(margins[n]) if margins[n] else 0.0) for n, c in wins.most_common(3))
        print("%-8s  %-15s  %5d   %.3f-%.3f   %4d    %s" % (fam, utc(boot), len(its), min(mh), max(mh), npass, txt or "no pass fitted"))
        if wins:
            n, c = wins.most_common(1)[0]
            if c >= 2 and c > npass / 2:
                byobj[(fam, n)].append("%s %.2f MHz" % (utc(boot), sum(mh) / len(mh)))
    print("\nMATCHES  (an object that won at least twice, and most of a spacecraft's passes)")
    for (fam, n), spans in sorted(byobj.items()):
        print("  %-8s %d  <-  %s" % (fam, n, "; ".join(spans)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
