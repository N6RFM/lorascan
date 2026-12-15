#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Dated copies of the orbital elements, so a pass can be fitted with the set nearest in time.

At about 500 km, drag makes old elements useless for telling apart the satellites of one launch (PE2BZ's lesson with the four
CSTP-4 objects).  The Update elements button keeps a gzipped copy of every merged set in elements-archive/ (60 kept).  This tool
adds a set by hand and lists what there is; tools/passfit.py and tools/assign.py take --elements-dir elements-archive and use,
for each pass, the set whose time is closest to the pass, before or after.

    python3 tools/epochs.py add active.json                                  # stamped with the file's time
    python3 tools/epochs.py add elements-cache/celestrak-active.dat --when 2026-12-11T21:05:00Z
    python3 tools/epochs.py list
"""
import argparse
import atexit
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import elements_src  # noqa: E402

_TMP = []


def _tmpdir():
    if not _TMP:
        _TMP.append(tempfile.mkdtemp(prefix="lorascan-elements-"))
        atexit.register(shutil.rmtree, _TMP[0], True)
    return _TMP[0]


def elements_for(elements, elements_dir, t0, t1=None):
    """(path of a plain .json elements file, a line saying which) for a pass from datetime t0 to t1 (UTC, naive).

    With elements_dir, the archived set closest in time to the middle of the pass; without one, or when the folder is empty,
    the single `elements` file."""
    if not elements_dir:
        return elements, ""
    t1 = t1 or t0
    mid = (t0.replace(tzinfo=timezone.utc).timestamp() + t1.replace(tzinfo=timezone.utc).timestamp()) / 2
    hit = elements_src.nearest_archive(elements_dir, mid)
    if not hit:
        return elements, "no archived elements in %s, using %s" % (elements_dir, elements)
    when, path = hit
    return elements_src.plain_json(path, _tmpdir()), "elements of %s UTC (%s from the pass)" % (
        time.strftime("%Y-%m-%d %H:%M", time.gmtime(when)), _span(abs(when - mid)))


def _span(sec):
    return "%.1f h" % (sec / 3600.0) if sec < 172800 else "%.1f days" % (sec / 86400.0)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    ad = sub.add_parser("add", help="archive an elements file (JSON/CSV/TLE, a CelesTrak download too)")
    ad.add_argument("file")
    ad.add_argument("--when", help="when the set was fetched, UTC, e.g. 2026-12-11T21:05:00Z (default: the file's time)")
    ad.add_argument("--dir", default=elements_src.ARCHIVE_DIR)
    ls = sub.add_parser("list", help="list the archived sets")
    ls.add_argument("--dir", default=elements_src.ARCHIVE_DIR)
    a = ap.parse_args(argv)
    if a.cmd == "list":
        rows = elements_src.list_archive(a.dir)
        for t, p in rows:
            print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(t)), os.path.basename(p))
        print("%d archived set(s) in %s" % (len(rows), a.dir))
        return 0
    with open(a.file, "rb") as f:
        objs = elements_src.to_omm(f.read())
    if a.when:
        when = datetime.strptime(a.when.replace("Z", ""), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    else:
        when = os.path.getmtime(a.file)
    path = elements_src.archive_objects(None, objs, now=when, keep=10 ** 6, dest=a.dir)      # hand-added sets are never pruned
    print("archived %d objects as %s" % (len(objs), path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
