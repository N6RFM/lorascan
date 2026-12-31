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
print("joplin_dupes ok")
