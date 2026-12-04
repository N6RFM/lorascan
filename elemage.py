# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""How old are the orbital elements?  Used to warn when a catalog has gone stale.

Reads only the epoch of each object (Celestrak OMM .json/.csv, or 3-line/2-line TLE text), not the full
element sets, so it is fast even for the whole active catalog.  The median epoch is used, because a few
objects in any catalog have not been updated for months (decayed or silent) and say nothing about the file.

    python3 elemage.py active.json [more files]
"""
import csv
import json
import statistics
import sys
import time
from datetime import datetime, timezone

WARN_DAYS = 3.0        # predictions start to drift by minutes; neighbours in a train blur together
STALE_DAYS = 7.0
REFRESH_HINT = ('curl -fsSL "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json" '
                '-o active.new && mv active.new active.json   (then restart the scanner)')


def _iso(s):
    s = s.strip().replace("Z", "")
    d = datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.timestamp()


def _tle_epoch(line1):
    yy = int(line1[18:20])
    day = float(line1[20:32])
    year = 2000 + yy if yy < 57 else 1900 + yy
    return datetime(year, 1, 1, tzinfo=timezone.utc).timestamp() + (day - 1.0) * 86400.0


def epochs(path):
    """Unix time of the epoch of every object in the file."""
    low = path.lower()
    out = []
    if low.endswith(".json"):
        with open(path) as f:
            rows = json.load(f)
        if isinstance(rows, dict):
            rows = [rows]
        for r in rows:
            try:
                out.append(_iso(r["EPOCH"]))
            except (KeyError, ValueError):
                pass
    elif low.endswith(".csv"):
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                try:
                    out.append(_iso(r["EPOCH"]))
                except (KeyError, ValueError):
                    pass
    else:
        with open(path) as f:
            for line in f:
                if line.startswith("1 ") and len(line) >= 32:
                    try:
                        out.append(_tle_epoch(line))
                    except ValueError:
                        pass
    return out


def assess(path, ref_times=None, now=None):
    """Return dict(level, days, n, text).  level is 'ok', 'warn' or 'stale'.

    ref_times: Unix times the elements will be used for (detections).  Default is now.
    The age is then the median |epoch - reference|, so elements newer than the detections count as well as older ones.
    """
    now = time.time() if now is None else now
    try:
        ep = epochs(path)
    except (OSError, ValueError) as e:
        return dict(level="warn", days=None, n=0, text=f"cannot read orbital elements {path}: {e}")
    if not ep:
        return dict(level="warn", days=None, n=0, text=f"no epochs found in {path}")
    if ref_times:
        ref = statistics.median(ref_times)
        what = "from the detections"
    else:
        ref, what = now, "old"
    days = statistics.median(abs(ref - e) for e in ep) / 86400.0
    level = "stale" if days >= STALE_DAYS else "warn" if days >= WARN_DAYS else "ok"
    if what == "old":
        text = f"Orbital elements are {days:.1f} days old (median over {len(ep)} objects in {path})."
    else:
        text = f"Orbital elements are {days:.1f} days away from the detections (median over {len(ep)} objects in {path})."
    if level != "ok":
        text += (" Pass predictions and Doppler identifications get unreliable; refresh the catalog "
                 "(README: Keeping elements fresh).")
    return dict(level=level, days=days, n=len(ep), text=text)


if __name__ == "__main__":
    for p in sys.argv[1:] or ["active.json"]:
        r = assess(p)
        print(f"[{r['level'].upper():5}] {r['text']}")
