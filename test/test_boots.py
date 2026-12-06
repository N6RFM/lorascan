# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/boots.py: frames of one satellite share a boot time (time received minus uptime)."""
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import boots
import classify

HEX = ["00027ec03e3b3de5146b8b0502003b050093ff09ca211d0096710100b52099001240070200000000000000150a0b0404030000000000000000700113028d206bff5a1064",
       "00027ec03e2a70e5146b8c0502006e050093ff09fc211d00c8710100b520990012400702000000000000010000110038000151510008080000110000b1000000bf2b0000",
       "00027ec03eaaa3e5146b8d050200a1050093ff092e221d00fa710100b5209b001240070200000000000000140a0b0404030000000000000000630113028b206bff5a1063"]
ups = [classify.decode_cstp(bytes.fromhex(h))["uptime_s"] for h in HEX]
assert ups == [94614, 94664, 94714], ups
t0 = 1796531519.0                                          # a boot time; the frames arrive 50 s apart
rows = []
for i, h in enumerate(HEX):
    rows.append(dict(t=t0 + ups[i], f_hz=436.8959e6, crc_ok=True, payload_hex=h))
rows.append(dict(t=t0 + 9e4 + 94000, f_hz=437.887e6, crc_ok=True, payload_hex=HEX[0]))          # same uptime, a day later: another satellite
rows.append(dict(t=t0 + 5 * 86400 + ups[1], f_hz=436.90e6, crc_ok=True, payload_hex=HEX[1]))      # the same uptime five days later: a different boot time, so another group
from datetime import datetime, timezone
rows[1]["t"] = datetime.fromtimestamp(rows[1]["t"], timezone.utc).isoformat().replace("+00:00", "Z")      # the log also has ISO times
p = os.path.join(tempfile.mkdtemp(), "d.jsonl")
open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
assert len(boots.frames(p)) == 5
gs = boots.group(boots.frames(p), 90.0)
assert sorted(len(g) for g in gs) == [1, 1, 3], [len(g) for g in gs]
buf = io.StringIO()
with redirect_stdout(buf):
    boots.main([p, "--min-frames", "3"])
assert "1 boot-time group" in buf.getvalue() and "436.8959" in buf.getvalue(), buf.getvalue()
nm = boots.named_passes(os.path.join(tempfile.mkdtemp(), "none.json"))
assert nm == []
g = boots.group(boots.frames(p), 90.0)
g3 = max(g, key=len)
named = [(t0 + ups[0] - 10, t0 + ups[2] + 10, 436.90, "2026-257F", "probable")]
assert boots.label(g3, named) == "2026-257F (probable) x3", boots.label(g3, named)
assert boots.label(g3, [(0, 1, 436.90, "X", "identified")]) == ""
# two satellites booted 40 s apart, five days old: the frame number going backwards keeps them apart; growing numbers allow the wander
AGE = 5 * 86400.0
a = [(1e9 + AGE + 10 * i, 436.9, AGE + 10 * i, 2, 100 + i) for i in range(4)]                  # boot 1e9
b_back = [(1e9 + AGE + 600, 436.9, AGE + 600 - 40.0, 2, 90)]                                    # boot 1e9+40, frame# lower than the track's last
b_fwd = [(1e9 + AGE + 600, 436.9, AGE + 600 - 40.0, 2, 150)]                                    # boot 1e9+40, frame# higher
assert len(boots.group(a + b_back, 90.0)) == 2
assert len(boots.group(a + b_fwd, 90.0)) == 1
b_same = [(1e9 + AGE + 600, 436.9, AGE + 600 - 6.0, 2, 90)]                                     # boot 6 s apart, lower frame#: one satellite
assert len(boots.group(a + b_same, 90.0)) == 1
young = [(1e9 + 1000.0, 436.9, 1000.0, 2, 5), (1e9 + 1060.0, 436.9, 1060.0 - 40.0, 2, 6)]         # 40 s apart at an age of 17 minutes: two
assert len(boots.group(young, 90.0)) == 2
c1 = [(1000.0, 437.57, 500.0, 2, 100)]
c2 = [(1010.0, 437.88, 510.0, 2, 101)]                    # same boot, later frame number, but 300 kHz away: another satellite
assert len(boots.group(c1 + c2, 90.0)) == 2 and len(boots.group(c1 + c2, 90.0, mhz_tol=1.0)) == 1
print("boots OK")
