# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""identify.boot_check: names that sit on two satellites, and names carried to passes with no name of their own."""
import os
import struct
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import beacons
import identify

BASE = bytes.fromhex("00027ec03e3b3de5146b8b0502003b050093ff09ca211d0096710100b52099001240070200000000000000150a0b0404030000000000000000700113028d206bff5a1064")


def frame(unix_t, boot, n, resets=2):
    p = bytearray(BASE)
    struct.pack_into("<I", p, 6, int(unix_t))              # sat clock
    struct.pack_into("<H", p, 10, n)                        # frame number
    struct.pack_into("<I", p, 24, int(unix_t - boot))       # uptime
    return p.hex()


def pass_(t0, boot, n0, mhz, name=None, grade="single", k=3):
    fr = [dict(t=datetime.fromtimestamp(t0 + 50 * j, timezone.utc).isoformat(), hex=frame(t0 + 50 * j, boot, n0 + j)) for j in range(k)]
    r = dict(n=k, sf=8, bw=62500, fmid=mhz * 1e6, grade=grade, frames=fr, t0=datetime.fromtimestamp(t0, timezone.utc),
             t1=datetime.fromtimestamp(t0 + 50 * k, timezone.utc), rows=[], best=None)
    if name:
        r["rows"] = [dict(name=name, norad=hash(name) % 90000, tg=dict(listed=True, name=name), A=0.0, rms=5.0)]
        r["best"] = 0
    return r


D = 86400.0
T = 1.7965e9
boot_a, boot_b = T - 5 * D, T - 5 * D + 42                  # two satellites booted 42 s apart
res = [pass_(T, boot_a, 1344, 437.16, "CSTP-4.3", "identified"),        # named 4.3, frames 1344..
       pass_(T - D, boot_b, 1558, 437.16, "CSTP-4.3", "identified"),    # earlier, but a HIGHER frame number: a different satellite
       pass_(T + D, boot_a, 1400, 437.16),                              # unnamed pass of the first satellite
       pass_(T, T - 3 * D, 100, 436.90, "2026-257F", "probable")]
lines = identify.boot_check(res)
text = "\n".join(lines)
assert lines and lines[0].startswith("BOOT-TIME CHECK"), text
assert "CSTP-4.3 is named on 2 different satellites at 437.16 MHz" in text, text
assert "has the boot time of a pass named" in text and "probably the same satellite" in text, text
assert identify.boot_check([pass_(T, boot_a, 1, 437.16, "X", "identified")]) == []                  # nothing to compare
# frames in another layout (Polytech Universe-3: vbus out of range) have no uptime to trust: they must not make tracks
def junk(t0, n0):
    r = pass_(t0, T - 3 * D, n0, 436.54, "Polytech_Universe-3", "identified")
    for f in r["frames"]:
        p = bytearray(bytes.fromhex(f["hex"]))
        struct.pack_into("<H", p, 28, 0)                    # vbus 0 mV: layout differs
        f["hex"] = p.hex()
    return r
assert beacons.frames_from_results([junk(T, 10)]) == []
assert identify.boot_check([junk(T, 10), junk(T + D, 99)]) == []
print("boot check OK")
