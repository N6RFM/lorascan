# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/poweron.py: a real CSTP beacon gives its power-on moment, and beacons of two power-on times form two groups."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, os.path.join(HERE, ".."))
import poweron  # noqa: E402
import beaconfit  # noqa: E402

HEX = ("00027EC03EFC1FA65D6453040200531C" "00ABFF08D96A750055C904008D20C000" "02400700250029" "00A201016B469B46A146"
       "01515100080808000008" "00AE000000612A0000")
pb = bytes.fromhex(HEX)
assert len(pb) == 68, len(pb)
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "det.jsonl")
    with open(p, "w") as f:
        for k in range(4):
            f.write(json.dumps({"t": "2026-03-27T12:33:%02dZ" % (37 + k), "f_hz": 436174700 + k, "crc_ok": True, "payload_hex": HEX, "sf": 8, "bw": 62500}) + "\n")
    rows = beaconfit.load(p)
    assert rows, "beacon not read"
    on = rows[0][5]
    assert poweron.utc(on).startswith("2025-12-28 11:0"), poweron.utc(on)
    g = poweron.groups(rows)
    assert len(g) == 1 and len(g[0][1]) == 4
print("poweron ok")
