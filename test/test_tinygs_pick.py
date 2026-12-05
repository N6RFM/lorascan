# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tinygs_list: a satellite listed once per band (KOSAR 1.5 433 / 868) is named after the band it was heard on."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import tinygs_list as TG                                       # noqa: E402

L1 = "1 67264U 25313S   26339.24984495  .00007392  00000-0  30652-3 0  9997"
L2 = "2 67264  97.3874  51.4091 0015483 125.0664 235.2028 15.24058800 51988"
TXT = "\n".join(["KOSAR 1.5 433", L1, L2, "KOSAR 1.5 868", L1, L2, "CSTP 4.3",
                 "1 64882U 25155G   26339.24984495  .00007392  00000-0  30652-3 0  9997",
                 "2 64882  97.3874  51.4091 0015483 125.0664 235.2028 15.24058800 51988"])
tg = TG.TinyGS(tempfile.mkdtemp(), get=lambda: TXT)
assert tg.load()
assert tg.names_by_norad[67264] == ["KOSAR 1.5 433", "KOSAR 1.5 868"]
assert tg.find(67264, f_hz=436.097e6)["name"] == "KOSAR 1.5 433"          # heard at 436 MHz: the 433 entry
assert tg.find(67264, f_hz=868.1e6)["name"] == "KOSAR 1.5 868"
assert tg.find(67264)["name"] == "KOSAR 1.5 868"                          # no frequency: as before (the last listed)
assert tg.find(67264, f_hz=2.4e9)["name"] == "KOSAR 1.5 868"              # no band tag matches: as before
assert tg.find(64882, f_hz=437.0e6)["name"] == "CSTP 4.3"                  # one entry: unchanged
assert TG.band_tags(436.097e6) and TG.band_tags(868e6) == ("868",) and TG.band_tags(1e6) == ()
print("tinygs_pick OK")
