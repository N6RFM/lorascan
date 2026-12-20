# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/export_tle.py: a TLE file for Gpredict from the shared CelesTrak list, Alpha-5 for numbers above 99999."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
from sgp4 import exporter
from sgp4.api import Satrec
import export_tle as E

L1 = "1 25544U 98067A   26354.88612269 -.00002218  00000-0 -31515-4 0  9992"
L2 = "2 25544  51.6461 221.2784 0001413  89.1723 280.4612 15.49507896236008"


def rec(norad, oid, name):
    f = exporter.export_omm(Satrec.twoline2rv(L1, L2), name)
    f["NORAD_CAT_ID"] = norad
    f["OBJECT_ID"] = oid
    return f


d = tempfile.mkdtemp()
os.environ["SATELEMENTS_DIR"] = d
objs = [rec(101394, "2026-257G", "2026-257G"), rec(101395, "2026-257H", "2026-257H"),
        rec(64884, "2025-155J", "2025-155J"), rec(67275, "2025-313AD", "2025-313AD"),
        rec(61747, "2024-199N", "POLYTECH UNIVERSE-4"), rec(5, "2026-2570", "NOT A LETTER")]
json.dump(objs, open(os.path.join(d, "celestrak-active.json"), "w"))

assert E.main([]) == 0                                    # default: 2026-257 and 2025-155
lines = open(os.path.join(d, "gpredict.tle")).read().splitlines()
assert len(lines) == 9, lines                             # three objects, three lines each
assert [lines[i] for i in (0, 3, 6)] == ["2025-155J", "2026-257G", "2026-257H"]
assert lines[4].startswith("1 A1394U") and lines[5].startswith("2 A1394 ")   # 101394 in Alpha-5
assert lines[1].startswith("1 64884U")                    # a five-digit number stays as it is
assert all(len(l) == 69 for i, l in enumerate(lines) if i % 3)
for i in (1, 4, 7):                                       # the lines read back as satellites
    s = Satrec.twoline2rv(lines[i], lines[i + 1])
    assert s.error == 0
print("export_tle: default launches, Alpha-5, line lengths OK")

out = os.path.join(d, "two.tle")
assert E.main(["--launch", "2025-313", "--norad", "61747", "--out", out]) == 0
assert [l for i, l in enumerate(open(out).read().splitlines()) if i % 3 == 0] == ["POLYTECH UNIVERSE-4", "2025-313AD"] \
    or [l for i, l in enumerate(open(out).read().splitlines()) if i % 3 == 0] == ["2025-313AD", "POLYTECH UNIVERSE-4"]
print("export_tle: --launch and --norad OK")

before = open(os.path.join(d, "gpredict.tle")).read()      # nothing found: the old file stays
assert E.main(["--launch", "2031-999"]) == 1 and open(os.path.join(d, "gpredict.tle")).read() == before
os.remove(os.path.join(d, "celestrak-active.json"))
assert E.main([]) == 1 and open(os.path.join(d, "gpredict.tle")).read() == before
print("export_tle: nothing found leaves the file alone OK")
