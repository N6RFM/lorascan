# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
import json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools")); sys.path.insert(0, os.path.join(HERE, ".."))
import sunlit
from skyfield.api import load
from retune_scheduler import load_elements
from datetime import datetime, timezone

def test_sun_vector_and_shadow():
    s = sunlit.sun_vector(2451545.0 + 79.0)         # about the March equinox: Sun near +x, z near 0
    assert abs(s[0]) > 0.95 and abs(s[2]) < 0.1
    ts = load.timescale()
    sats = load_elements(os.path.join(HERE, "cat.tle"), ts)
    sat = next(iter(sats.values()))
    t0 = datetime(2026, 3, 20, 0, 0, tzinfo=timezone.utc)
    times = [t0.replace(hour=h, minute=m) for h in range(0, 3) for m in (0, 30)]
    lit = sunlit.sunlit(sat, ts, times)
    assert lit.dtype == bool and len(lit) == 6

def test_read_passes_and_frames():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "p.txt")
        open(p, "w").write("target x\n\n2026-12-04 23:58:00 .. 00:09:00 UTC  max el  66 deg\n    a vs b   1656 Hz\n")
        (a, b, el), = sunlit.read_passes(p)
        assert el == 66 and (b - a).total_seconds() == 660
        q = os.path.join(d, "d.jsonl")
        open(q, "w").write(json.dumps(dict(t="2026-12-05T00:01:00Z", crc_ok=True, payload_hex="49" + "0" * 258)) + "\n")
        assert len(sunlit.read_frames(q, "49")) == 1 and not sunlit.read_frames(q, "48")

if __name__ == "__main__":
    test_sun_vector_and_shadow(); test_read_passes_and_frames(); print("ok")
