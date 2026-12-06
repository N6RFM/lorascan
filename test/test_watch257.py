# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/watch257.py: finds CSTP 5 / 2026-257 names in the local copies, downloads nothing."""
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import watch257

d = tempfile.mkdtemp()
json.dump([dict(NORAD_CAT_ID=101391, OBJECT_NAME="OBJECT D", OBJECT_ID="2026-257D"),
           dict(NORAD_CAT_ID=101393, OBJECT_NAME="CSTP-5.2", OBJECT_ID="2026-257F"),
           dict(NORAD_CAT_ID=101394, OBJECT_NAME="2026-257G", OBJECT_ID="2026-257G"), dict(NORAD_CAT_ID=5, OBJECT_NAME="ISS", OBJECT_ID="1998-067A")], open(os.path.join(d, "active.json"), "w"))
tle = "CSTP 5.1\n1 101391U 26257D   26340.50000000  .00010000  00000-0  10000-3 0  9990\n2 101391  97.4600 100.0000 0011000 100.0000 260.0000 15.20000000    10\n"
open(os.path.join(d, "tinygs-supported.txt"), "w").write(tle + "OTHER SAT\n1 25544U 98067A   26340.50000000  .00010000  00000-0  10000-3 0  9990\n2 25544  51.6400 100.0000 0011000 100.0000 260.0000 15.50000000    10\n")
json.dump([dict(name="CSTP-5.3", norad_cat_id=0, norad_follow_id=101393, status="alive"), dict(name="ISS", norad_cat_id=25544)],
          open(os.path.join(d, "satnogs-db-satellites.json"), "w"))
buf = io.StringIO()
with redirect_stdout(buf):
    watch257.main(["--dir", d])
out = buf.getvalue()
assert "3 object(s) of launch 2026-257" in out and out.count("<- named") == 1, out
assert "TinyGS list: 1 match" in out and "SatNOGS DB: 1 match" in out and "CSTP-5.3" in out, out
e = tempfile.mkdtemp()
buf = io.StringIO()
with redirect_stdout(buf):
    watch257.main(["--dir", e])
assert "no copy here" in buf.getvalue() and "not found" in buf.getvalue(), buf.getvalue()
print("watch257 OK")
