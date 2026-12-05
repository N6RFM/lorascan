# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""identify.py --reuse: a pass fitted earlier is not fitted again; --refit fits everything."""
import json
import os
import subprocess
import sys
import tempfile
from datetime import timedelta

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    from skyfield.api import EarthSatellite, load, wgs84
except ImportError:
    print("identify_reuse skipped (no skyfield)")
    sys.exit(0)

tle1 = "1 25544U 98067A   24340.50000000  .00016717  00000-0  10270-3 0  9993"
tle2 = "2 25544  51.6400 247.4627 0006703 130.5360 325.0288 15.50000000    10"
d = tempfile.mkdtemp()
open(os.path.join(d, "el.txt"), "w").write("ISS-LIKE\n" + tle1 + "\n" + tle2 + "\n")
ts = load.timescale()
sat = EarthSatellite(tle1, tle2, "ISS-LIKE", ts)
obs = wgs84.latlon(32.94, -97.13, 210)
times, ev = sat.find_events(obs, ts.utc(2024, 12, 5), ts.utc(2024, 12, 8), altitude_degrees=20)
rises = [t for t, e in zip(times, ev) if e == 1][:2]


def write(n_passes):
    rows = []
    for t in rises[:n_passes]:
        for j in range(5):
            tt = t.utc_datetime() + timedelta(seconds=60 + 20 * j)
            rows.append(dict(t=tt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z", f_hz=437.1e6, sf=9, bw=125000, snr=-9.0,
                             crc_ok=False, payload_hex=""))
    open(os.path.join(d, "det.jsonl"), "w").write("\n".join(json.dumps(r) for r in rows) + "\n")


def run(*extra):
    r = subprocess.run([sys.executable, os.path.join(HERE, "identify.py"), "--detections", os.path.join(d, "det.jsonl"),
                        "--elements", os.path.join(d, "el.txt"), "--lat", "32.94", "--lon", "-97.13", "--alt", "210",
                        "--no-satnogs", "--no-tinygs", "--reuse", os.path.join(d, "fits.json"), *extra],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


write(1)
o1 = run()
assert "not fitted again" not in o1 and os.path.exists(os.path.join(d, "fits.json"))
write(2)                                                  # a second pass arrives; the first is unchanged
o2 = run()
assert o2.count("fitted in an earlier run, not fitted again") == 1 and "1 of 2 groups were fitted in an earlier run" in o2, o2
o3 = run()
assert o3.count("fitted in an earlier run, not fitted again") == 2
o4 = run("--refit")
assert "not fitted again" not in o4
cache = json.load(open(os.path.join(d, "fits.json")))
assert len(cache) == 2
print("identify_reuse OK")
