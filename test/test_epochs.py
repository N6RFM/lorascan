# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Dated element sets: archiving, pruning, the set nearest in time, tools/epochs.py, and passfit/assign using it."""
import io, json, os, sys, tempfile, time
from contextlib import redirect_stdout
from datetime import datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import elements_src as E
import epochs, passfit, assign

def utc(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=__import__("datetime").timezone.utc).timestamp()

omm = lambda n: dict(NORAD_CAT_ID=n, OBJECT_NAME="X%d" % n, EPOCH="2026-12-10T00:00:00.000000", MEAN_MOTION=15.0)
d = tempfile.mkdtemp()
arch = os.path.join(d, "elements-archive")
p1 = E.archive_objects(d, [omm(1)], now=utc("2026-12-11T21:05:00"))
E.archive_objects(d, [omm(2)], now=utc("2026-12-14T03:00:00"))
E.archive_objects(d, [omm(3)], now=utc("2026-12-15T14:00:00"))
assert os.path.basename(p1) == "20261211-210500Z.json.gz", p1
rows = E.list_archive(arch)
assert [round(t) for t, _ in rows] == [round(utc(x)) for x in ("2026-12-11T21:05:00", "2026-12-14T03:00:00", "2026-12-15T14:00:00")]
assert E.nearest_archive(arch, utc("2026-12-12T08:00:00"))[1].endswith("20261211-210500Z.json.gz")     # 11 h from the first, 43 h from the second
assert E.nearest_archive(arch, utc("2026-12-13T06:00:00"))[1].endswith("20261214-030000Z.json.gz")     # a set after the pass is as good as one before
assert E.nearest_archive(arch, utc("2026-01-01T00:00:00"))[1].endswith("20261211-210500Z.json.gz")     # before the first: the first
assert E.nearest_archive(os.path.join(d, "none"), 0) is None and E.list_archive(os.path.join(d, "none")) == []
# pruning keeps the newest
E.archive_objects(d, [omm(4)], now=utc("2026-12-16T00:00:00"), keep=2)
assert [os.path.basename(p)[:8] for _, p in E.list_archive(arch)] == ["20261215", "20261216"], E.list_archive(arch)
open(os.path.join(arch, "junk.txt"), "w").write("x")
assert len(E.list_archive(arch)) == 2                                                                  # other files are ignored
# unpacking
tmp = tempfile.mkdtemp()
pj = E.plain_json(E.list_archive(arch)[0][1], tmp)
assert pj.endswith(".json") and json.load(open(pj))[0]["NORAD_CAT_ID"] == 3 and E.plain_json(pj, tmp) == pj

# tools/epochs.py: add (JSON, stamped with --when), list
src = os.path.join(d, "active.json")
json.dump([omm(7), omm(8)], open(src, "w"))
arch2 = os.path.join(d, "mine")
buf = io.StringIO()
with redirect_stdout(buf):
    assert epochs.main(["add", src, "--when", "2026-12-11T21:05:00Z", "--dir", arch2]) == 0
    assert epochs.main(["list", "--dir", arch2]) == 0
assert "archived 2 objects" in buf.getvalue() and "2026-12-11 21:05:00 UTC" in buf.getvalue() and "1 archived set(s)" in buf.getvalue(), buf.getvalue()
# elements_for: nearest set to the middle of the pass, a plain file for the fit, a note saying which
t0, t1 = datetime(2026, 12, 15, 13, 0, 0), datetime(2026, 12, 15, 13, 10, 0)
path, note = epochs.elements_for("active.json", arch, t0, t1)
assert json.load(open(path))[0]["NORAD_CAT_ID"] == 3 and "2026-12-15 14:00 UTC" in note and "0.9 h" in note, (path, note)
assert epochs.elements_for("active.json", None, t0, t1) == ("active.json", "")
p3, n3 = epochs.elements_for("active.json", os.path.join(d, "none"), t0, t1)
assert p3 == "active.json" and "no archived elements" in n3

# passfit and assign fit each pass with its own set (the fit itself is replaced by a recorder)
def row(t, f, byte):
    return json.dumps(dict(t=t, f_hz=f * 1e6, payload_hex=(byte + "00" * 200)[:260], crc_ok=True))
det = os.path.join(d, "det.jsonl")
rows = []
for day, hh in (("2026-12-11", 22), ("2026-12-15", 14)):
    for b in ("3c", "3d"):
        for k in range(4):
            rows.append(row("%sT%02d:%02d:00.000Z" % (day, hh, 10 + k), 435.3 if b == "3c" else 435.5, b))
open(det, "w").write("\n".join(rows) + "\n")
d3 = tempfile.mkdtemp()
E.archive_objects(d3, [omm(1)], now=utc("2026-12-11T21:05:00"))
E.archive_objects(d3, [omm(3)], now=utc("2026-12-15T14:00:00"))
arch3 = os.path.join(d3, "elements-archive")
used = []
class R:
    stdout = "  1 2025-155V               64895  rms     10 Hz  carrier 435.3 MHz  el 1- 2\n  2 2025-155H               64883  rms     20 Hz  carrier 435.3 MHz  el 1- 2\n"
real = passfit.subprocess.run
def rec(cmd, **kw):
    used.append(cmd[cmd.index("--elements") + 1])
    return R
passfit.subprocess.run = rec
try:
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert passfit.main(["--byte", "3c", "--detections", det, "--elements-dir", arch3, "--lat", "40", "--lon", "-90"]) == 0
    assert len(used) == 2 and used[0] != used[1] and all(u.endswith(".json") for u in used), used
    assert json.load(open(used[0]))[0]["NORAD_CAT_ID"] == 1 and json.load(open(used[1]))[0]["NORAD_CAT_ID"] == 3   # the 11th pass gets the 11th set, the 15th the 15th
    assert buf.getvalue().count("elements of ") == 2, buf.getvalue()
    used.clear()
    with redirect_stdout(io.StringIO()):
        assert passfit.main(["--byte", "3c", "--detections", det, "--elements", "plain.json", "--lat", "40", "--lon", "-90"]) == 0
    assert used == ["plain.json", "plain.json"], used                                  # without --elements-dir nothing changes
    used.clear()
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert assign.main(["--bytes", "3c", "3d", "--norad", "64895", "64883", "--detections", det, "--elements-dir", arch3, "--lat", "40", "--lon", "-90"]) == 0
    assert len(used) == 4 and buf.getvalue().count("elements of ") == 2, (used, buf.getvalue())
finally:
    passfit.subprocess.run = real
print("epochs OK")
