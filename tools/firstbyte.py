#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Does the first byte of the 130-byte frames name the transmitter?

    .venv/bin/python tools/firstbyte.py            # first byte of 130-byte frames vs the satellites Identify named
    .venv/bin/python tools/firstbyte.py --len 68   # another frame length

Reads identify-last.json (folder of the detection log, --dir) and lists, for every satellite Identify named, the first
bytes its frames of that length start with.  If each satellite always shows its own byte, and no byte is shared between
satellites, the byte is an identifier and the unnamed frames can be matched by it.
"""
import argparse
import json
import os
from collections import defaultdict


def collect(last, length):
    """{first byte: {(norad, name): number of frames}} for the frames of this length in the named passes."""
    out = defaultdict(lambda: defaultdict(int))
    for g in last:
        for fr in g.get("frames", []):
            h = fr.get("hex") or ""
            if len(h) == 2 * length:
                out[h[:2]][(g.get("norad"), g.get("name"), round(g.get("f_mhz", 0), 3))] += 1
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=".", help="folder of the detection log (default: here)")
    ap.add_argument("--len", type=int, default=130, help="frame length in bytes (default 130)")
    a = ap.parse_args(argv)
    try:
        with open(os.path.join(a.dir, "identify-last.json")) as f:
            last = json.load(f)
    except (OSError, ValueError):
        raise SystemExit("no identify-last.json here: run Identify once (Review page) first")
    by = collect(last, a.len)
    if not by:
        print(f"no {a.len}-byte frames in the named passes")
        return
    print(f"first byte of {a.len}-byte frames in the passes Identify named:")
    for b in sorted(by):
        sats = by[b]
        print(f"  {b}  " + "; ".join(f"{name} #{n} @{mhz:.3f} x{c}" for (n, name, mhz), c in sorted(sats.items())))
    mixed = {b for b, s in by.items() if len({n for n, _, _ in s}) > 1}
    spread = defaultdict(set)
    for b, s in by.items():
        for n, _, _ in s:
            spread[n].add(b)
    many = {n for n, bs in spread.items() if len(bs) > 1}
    if mixed:
        print("shared by several satellites: " + ", ".join(sorted(mixed)))
    if many:
        print("satellites with several first bytes: " + ", ".join(str(n) for n in sorted(many)))
    if not mixed and not many:
        print("every satellite has its own first byte, and no byte is shared")


if __name__ == "__main__":
    main()
