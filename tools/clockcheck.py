#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Reality check for decoded CSTP frames: the satellite's own clock versus the time we received the frame.
Real frames come out within a few seconds, a steady number per satellite (some satellites have clocks that are
hours off, but steadily so). Noise gives random values.

    python3 tools/clockcheck.py [detections.jsonl]
"""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import classify  # noqa: E402

path = sys.argv[1] if len(sys.argv) > 1 else "detections.jsonl"
rows = [r for r in classify.load_log(path) if r.get("crc_ok") and r.get("payload_hex")]
print("rx UTC       MHz       sat clock minus receive time (s)   frame#  uptime(d)")
for r in rows[-25:]:
    d = classify.decode_cstp(bytes.fromhex(r["payload_hex"]))
    if not d or d.get("layout_differs") or not d["clock_ok"]:
        continue
    rx = datetime.strptime(r["t"], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()
    print(f"{r['t'][11:22]}  {r['f_hz']/1e6:.4f}   {d['unix']-rx:+8.0f}                      {d['frame']:>6}  {d['uptime_s']/86400:.2f}")
