# lorascan: wideband LoRa satellite scanner. Copyright (c) N6RFM and contributors. MIT licence.
# Author: N6RFM (https://github.com/N6RFM), with Claude (Anthropic). See AUTHORS.md.
"""The names the Joplin notes tool uses match the identification table in docs/example-results.md."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import satnotes  # noqa: E402

docs = open(os.path.join(HERE, "..", "docs", "example-results.md")).read()
rows = {}
for line in docs.splitlines():
    m = re.match(r"\|\s*(20\d\d-\d+)\s*\|\s*(\w+)\s*\|\s*(\d+)\s*\|\s*[^|`]*`([0-9a-f]{2})`[^|]*\|\s*([^|]*?)\s*\|", line)
    if m:
        rows[m.group(4)] = (m.group(1) + m.group(2), int(m.group(3)), re.sub(r"\s*\((?:[a-z]|KAIS)\)", "", m.group(5)).replace(" (KAIS)", "").replace(" (KeepTrack: Grifon-3)", "").strip())
checked = 0
for first, (desig, norad, name, _) in satnotes.SATS.items():
    if first not in rows:
        continue
    d, n, docname = rows[first]
    assert (d, n) == (desig, norad), (first, d, n, desig, norad)
    assert (name or "-") == docname, (first, name, docname)
    checked += 1
assert checked >= 15, checked
assert satnotes.note_title(67275, "SM-3.1", "frames") == "SM-3.1 (435.84 frames)"
assert satnotes.note_title(67275, "SM-3.1", "beacon") == "SM-3.1 (436.175 beacon)"
assert satnotes.note_title(67276, "VM-3.1", "beacon") == "VM-3.1 beacon"
assert satnotes.note_title(67282, None, "frames") == "67282"
print("satnotes names ok (%d rows agree with docs)" % checked)
