# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/beaconfit.py: beacons are grouped by boot time, each spacecraft is fitted per pass, the winner of its launch is kept."""
import io, json, os, subprocess, sys, tempfile
from contextlib import redirect_stdout
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import beaconfit
import classify

assert beaconfit.launch_of(beaconfit._epoch("2026-11-14T02:12:00Z")) == "2026-257"
assert beaconfit.launch_of(beaconfit._epoch("2025-07-25T09:43:00Z")) == "2025-155"
assert beaconfit.launch_of(beaconfit._epoch("2020-01-01T00:00:00Z")) is None
assert beaconfit.launch_of(None) is None
txt = "best 3 of 9 objects:\n  1 STARLINK-1   55602  rms    90 Hz  carrier 1 MHz  el 1- 2\n2026-257 family:\n   2 2026-257G  101394  rms     91 Hz  carrier 435.42 MHz  el 4- 46\n   3 2026-257H  101395  rms    159 Hz  carrier 435.42 MHz  el 5- 45\n"
rows = beaconfit.family_rows(txt)
assert [r[2] for r in rows] == [101394, 101395] and rows[0][3] == 91.0, rows
assert beaconfit.family_rows("nothing") == []
HEX = ["00027ec03e3b3de5146b8b0502003b050093ff09ca211d0096710100b52099001240070200000000000000150a0b0404030000000000000000700113028d206bff5a1064",
       "00027ec03e2a70e5146b8c0502006e050093ff09fc211d00c8710100b520990012400702000000000000010000110038000151510008080000110000b1000000bf2b0000",
       "00027ec03eaaa3e5146b8d050200a1050093ff092e221d00fa710100b5209b001240070200000000000000140a0b0404030000000000000000630113028b206bff5a1063"]
ups = [classify.decode_cstp(bytes.fromhex(h))["uptime_s"] for h in HEX]
tot = int.from_bytes(bytes.fromhex(HEX[0])[20:24], "little")
t0 = beaconfit._epoch("2026-11-14T02:13:00Z") + tot                       # received time that puts the power-on at the 2026-257 batch
log = []
for i, h in enumerate(HEX):
    t = t0 + 60 * i
    iso = datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    log.append(json.dumps(dict(t=iso, f_hz=436.55e6, crc_ok=True, payload_hex=h)))
log.append(json.dumps(dict(t="2026-12-01T00:00:00.000Z", f_hz=436.55e6, crc_ok=False, payload_hex=HEX[0])))   # bad CRC: ignored
d = tempfile.mkdtemp()
p = os.path.join(d, "det.jsonl")
open(p, "w").write("\n".join(log) + "\n")
fr = beaconfit.load(p)
assert len(fr) == 3, len(fr)
assert beaconfit.launch_of(fr[0][5]) == "2026-257", fr[0][5]
assert [len(x) for x in beaconfit.passes(fr, 20)] == [3]
assert [len(x) for x in beaconfit.passes(fr, 0.5)] == [1, 1, 1]
canned = "3 frames: []\nbest 3 of 9 objects:\n2026-257 family:\n   1 2026-257G  101394  rms     50 Hz  carrier 1 MHz  el 4- 46\n   2 2026-257H  101395  rms    150 Hz  carrier 1 MHz  el 5- 45\n"
real = subprocess.run
subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a, 0, canned, "")
beaconfit.epochs.elements_for = lambda *a, **k: ("x.json", "")
buf = io.StringIO()
try:
    with redirect_stdout(buf):
        assert beaconfit.main(["--detections", p, "--lat", "40", "--lon", "-90", "--min-frames", "3", "--min-group", "3"]) == 0
finally:
    subprocess.run = real
out = buf.getvalue()
assert "2026-257" in out and "101394 x1 (50 Hz, 3.0x)" in out, out
print("beaconfit OK")
