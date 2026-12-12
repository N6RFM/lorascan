# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Satellites known before the Doppler fit can tell them apart: the entries of known-sats.json (your own list; known-sats.example.json shows the format).

An entry names candidates (NORAD ids) for a channel (`mhz`, `tol_khz`), a frame layout (`prefix` = hex the frames start with,
`len` = frame length in bytes), or both.  A layout entry needs most of a pass's CRC-ok frames to fit it; with no `mhz` it
applies on any channel.  Identify keeps the entry's satellites among a pass's candidates and names the pass when one fits.
"""
import hashlib
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
# Your own list is known-sats.json (not tracked by git).  Without one the shipped known-sats.example.json is used, which holds only
# placeholders.  LORASCAN_KNOWN names another file (the tests use it).
KNOWN_FILE = os.environ.get("LORASCAN_KNOWN") or (os.path.join(_HERE, "known-sats.json") if os.path.exists(os.path.join(_HERE, "known-sats.json"))
                                                  else os.path.join(_HERE, "known-sats.example.json"))
KNOWN = []          # normalised entries, shared with identify (changed in place)


def load(path=None):
    """Read the list into KNOWN; returns the number of entries.  A missing or damaged file means no entries."""
    out = []
    try:
        with open(path or KNOWN_FILE) as f:
            raw = json.load(f)
        for e in raw.get("sats", []) if isinstance(raw, dict) else raw:
            ids = [int(n) for n in e.get("norad", [])]
            prefix = str(e.get("prefix", "")).lower().replace(" ", "")
            # a layout entry may carry no NORAD ids: it then only names the frames (a guess that no satellite is pinned to yet)
            if (ids and ("mhz" in e or prefix or e.get("len"))) or (not ids and prefix and "mhz" not in e):
                out.append(dict(mhz=float(e["mhz"]) if "mhz" in e else None, tol=float(e.get("tol_khz", 12.0)) * 1e3,
                                prefix=prefix, len=int(e["len"]) if e.get("len") else 0,
                                norad=ids, note=str(e.get("note", ""))))
    except (OSError, ValueError, TypeError, AttributeError):
        out = []
    KNOWN[:] = out
    return len(out)


def _fits(e, hexes):
    """Do most of these frames (hex strings) have the entry's length and start?  Entries with neither always do."""
    if not (e["prefix"] or e.get("len")):
        return True
    hexes = [h.lower() for h in hexes if h]
    ok = sum(1 for h in hexes if h.startswith(e["prefix"]) and (not e.get("len") or len(h) == 2 * e["len"]))
    return bool(hexes) and ok * 2 > len(hexes)


def entry(f_hz, hexes=()):
    """The best entry for a pass at f_hz with these CRC-ok frames, else None.  A layout beats a channel alone."""
    best, score = None, -1
    for e in KNOWN:
        if e["mhz"] is not None and abs(f_hz - e["mhz"] * 1e6) > e["tol"]:
            continue
        if not _fits(e, hexes):
            continue
        s = (2 if (e["prefix"] or e.get("len")) else 0) + (1 if e["mhz"] is not None else 0)
        if s > score:
            best, score = e, s
    return best


def match(f_hz, hexes=()):
    """(NORAD list, note) for the pass, else None."""
    e = entry(f_hz, hexes)
    return (e["norad"], e["note"]) if e else None


_loaded = dict(path=None, mtime=None)


def ensure(path=None):
    """Load the list the first time, and again whenever the file changes (the live page reads it while the scanner runs)."""
    p = path or KNOWN_FILE
    try:
        m = os.stat(p).st_mtime
    except OSError:
        m = None
    if _loaded["path"] != p or _loaded["mtime"] != m:
        load(p)
        _loaded.update(path=p, mtime=m)


def layout_name(payload_hex):
    """Short name for a frame whose length and first bytes match a layout entry without a channel (the first byte of the
    130-byte frames), e.g. "CSTP-4.2"; a trailing "?" marks an entry still marked "(guess)".  "" when none fits."""
    h = (payload_hex or "").lower()
    for e in KNOWN:
        if e["mhz"] is None and (e["prefix"] or e.get("len")) and _fits(e, [h]):
            head = e["note"].split(":")[0].strip() or "NORAD " + ",".join(map(str, e["norad"]))
            return head.replace(" (guess)", "") + "?" if "(guess)" in head else head
    return ""


def layout_norad(payload_hex):
    """NORAD ids of the layout entry that layout_name would pick for this frame (the first byte of the 130-byte frames), else []."""
    h = (payload_hex or "").lower()
    for e in KNOWN:
        if e["mhz"] is None and (e["prefix"] or e.get("len")) and _fits(e, [h]):
            return list(e["norad"])
    return []


def tag(f_hz, hexes=()):
    """Short hash of the entry that applies to this pass, so editing the list refits only the passes it touches."""
    e = entry(f_hz, hexes)
    return hashlib.sha1(json.dumps(e, sort_keys=True).encode()).hexdigest()[:8] if e else ""
