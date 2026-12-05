# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/firstbyte: first byte of the frames of one length, per named satellite."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import firstbyte as F  # noqa: E402

H = "46" + "00" * 129
last = [dict(norad=1, name="A", f_mhz=436.8, frames=[dict(hex=H), dict(hex=H), dict(hex="46" + "00" * 67)]),
        dict(norad=2, name="B", f_mhz=436.1, frames=[dict(hex="4d" + "00" * 129)]),
        dict(norad=3, name="C", f_mhz=436.2, frames=[dict(hex=H), dict(hex="4e" + "00" * 129)])]
by = F.collect(last, 130)
assert sorted(by) == ["46", "4d", "4e"] and by["46"][(1, "A", 436.8)] == 2 and len(by["46"]) == 2
assert F.collect(last, 68)["46"][(1, "A", 436.8)] == 1 and F.collect([], 130) == {}
print("firstbyte OK")
