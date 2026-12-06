#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Has anyone named the satellites of launch 2026-257 yet (2026-257D, 2026-257F ... probably CSTP 5.x cubesats)?

    .venv/bin/python tools/watch257.py                   # looks in the folder you run it from
    .venv/bin/python tools/watch257.py --elements active.json

Reads the copies lorascan already keeps (it downloads nothing): active.json (the catalog names of the 2026-257 objects: they
read OBJECT D, OBJECT F ... until the operator names them), tinygs-supported.txt (any CSTP 5 / 257 entry) and satnogs-db-*.json
(any CSTP-5 entry or one that follows a 2026-257 catalogue number).  Those copies are refreshed when Identify runs, so run
Identify first for fresh answers.  --pattern changes the name search (default: CSTP.?5 and 261114).
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tinygs_list                                      # noqa: E402


def unnamed(name, oid):
    """CelesTrak calls an unnamed object OBJECT D, or just its designation (2026-257D)."""
    return bool(re.match(r"^OBJECT [A-Z]+$", name or "")) or (name or "").strip() == (oid or "").strip()


def elements(path):
    """[(norad, name, object id)] for the 2026-257 objects in an OMM JSON file."""
    try:
        rows = json.load(open(path))
    except (OSError, ValueError):
        return None
    return sorted((int(r["NORAD_CAT_ID"]), r.get("OBJECT_NAME", ""), r.get("OBJECT_ID", "")) for r in rows
                  if str(r.get("OBJECT_ID", "")).startswith("2026-257"))


def tinygs(path, pat, norads):
    try:
        text = open(path).read()
    except OSError:
        return None
    return [(n, name) for name, n in tinygs_list.parse(text) if n in norads or re.search(pat, name, re.I)]


def satnogs(folder, pat, norads):
    out, seen = [], False
    try:
        sats = json.load(open(os.path.join(folder, "satnogs-db-satellites.json")))
        seen = True
    except (OSError, ValueError):
        return None
    for s in sats:
        ids = {int(s[k]) for k in ("norad_cat_id", "norad_follow_id") if s.get(k)}
        if ids & norads or re.search(pat, s.get("name") or "", re.I):
            out.append((s.get("name"), sorted(ids), s.get("status")))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=".")
    ap.add_argument("--elements", default="active.json")
    ap.add_argument("--pattern", default=r"CSTP[ _-]?5|261114")
    a = ap.parse_args(argv)
    el = elements(os.path.join(a.dir, a.elements))
    norads = {n for n, _, _ in (el or [])}
    print("Catalog (active.json): " + ("not found" if el is None else f"{len(el)} object(s) of launch 2026-257"))
    for n, name, oid in el or []:
        print(f"  {n}  {oid:<10} {name}" + ("" if unnamed(name, oid) else "   <- named"))
    tg = tinygs(os.path.join(a.dir, "tinygs-supported.txt"), a.pattern, norads)
    print("TinyGS list: " + ("no copy here (run Identify once)" if tg is None else f"{len(tg)} match(es)"))
    for n, name in tg or []:
        print(f"  {n}  {name}")
    sn = satnogs(a.dir, a.pattern, norads)
    print("SatNOGS DB: " + ("no copy here (run Identify once)" if sn is None else f"{len(sn)} match(es)"))
    for name, ids, st in sn or []:
        print(f"  {name}  {ids}  {st}")
    if not (tg or sn) and not any(not unnamed(nm, oid) for _, nm, oid in (el or [])):
        print("Nothing named yet.")


if __name__ == "__main__":
    main()
