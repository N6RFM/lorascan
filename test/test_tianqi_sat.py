# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/tianqi_sat.py on a synthetic log: a stand-in TIANQI-37 (an ISS-like orbit) heard on two passes."""
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    from skyfield.api import EarthSatellite, load, wgs84
except ImportError:
    print("tianqi_sat skipped (no skyfield)")
    sys.exit(0)

tle1 = "1 25544U 98067A   24340.50000000  .00016717  00000-0  10270-3 0  9993"
tle2 = "2 25544  51.6400 247.4627 0006703 130.5360 325.0288 15.50000000    10"
d = tempfile.mkdtemp()
open(os.path.join(d, "el.txt"), "w").write("TIANQI-37\n" + tle1 + "\n" + tle2 + "\n")
ts = load.timescale()
sat = EarthSatellite(tle1, tle2, "TIANQI-37", ts)
obs = wgs84.latlon(32.94, -97.13, 210)
times, ev = sat.find_events(obs, ts.utc(2024, 12, 5), ts.utc(2024, 12, 8), altitude_degrees=20)
rises = [t for t, e in zip(times, ev) if e == 1][:2]
rows = []
for t in rises:
    base = t.utc_datetime() + timedelta(seconds=60)
    for j in range(3):
        tt = base + timedelta(seconds=15 * j)
        clk = 0xCA7A11 + 15 * j
        pb = bytes([0xEB, 0xF2, 0xE8, 0x10]) + clk.to_bytes(3, "big") + bytes([40, 0x40]) + bytes(91)
        rows.append(dict(t=tt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z", f_hz=400.268e6, sf=10, bw=125000, snr=-11.5,
                         crc_ok=True, payload_hex=pb.hex()))
open(os.path.join(d, "det.jsonl"), "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
out = subprocess.run([sys.executable, os.path.join(HERE, "tools", "tianqi_sat.py"), "37", "38", "--detections",
                      os.path.join(d, "det.jsonl"), "--elements", os.path.join(d, "el.txt"), "--lat", "32.94",
                      "--lon", "-97.13", "--alt", "210"], capture_output=True, text=True)
assert out.returncode == 0, out.stderr
assert "TIANQI-37  (NORAD 25544): byte 7 = 40 (0x28), 6 CRC-ok frames, 2 pass(es)" in out.stdout, out.stdout
assert out.stdout.count("ebf2e810ca7a") == 3 + 3 and "TIANQI-38: not named beyond doubt." in out.stdout
full = [l.strip() for l in out.stdout.splitlines() if l.startswith("    eb")]
assert len(full) == 6 and all(len(l) == 200 for l in full), full[:1]        # the whole frame, all 100 bytes
csv = subprocess.run([sys.executable, os.path.join(HERE, "tools", "tianqi_sat.py"), "37", "--detections", os.path.join(d, "det.jsonl"),
                      "--elements", os.path.join(d, "el.txt"), "--lat", "32.94", "--lon", "-97.13", "--csv"],
                     capture_output=True, text=True).stdout.splitlines()
assert len(csv) == 6 and csv[0].startswith("TIANQI-37,20") and csv[0].endswith(full[0]) and csv[0].count(",") == 4, csv[0]
b7 = subprocess.run([sys.executable, os.path.join(HERE, "tools", "tianqi_sat.py"), "--byte7", "40", "29", "--detections",
                     os.path.join(d, "det.jsonl"), "--elements", os.path.join(d, "el.txt"), "--lat", "32.94", "--lon", "-97.13"],
                    capture_output=True, text=True)
assert b7.returncode == 0, b7.stderr
assert "byte 7 = 40 (0x28): 6 CRC-ok frames; TIANQI-37" in b7.stdout and "TQ-37:" in b7.stdout, b7.stdout
assert "byte 7 = 29: no CRC-ok frames" in b7.stdout
print("tianqi_sat OK")
