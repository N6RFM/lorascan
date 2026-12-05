#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""The passes Identify could not name, grouped by frequency, with what is known about each.

    .venv/bin/python tools/unid.py                       # everything unnamed in the saved fits
    .venv/bin/python tools/unid.py --mhz 435 438         # only that range
    .venv/bin/python tools/unid.py --min-frames 2        # skip lone detections

Reads identify-fits.json (every pass the last Identify run fitted) and identify-last.json (what it named).  A pass is
unnamed when the last run did not name it (identified, probable or dbresolved).  Passes within --gap MHz of each other are one candidate transmitter (a satellite heard
on several orbits sits on one frequency, shifted only by Doppler).  Per group it shows the passes, the settings, the
decoded frame lengths and first bytes (a satellite's frames usually share a header), and the best orbit candidates with
their fit error, which says whether any known satellite comes close.  Starlink candidates are left out (--starlink keeps them).
"""
import argparse
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import classify                                           # noqa: E402
import known                                              # noqa: E402

NAMED = ("identified", "probable", "dbresolved")


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def named_keys(last):
    """(start, MHz to 3 places) of every pass the last Identify run named: the saved fits hold the raw grade, which
    can still say ambiguous for a pass the database check then resolved."""
    return {(g.get("t0"), round(g.get("f_mhz", 0), 3)) for g in last if isinstance(g, dict)}


def passes(fits, lo, hi, min_frames, named=()):
    out = []
    for v in fits.values():
        if v.get("grade") in NAMED or v.get("grade") == "tianqi":
            continue
        if (v.get("t0"), round(v.get("fmid", 0) / 1e6, 3)) in named:
            continue
        f = v.get("fmid", 0) / 1e6
        if not lo <= f <= hi:
            continue
        fr = v.get("frames") or []
        if len(fr) < min_frames:
            continue
        out.append(v)
    return sorted(out, key=lambda v: v["fmid"])


def group(ps, gap):
    gs, cur = [], []
    for v in ps:
        if cur and (v["fmid"] - cur[-1]["fmid"]) / 1e6 > gap:
            gs.append(cur)
            cur = []
        cur.append(v)
    if cur:
        gs.append(cur)
    return gs


def frames_of(g):
    return [f for v in g for f in v.get("frames", [])]


def hexhead(f, n=6):
    h = f.get("payload_hex") or f.get("hex") or ""
    return h[:2 * n]


SKIP = ("STARLINK",)             # mega-constellation names: fits to them are chance matches, not leads


def cands(v, starlink):
    return [r for r in (v.get("rows") or []) if starlink or not str(r.get("name", "")).upper().startswith(SKIP)]


def describe(i, g, starlink=False):
    fr = frames_of(g)
    fm = [v["fmid"] / 1e6 for v in g]
    sets = Counter(f"SF{v.get('sf')}/{(v.get('bw') or 0) / 1e3:g}k" for v in g)
    print(f"\nGroup {i}: {min(fm):.4f}-{max(fm):.4f} MHz, {len(g)} pass(es), {len(fr)} decoded frame(s), "
          + ", ".join(f"{k} x{n}" for k, n in sets.most_common()))
    lens = Counter(len(bytes.fromhex(f.get("payload_hex") or f.get("hex") or "")) for f in fr)
    heads = Counter(hexhead(f) for f in fr if hexhead(f))
    if lens:
        print("  frame lengths: " + ", ".join(f"{n} bytes x{c}" for n, c in lens.most_common(4)))
    if heads:
        print("  first bytes:   " + ", ".join(f"{h} x{c}" for h, c in heads.most_common(4)))
    fmid, bw = sum(fm) / len(fm) * 1e6, g[0].get("bw")
    hints = classify.channel_hints(fmid, bw)
    if hints:
        print("  channel hints: " + "; ".join(f"{n} {nom:.3f} ({src})" for n, nom, src in hints[:4]))
    print(f"  {'start (UTC)':<20}{'MHz':>10} {'dets':>5} {'frames':>6}  grade      best candidate (rms Hz, max el)")
    for v in sorted(g, key=lambda v: v.get("t0") or ""):
        t0 = (v.get("t0") or "")[:19].replace("T", " ")
        rows = cands(v, starlink)
        single = v.get("grade") == "single"              # one detection fits any curve: its "best candidate" is chance
        b = "no fit (one detection)" if single else f"{rows[0].get('name', '?')} #{rows[0].get('norad')} ({rows[0].get('rms', 0):.0f} Hz, {rows[0].get('max_el', 0):.0f} deg)" if rows else "none"
        print(f"  {t0:<20}{v['fmid'] / 1e6:>10.4f} {v.get('n', 0):>5} {len(v.get('frames', [])):>6}  {v.get('grade', ''):<10} {b}")
        k = known.match(v["fmid"], [f.get("payload_hex") or f.get("hex") for f in v.get("frames", [])])
        if k:
            print(f"  {'':<20}{'':>10} {'':>5} {'':>6}  known list: {k[1] or 'NORAD ' + ', '.join(map(str, k[0]))}")
    # a candidate that keeps coming up across passes is the best lead
    votes = Counter()
    for v in g:
        for r in ([] if v.get("grade") == "single" else cands(v, starlink)[:3]):
            if r.get("rms", 1e9) <= 400:
                votes[(r.get("norad"), r.get("name"))] += 1
    if votes:
        print("  recurring candidates (within 400 Hz, top 3 of a pass): "
              + "; ".join(f"{n} #{k} in {c} pass(es)" for (k, n), c in votes.most_common(4)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=".", help="folder with identify-fits.json")
    ap.add_argument("--mhz", type=float, nargs=2, default=(0, 1e4), metavar=("LO", "HI"))
    ap.add_argument("--min-frames", type=int, default=1, help="only passes with at least this many decoded frames")
    ap.add_argument("--starlink", action="store_true", help="keep Starlink in the candidate lists (left out by default)")
    ap.add_argument("--gap", type=float, default=0.05, help="MHz: passes closer than this form one group (default 0.05)")
    a = ap.parse_args(argv)
    known.load(os.path.join(a.dir, "known-sats.json") if os.path.exists(os.path.join(a.dir, "known-sats.json")) else None)
    fits = load(os.path.join(a.dir, "identify-fits.json"))
    if not fits:
        raise SystemExit("no identify-fits.json here: run Identify once (Review page) first")
    last = load(os.path.join(a.dir, "identify-last.json"))
    named = named_keys(last if isinstance(last, list) else [])
    if not named:
        print("note: no identify-last.json, so passes the database resolved are listed too")
    ps = passes(fits, a.mhz[0], a.mhz[1], a.min_frames, named)
    gs = group(ps, a.gap)
    print(f"{len(ps)} unnamed pass(es) in {len(gs)} frequency group(s)")
    for i, g in enumerate(sorted(gs, key=lambda g: -len(frames_of(g))), 1):
        describe(i, g, a.starlink)


if __name__ == "__main__":
    main()
