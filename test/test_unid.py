# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/unid.py: unnamed passes grouped by frequency."""
import contextlib
import io
import json
import os
os.environ.setdefault("LORASCAN_KNOWN", os.path.join(os.path.dirname(os.path.abspath(__file__)), "known-sats-test.json"))   # a fixed list, not your own
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import unid as U                                              # noqa: E402


def p(f, grade, frames=(), n=3, name="X", norad=1, rms=80.0):
    return dict(fmid=f * 1e6, grade=grade, n=n, sf=8, bw=62500, t0="2026-12-05T16:20:00",
                frames=[dict(t="t", payload_hex=h) for h in frames], rows=[dict(name=name, norad=norad, rms=rms, max_el=40.0)])


fits = {
    "a": p(436.5613, "ambiguous", ["00027ec03e" + "00" * 63] * 2, name="CSTP", norad=61747),
    "b": p(436.5586, "single", ["00027ec03e" + "00" * 63], name="CSTP", norad=61747),
    "c": p(437.0044, "nofit", ["ab" * 130]),
    "d": p(436.9, "identified", ["11"]),                         # named: not listed
    "e": p(400.3, "tianqi", ["22"]),                              # Tianqi: not listed
    "f": p(430.0, "ambiguous", ["33"]),                           # out of range
}
d = tempfile.mkdtemp()
json.dump(fits, open(os.path.join(d, "identify-fits.json"), "w"))
ps = U.passes(fits, 435, 438, 1)
assert [round(v["fmid"] / 1e6, 4) for v in ps] == [436.5586, 436.5613, 437.0044], ps
# a pass the last run named (the fit still says ambiguous: the database resolved it) is not listed
named = U.named_keys([dict(t0="2026-12-05T16:20:00", f_mhz=437.0044)])
ps2 = U.passes(fits, 435, 438, 1, named)
assert [round(v["fmid"] / 1e6, 4) for v in ps2] == [436.5586, 436.5613], ps2
gs = U.group(ps, 0.05)
assert [len(g) for g in gs] == [2, 1]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    U.main(["--dir", d, "--mhz", "435", "438"])
out = buf.getvalue()
assert "3 unnamed pass(es) in 2 frequency group(s)" in out and "00027ec03e" in out and "68 bytes x3" in out, out
assert "CSTP #61747 in 1 pass(es)" in out and "no fit (one detection)" in out and "400.3" not in out and "436.9000" not in out, out
with contextlib.redirect_stdout(io.StringIO()):
    U.main(["--dir", d, "--min-frames", "2"])
# Starlink candidates are left out of the lists unless asked for
fits["s"] = p(436.9, "ambiguous", ["00" * 5], name="STARLINK-1234", norad=9, rms=10.0)
fits["s"]["rows"].append(dict(name="REAL-SAT", norad=7, rms=90.0, max_el=30.0))
json.dump(fits, open(os.path.join(d, "identify-fits.json"), "w"))
b1, b2 = io.StringIO(), io.StringIO()
with contextlib.redirect_stdout(b1):
    U.main(["--dir", d])
with contextlib.redirect_stdout(b2):
    U.main(["--dir", d, "--starlink"])
assert "STARLINK" not in b1.getvalue() and "REAL-SAT #7" in b1.getvalue() and "STARLINK-1234" in b2.getvalue()
# a pass whose frames start with a known first byte shows what the list says
fits["v"] = p(436.2261, "ambiguous", ["4302810c" + "00" * 126, "4305820c" + "00" * 126], name="OTHER", norad=64091)
json.dump(fits, open(os.path.join(d, "identify-fits.json"), "w"))
b3 = io.StringIO()
with contextlib.redirect_stdout(b3):
    U.main(["--dir", d, "--mhz", "436.2", "436.3"])
assert "known list: VM-3.1 (2025-313AE)" in b3.getvalue(), b3.getvalue()
print("unid OK")
