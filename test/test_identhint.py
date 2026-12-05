# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import identhint

d = tempfile.mkdtemp()
json.dump([dict(grade="dbresolved", norad=64882, name="2025-155G", tinygs="CSTP-4.3", t0="2026-12-05T21:09:13.620", t1="2026-12-05T21:13:28.174",
                f_mhz=436.7193, rms=18, frames=[]),
           dict(grade="identified", norad=64884, name="2025-155J", tinygs="CSTP-4.4", t0="2026-12-04T11:05:36", t1="2026-12-04T11:08:10",
                f_mhz=436.7321, rms=10, frames=[])], open(os.path.join(d, "identify-last.json"), "w"))
t = time.mktime((2026, 12, 5, 21, 13, 28, 0, 0, 0)) - time.timezone      # UTC epoch for 21:13:28
row = dict(crc_ok=True, t=t, f_hz=436716739.0)
assert identhint.refine(d, "cstp-tlm", row) == "CSTP-4.3 (2025-155G)? (Doppler, cstp-tlm)", identhint.refine(d, "cstp-tlm", row)
assert identhint.refine(d, "CSTP-4.2 (2025-155H) (tag-Q32)", row) == "CSTP-4.2 (2025-155H) (tag-Q32)"        # frame names it: left alone
assert identhint.refine(d, "cstp-tlm", dict(row, crc_ok=False)) == "cstp-tlm"                                 # CRC bad: no
assert identhint.refine(d, "cstp-tlm", dict(row, f_hz=435.5e6)) == "cstp-tlm"                                 # other channel: no
assert identhint.refine(d, "cstp-tlm", dict(row, t=t + 3600)) == "cstp-tlm"                                   # other time: no
assert identhint.refine(d, "-", row).startswith("CSTP-4.3 (2025-155G)?")
t2 = time.mktime((2026, 12, 4, 11, 6, 0, 0, 0, 0)) - time.timezone
assert identhint.refine(d, "cstp-tlm", dict(row, t=t2, f_hz=436.7321e6)) == "CSTP-4.4 (2025-155J) (Doppler, cstp-tlm)"
assert identhint.refine(tempfile.mkdtemp(), "cstp-tlm", row) == "cstp-tlm"                                    # no Identify file
print("ok")
