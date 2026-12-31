#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Fit every pass of one transmitter on its own: is the same object first on each pass?

A short burst fits several objects almost equally well (a lone satellite and a dense shell of others), so one good fit is a lead,
not an identification.  An identification holds when the same object is first on separate passes, ideally on different days.
This groups the 130-byte frames that start with one first byte into passes (a gap of more than 20 minutes starts a new one),
and runs fit_group.py on each pass that has enough frames.

    python3 tools/passfit.py --byte 4b --elements active.json --lat 40.0 --lon -90.0 --alt 200
    python3 tools/passfit.py --byte 4b --elements-dir elements-archive ...   # each pass with the elements nearest in time (tools/epochs.py)
    python3 tools/passfit.py --byte 4b --list              # only list the passes and their frame counts (no elements needed)
    python3 tools/passfit.py --mhz 437.55 437.60 ...       # a channel instead of a first byte: any frame length (beacons too)
    python3 tools/passfit.py --mhz 436.54 436.57 --len 68 ...    # only the 68-byte beacons on a channel that also carries 130-byte frames

--mhz takes every CRC-ok frame on the channel whatever its length, so it also fits 68-byte beacons.  Use it on a channel that one
transmitter owns; on a shared channel the passes mix several satellites and the fit means little (add --byte to narrow it to one).

Only frames with a valid CRC are fitted (a bad CRC can change the first byte).  Passes with fewer than --min-frames are listed and skipped.
"""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import epochs  # noqa: E402


def load_frames(path, byte=None, mhz=None, length=None, clock=None):
    """[(time, MHz, crc_ok)] of the frames to fit, sorted by time.

    With `byte` (two hex digits): the 130-byte frames that start with it.  With `mhz` = (low, high): the frames on that channel of any
    length (with `byte` too, only those that also start with it).  `length` (bytes) keeps only frames of that length.
    `clock` = (low, high) unix seconds keeps only CSTP-header frames whose clock field (4 bytes, little endian, at byte 6) lies in that
    window; an old or frozen clock (Polytech Universe-3 shows May 2023) then picks out one family of satellites."""
    out = []
    with open(path) as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            p = r.get("payload_hex") or ""
            if r.get("f_hz") is None:
                continue
            f = r["f_hz"] / 1e6
            if mhz is None:
                ok = len(p) == 260 and p[:2].lower() == byte.lower()
            else:
                ok = mhz[0] <= f <= mhz[1] and (byte is None or p[:2].lower() == byte.lower()) and bool(p)
            if ok and length is not None and len(p) != 2 * length:
                ok = False
            if ok and clock is not None:
                ok = len(p) >= 20 and p[:10].lower() == "00027ec03e" and clock[0] <= int.from_bytes(bytes.fromhex(p[12:20]), "little") <= clock[1]
            if ok:
                out.append((datetime.strptime(r["t"], "%Y-%m-%dT%H:%M:%S.%fZ"), r["f_hz"] / 1e6, bool(r.get("crc_ok"))))
    out.sort(key=lambda x: x[0])
    return out


def split_passes(frames, gap_min=20.0):
    """Group time-sorted frames into passes: a gap longer than gap_min minutes starts a new pass."""
    passes = []
    for fr in frames:
        if passes and fr[0] - passes[-1][-1][0] <= timedelta(minutes=gap_min):
            passes[-1].append(fr)
        else:
            passes.append([fr])
    return passes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--byte", help="first byte of the frames, two hex digits (for example 4b)")
    ap.add_argument("--mhz", type=float, nargs=2, metavar=("LO", "HI"), help="a channel: every frame of any length between LO and HI MHz")
    ap.add_argument("--len", dest="length", type=int, help="keep only frames of this length in bytes (68 = CSTP beacon, 130 = the 130-byte family)")
    ap.add_argument("--detections", default="detections.jsonl")
    ap.add_argument("--elements", default="active.json")
    ap.add_argument("--elements-dir", help="a folder of dated element sets (elements-archive): each pass is fitted with the set nearest in time")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--min-frames", type=int, default=4, help="fit passes with at least this many CRC-ok frames (default 4)")
    ap.add_argument("--gap", type=float, default=20.0, help="minutes of silence that start a new pass (default 20)")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--min-el", type=float, default=None, metavar="DEG", help="leave out objects below DEG degrees at any frame (0: visible only)")
    ap.add_argument("--list", action="store_true", help="only list the passes")
    a = ap.parse_args(argv)
    if not a.byte and not a.mhz:
        ap.error("give --byte (a first byte) or --mhz LO HI (a channel)")
    frames = load_frames(a.detections, a.byte, tuple(a.mhz) if a.mhz else None, a.length)
    if not frames:
        print("no frames with %s in %s" % ("first byte %s" % a.byte if a.byte and not a.mhz else "that channel", a.detections))
        return 1
    if not a.list and (a.lat is None or a.lon is None):
        ap.error("--lat and --lon are needed to fit (or use --list)")
    for ps in split_passes([f for f in frames if f[2]], a.gap):
        t0, t1 = ps[0][0], ps[-1][0]
        head = "%s .. %s UTC  %d frame(s)  %.4f-%.4f MHz" % (t0.strftime("%Y-%m-%d %H:%M:%S"), t1.strftime("%H:%M:%S"), len(ps),
                                                            min(f for _, f, _ in ps), max(f for _, f, _ in ps))
        if len(ps) < a.min_frames:
            print("skip  " + head + "  (fewer than %d)" % a.min_frames)
            continue
        print("\n=== " + head)
        if a.list:
            continue
        el, note = epochs.elements_for(a.elements, a.elements_dir, t0, t1)
        if note:
            print("    " + note)
        lo, hi = min(f for _, f, _ in ps) - 0.003, max(f for _, f, _ in ps) + 0.003
        s, e = t0 - timedelta(seconds=30), t1 + timedelta(seconds=30)
        cmd = [sys.executable, os.path.join(HERE, "..", "fit_group.py"), "--detections", a.detections, "--elements", el,
               "--lat", str(a.lat), "--lon", str(a.lon), "--alt", str(a.alt), "--mhz", "%.4f" % lo, "%.4f" % hi,
               "--utc", s.strftime("%H:%M:%S"), e.strftime("%H:%M:%S"), "--top", str(a.top)]
        if a.min_el is not None:
            cmd += ["--min-el", str(a.min_el)]
        if a.byte:                                                   # keep other transmitters inside the frequency window out of the fit
            cmd += ["--byte", a.byte]
        if a.length or (a.byte and not a.mhz):
            cmd += ["--len", str(a.length or 130)]
        out = subprocess.run(cmd, capture_output=True, text=True).stdout
        print("\n".join(x for x in out.splitlines() if "rms" in x or "best" in x)[:700])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
