# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""The detections timeline shows a NORAD id on hover: classify.norad_hint gives it for CRC-ok 130-byte frames from the first byte."""
import os
os.environ.setdefault("LORASCAN_KNOWN", os.path.join(os.path.dirname(os.path.abspath(__file__)), "known-sats-test.json"))   # a fixed list, not your own
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import classify  # noqa: E402


def frame130(b0, tag="Q50"):
    p = bytearray(130)
    p[0], p[1], p[2] = b0, 1, 0x82
    p[3:8] = bytes.fromhex("0cffff0000")
    p[13:16] = tag.encode()
    return bytes(p)


def det(p, ok=True):
    return dict(f_hz=436.35e6, sf=8, bw=62500, crc_ok=ok, payload_hex=p.hex(), t=1.0)


assert classify.norad_hint(det(frame130(0x4D))) == [101391], classify.norad_hint(det(frame130(0x4D)))
assert classify.norad_hint(det(frame130(0x4A))) == [101395]                 # PE2BZ table: 4A is 2026-257H
assert classify.norad_hint(det(frame130(0x4C))) == [101392]
assert classify.norad_hint(det(frame130(0x4D), ok=False)) == []             # CRC bad: no name from the payload
assert classify.norad_hint(det(frame130(0x70))) == []                       # first byte not in the list
assert classify.norad_hint(dict(f_hz=436.35e6, sf=8, bw=62500, crc_ok=True, payload_hex="00027ec03e" + "00" * 63)) == []
assert classify.norad_hint(dict(f_hz=1e6, sf=8, bw=62500, crc_ok=True, payload_hex="zz")) == []
print("norad hint OK")
