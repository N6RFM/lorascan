# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""fit_group.py --byte / --len: frames of another transmitter inside the same frequency window are left out of a fit."""
import io, json, os, sys, tempfile
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, ".."))
import fit_group, identify

class Sat:
    name = "SAT"
orig_load, orig_fit = fit_group.load_elements, identify.fit_candidate
fit_group.load_elements = lambda path, ts: {1: Sat()}
identify.fit_candidate = lambda sat, obs, ts, tt, f, dt=0.0: dict(rms=10.0, A=436.08e6, min_el=10.0, max_el=40.0)
d = tempfile.mkdtemp()
det = os.path.join(d, "det.jsonl")
json.dump([dict(NORAD_CAT_ID=1, OBJECT_ID="2024-199X")], open(os.path.join(d, "el.json"), "w"))
t = datetime(2026, 12, 16, 15, 25, 0, tzinfo=timezone.utc)
with open(det, "w") as f:
    for k in range(5):                               # the wanted track: first byte 36, 130 bytes
        f.write(json.dumps(dict(t=(t + timedelta(seconds=60 * k)).strftime("%Y-%m-%dT%H:%M:%S.000Z"), f_hz=436.09e6 - 4000 * k, crc_ok=True, payload_hex="36" + "00" * 129)) + "\n")
    for k in range(3):                               # a beacon in the same window: 68 bytes, another first byte
        f.write(json.dumps(dict(t=(t + timedelta(seconds=70 + 50 * k)).strftime("%Y-%m-%dT%H:%M:%S.000Z"), f_hz=436.082e6 - 3000 * k, crc_ok=True, payload_hex="00" + "11" * 67)) + "\n")
base = ["--detections", det, "--elements", os.path.join(d, "el.json"), "--lat", "40", "--lon", "-90", "--mhz", "436.06", "436.10", "--utc", "15:24:00", "15:33:00", "--min-frames", "3"]
def run(extra):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = fit_group.main(base + extra)
    return rc, buf.getvalue()
try:
    rc, out = run([])
    assert rc == 0 and out.startswith("8 frames:"), out                          # unchanged default: everything in the window
    rc, out = run(["--byte", "36"])
    assert out.startswith("5 frames:"), out
    rc, out = run(["--byte", "36", "--len", "130"])
    assert out.startswith("5 frames:"), out
    rc, out = run(["--len", "68"])
    assert out.startswith("3 frames:"), out
    rc, out = run(["--byte", "ab"])
    assert rc == 1 and "need at least" in out, out
finally:
    fit_group.load_elements, identify.fit_candidate = orig_load, orig_fit
print("fit_group filter OK")
