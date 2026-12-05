# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Name a table row from the last Identify run when the frame itself carries no satellite number.

Some frames (the CSTP telemetry beacon, for one) have no byte that says which satellite sent them.  Identify names the
pass by Doppler fit and saves it in identify-last.json; a row that falls inside such a pass (time and frequency) gets
that name in the "Who (hint)" column.  A pass that was only probable or resolved from the lists gets a "?".
"""
import json
import os
import re
from datetime import datetime, timezone

FILE = "identify-last.json"
SLOP_S = 30.0          # a row just outside a pass's first/last frame still belongs to it
SLOP_MHZ = 0.05        # Doppler moves a carrier about +-9 kHz; the pass's mid frequency is its centre
_cache = {}            # folder -> (mtime, passes)
FAMILY_ONLY = re.compile(r"^(?:[A-Za-z0-9 ./-]*\s)?(?:cstp-tlm|kosar|tag-\S+|hdr-\S+|-)?$")


def _ts(x):
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


def passes(folder):
    path = os.path.join(folder, FILE)
    try:
        m = os.path.getmtime(path)
    except OSError:
        _cache.pop(folder, None)
        return []
    hit = _cache.get(folder)
    if hit and hit[0] == m:
        return hit[1]
    out = []
    try:
        with open(path) as f:
            for g in json.load(f):
                try:
                    nm = g.get("tinygs") or g.get("db_name") or ""
                    lab = (nm + " (" + g["name"] + ")") if nm and nm != g["name"] else g["name"]
                    out.append(dict(t0=_ts(g["t0"]) - SLOP_S, t1=_ts(g["t1"]) + SLOP_S, f=float(g["f_mhz"]),
                                    label=lab, ok=g.get("grade") == "identified"))
                except (KeyError, ValueError, TypeError):
                    continue
    except (OSError, ValueError):
        out = []
    _cache[folder] = (m, out)
    return out


def lookup(folder, t, f_hz):
    """Label of the Identify pass that contains a detection at epoch time t and frequency f_hz, or None."""
    f = f_hz / 1e6
    best = None
    for p in passes(folder):
        if p["t0"] <= t <= p["t1"] and abs(f - p["f"]) <= SLOP_MHZ:
            d = abs(f - p["f"])
            if best is None or d < best[0]:
                best = (d, p)
    return None if best is None else best[1]["label"] + ("" if best[1]["ok"] else "?")


def refine(folder, who, d):
    """The table label for detection d: who, or the Identify pass's name when who names no satellite."""
    if not d.get("crc_ok") or not d.get("t"):
        return who
    if who and not FAMILY_ONLY.match(who):
        return who
    lab = lookup(folder, d["t"], d["f_hz"])
    if not lab:
        return who
    return f"{lab} (Doppler" + (f", {who.split()[-1]})" if who and who != "-" else ")")
