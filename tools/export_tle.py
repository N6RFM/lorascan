#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Write a three-line TLE file from the shared CelesTrak list, for Gpredict (or any program that reads TLE text).

    python3 tools/export_tle.py                          # 2026-257 and 2025-155 into ~/satelements/gpredict.tle
    python3 tools/export_tle.py --launch 2025-313 --norad 61747
    python3 tools/export_tle.py --out ~/my.tle --launch 2026-257

--launch names a launch (international designator without the letter); every object of it is written.
--norad adds single objects.  With neither, the launches 2026-257 and 2025-155 are written.

Reads the shared file ~/satelements/celestrak-active.json (or $SATELEMENTS_DIR, or --elements FILE, an OMM JSON list
such as the scanner's active.json) and never downloads anything.  A catalogue number above 99999 does not fit the TLE
format: it is written in the Alpha-5 form that CelesTrak and Space-Track use (101394 becomes A1394).  A program that
does not read Alpha-5 sees catalogue number 0 for those objects; Gpredict needs a build with Alpha-5 support.

The file is replaced only when at least one object was found, so a cron line can run this after each refresh:

    27 */4 * * * python3 $HOME/lorascan/tools/export_tle.py >> $HOME/lorascan/export-tle.log 2>&1
"""
import argparse
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import shared_elements  # noqa: E402

DEFAULT_LAUNCHES = ["2026-257", "2025-155"]


def load(path):
    with open(path) as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("%s is not an OMM JSON list" % path)
    return data


def pick(objs, launches, norads):
    """Objects whose designator starts with a wanted launch (then a letter) or whose number is wanted."""
    out = []
    for o in objs:
        oid = str(o.get("OBJECT_ID", ""))
        try:
            n = int(o.get("NORAD_CAT_ID"))
        except (TypeError, ValueError):
            continue
        hit = n in norads
        for ln in launches:
            if oid.startswith(ln) and oid[len(ln):len(ln) + 1].isalpha():
                hit = True
        if hit:
            out.append(o)
    out.sort(key=lambda o: (str(o.get("OBJECT_ID", "")), int(o["NORAD_CAT_ID"])))
    return out


def to_tle(o):
    """(name, line1, line2) from one OMM record."""
    from sgp4.api import Satrec
    from sgp4 import omm, exporter
    sat = Satrec()
    omm.initialize(sat, o)
    l1, l2 = exporter.export_tle(sat)
    return str(o.get("OBJECT_NAME") or o.get("OBJECT_ID") or "OBJECT").strip(), l1, l2


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--launch", action="append", default=[], metavar="YYYY-NNN",
                    help="a launch designator, for example 2026-257 (repeat for more)")
    ap.add_argument("--norad", action="append", type=int, default=[], metavar="N", help="a NORAD number (repeat)")
    ap.add_argument("--elements", metavar="FILE", help="an OMM JSON list (default: the shared CelesTrak file)")
    ap.add_argument("--out", metavar="FILE", help="the TLE file to write (default: gpredict.tle in the shared folder)")
    a = ap.parse_args(argv)

    src = a.elements or os.path.join(shared_elements.shared_dir(), shared_elements.FILE)
    out = os.path.expanduser(a.out) if a.out else os.path.join(shared_elements.shared_dir(), "gpredict.tle")
    launches = a.launch or ([] if a.norad else DEFAULT_LAUNCHES)
    if not os.path.exists(src):
        print("no element file at %s: start the scanner (or press Update elements) first" % src)
        return 1
    try:
        objs = load(src)
    except (OSError, ValueError) as e:
        print("cannot read %s: %s" % (src, e))
        return 1
    chosen = pick(objs, launches, set(a.norad))
    if not chosen:
        print("no object of %s%s in %s; %s left as it is"
              % (", ".join(launches) or "-", " or NORAD " + ", ".join(map(str, a.norad)) if a.norad else "",
                 src, out))
        return 1
    lines, big = [], 0
    for o in chosen:
        try:
            name, l1, l2 = to_tle(o)
        except Exception as e:  # one bad record must not stop the rest
            print("skipped %s (%s): %s" % (o.get("OBJECT_ID"), o.get("NORAD_CAT_ID"), e))
            continue
        if int(o["NORAD_CAT_ID"]) > 99999:
            big += 1
        lines += [name, l1, l2]
    if not lines:
        print("nothing could be written; %s left as it is" % out)
        return 1
    d = os.path.dirname(out) or "."
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".gpredict-", suffix=".tmp", dir=d)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, out)
    print("wrote %d objects to %s (%d with Alpha-5 catalogue numbers)" % (len(lines) // 3, out, big))
    return 0


if __name__ == "__main__":
    sys.exit(main())
