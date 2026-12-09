# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Tianqi satellite naming: frame layout check, candidate narrowing across passes, label forms."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tianqi_id as T   # noqa: E402
import classify         # noqa: E402


def frame(hexs):
    return bytes.fromhex(hexs.ljust(200, "0"))


# real frames: TIANQI-18 twice, then one orbit later
F18a = frame("ebfa2810c9ec341230")
F18b = frame("ebfb2810ca061a123000")
# CRC-ok frames from before the LDRO decoder: random-looking, must be rejected
BAD1 = bytes.fromhex("ebeb3a2018d8ff4a03852449e2d3af5fbe7e63d7ae4dcadab469d2f6a051a356ed923c79f3d72255ab57cd")
BAD2 = bytes.fromhex("ebfcf96c18d8e6b56eb10459a0dbaf5fae3c6bd7ae5d88d2b469c2b4a851a346af9a3c79e3d52a55ab478f")

assert T.parse(F18a)["sid"] == 18 and T.parse(F18b)["clock"] == 0xCA061A
assert T.parse(BAD1) is None and T.parse(BAD2) is None
assert T.parse(b"\xeb") is None and T.parse(frame("ebfa2810c9ec341230") + b"\x01") is None


class Fake(T.Tianqi):
    """Elevation stubbed: above[t] is the set of TIANQI numbers up at time t."""
    def __init__(self, table):
        super().__init__()
        self.table = table

    def above(self, t):
        return self.table.get(round(t))


t = Fake({1000: {18, 20}, 1015: {18, 20}, 8000: {18, 33}})
assert t.label(F18a, 1000.0) == "TIANQI-18|20?"           # one pass: still two candidates
t.label(F18a, 1000.0)                                      # same frame again: no double count
assert t.state[18]["frames"] == 1
assert t.label(F18b, 1015.0) == "TIANQI-18|20?"
assert t.label(F18b, 8000.0) == "TIANQI-18"                # second pass narrows to one: confirmed
assert t.candidates(18) == [18] and t.summary()[0]["passes"] == 2
assert t.label(BAD1, 9000.0).startswith("Tianqi? odd layout") and t.suspect == 1
# a frame with nothing above the horizon does not wipe what was learnt
t2 = Fake({1000: {18}, 2000: {99}})
t2.label(F18a, 1000.0)
assert t2.label(F18b, 2000.0) in ("TIANQI-18?", "TIANQI-18") and t2.state[18]["conflict"] == 1
# without elements the label still works
assert T.Tianqi().label(F18a, 5.0) == "Tianqi byte 7=18 (unnamed)"
# the live table and the report use it
classify._tianqi = t
lab = classify.quick_label(dict(f_hz=400.2718e6, sf=10, bw=125000, crc_ok=True, payload_bytes=F18b, t=8000.0))
assert lab == "TIANQI-18", lab
assert any("byte 7 = 18" in l and "confirmed" in l for l in t.report_lines())
print("tianqi OK")

# seeding from a log that holds no Tianqi frames leaves the tracker empty (no false "layout check failed" warning in the report)
_T = T.Tianqi()
_T.seed([dict(t="2026-12-09T03:43:46.696Z", crc_ok=True, sf=8, f_hz=436.3596e6, payload_hex="4d00810cffff0000510039000e513530" + "00" * 114)])
assert _T.suspect == 0 and not _T.report_lines(), (_T.suspect, _T.report_lines())
print("Tianqi seed ignores other channels OK")
