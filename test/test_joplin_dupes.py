# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/joplin_dupes.py: notes about the same satellite under different names are grouped and merged."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import joplin_dupes as jd                            # noqa: E402

titles = ["2025-313AF", "2025-313AF Vladivostok-2 (67277) = SURVE-251228-K4KDR = Surve-251228C-K4KDR, 436.08",
          "NORAD 67267", "2025-313V (67267) = Surve-251230-K4KDR, 436.995", "COSMOS 2606", "COSMOS-2606 LoRa 430.91 MHz",
          "CSTP-2.1", "CSTP x.02", "SM-3.1", "VM-3.1", "Polytech_Universe-3", "Unrelated note"]
notes = [{"id": "%032x" % i, "title": t, "body": "x" * (10 + i)} for i, t in enumerate(titles)]
gs = jd.groups(notes)
got = sorted(sorted(n["title"][:12] for n in lst) for _, lst in gs)
assert len(gs) == 3, got
for _, lst in gs:
    assert len(lst) == 2 and len(lst[0]["body"]) >= len(lst[1]["body"])
assert not any("VM-3.1" in n["title"] or "SM-3.1" in n["title"] for _, l in gs for n in l)
ids = jd.identities()
assert jd.given_title(67277, ids) == "Vladivostok-2" and jd.given_title(67267, ids) == "2025-313V" and jd.given_title(67680, ids) == "COSMOS 2606"
rt = jd.retitle([{"id": "1", "title": "2025-313AF Vladivostok-2 (67277)"}, {"id": "2", "title": "2025-313V (67267)"}, {"id": "3", "title": "SM-3.1"}], ids)
assert [(n["id"], t) for n, t in rt] == [("1", "Vladivostok-2"), ("2", "2025-313V")], rt
assert jd.ids_line(67277, ids) == "NORAD 67277, 2025-313AF"
assert jd.with_ids("text", 67277, ids).startswith("NORAD 67277, 2025-313AF\n\ntext")
assert jd.with_ids("see 67277", 67277, ids) == "see 67277" and jd.with_ids("2025-313af x", 67277, ids) == "2025-313af x"
print("joplin_dupes ok")

# carve: sections move out by heading words
_b = "NORAD 1\n\ntop\n\n## beacon data\nb\n\n---\n\n## Merged from: X\nf\n"
_t, _r = jd.carve(_b, ["beacon data"])
assert "## beacon data" in _t and "Merged from" not in _t and "Merged from: X" in _r and "top" in _r
print("joplin_dupes carve ok")
_n = [{"id": "1", "title": "SM-3.1 (435.84 frames)", "body": "a"}, {"id": "2", "title": "SM-3.1 (436.175 beacon)", "body": "b"}]
assert jd.groups(_n) == []
print("joplin_dupes transmitter notes ok")
