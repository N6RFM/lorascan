# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/separate.py: which coming passes tell a target from its rivals (synthetic satellites, no network)."""
import io, json, os, re, sys, tempfile
from contextlib import redirect_stdout
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import separate

def omm(n, ma, raan=100.0):
    return dict(OBJECT_NAME="S%d" % n, OBJECT_ID="2026-001A", EPOCH="2026-12-16T00:00:00.000000", MEAN_MOTION=15.2, ECCENTRICITY=0.0005,
                INCLINATION=97.5, RA_OF_ASC_NODE=raan, ARG_OF_PERICENTER=20.0, MEAN_ANOMALY=ma, EPHEMERIS_TYPE=0,
                CLASSIFICATION_TYPE="U", NORAD_CAT_ID=n, ELEMENT_SET_NO=999, REV_AT_EPOCH=100, BSTAR=0.0001,
                MEAN_MOTION_DOT=0.0001, MEAN_MOTION_DDOT=0)

d = tempfile.mkdtemp()
p = os.path.join(d, "el.json")
json.dump([omm(1, 30.0), omm(2, 30.2), omm(3, 33.0)], open(p, "w"))        # 2 is 0.2 deg (about 25 km) behind 1, 3 is 3 deg (about 370 km)
base = ["--elements", p, "--lat", "40.0", "--lon", "-90.0", "--alt", "200", "--mhz", "435.5", "--from", "2026-12-16T01:00:00Z",
        "--hours", "36", "--min-el", "10", "--all"]

def run(args):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = separate.main(args)
    return rc, buf.getvalue()

rc, out = run(["--norad", "1", "2", "3"] + base)
assert rc == 0 and "target 1 S1" in out, out
assert len(re.findall(r"max el", out)) >= 2, out                          # several passes in 36 h
close = [float(x) for x in re.findall(r"1 S1 vs 2 S2 +([0-9.]+) Hz", out)]
far = [float(x) for x in re.findall(r"1 S1 vs 3 S3 +([0-9.]+) Hz", out)]
assert close and far and max(far) > max(close) * 3, (close, far)           # the nearer rival is the harder one to tell apart
assert "elements" in out and "old at the pass" in out, out                # elements are over 12 h old on the second day
# --need above every separation leaves every pass out and says so
rc, out = run(["--norad", "1", "2"] + [x for x in base if x != "--all"] + ["--need", "100000"])
assert rc == 0 and "no pass in the window separates" in out, out
# --all-pairs lists the pair of rivals too
rc, out = run(["--norad", "1", "2", "3", "--all-pairs"] + base)
assert "2 S2 vs 3 S3" in out, out
# a missing object stops
rc, out = run(["--norad", "1", "99"] + base)
assert rc == 1 and "not in" in out, out
# separation(): two identical curves give 0, a constant offset is taken out, a rival below the horizon is None
import numpy as np
a = np.linspace(-1000, 1000, 20); el = np.full(20, 30.0)
assert abs(separate.separation(a, el, a + 500, el)) < 1e-6
assert separate.separation(a, el, a, np.full(20, -5.0)) is None
assert separate.separation(a, el, 2 * a, el) > 100
print("separate OK")
