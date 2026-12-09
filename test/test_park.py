# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""The antenna goes to the park position once, after a pass, when nothing else is due."""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import investigate as iv  # noqa: E402

d = tempfile.mkdtemp()
t0 = datetime(2026, 12, 9, 8, 0, tzinfo=timezone.utc)


class Rot:
    last = None
    cmds = []

    def point(self, az, el):
        self.last = (az, el)
        self.cmds.append((az, el))


class R:
    rot = Rot()


class E:
    held = False

    def hold_wanted(self):
        return False

    def hold(self, *a):
        pass

    def release(self):
        pass

    def set_mode(self, *a):
        pass

    mode, idx, centers = "sweep", 0, [436e6]


gp = [dict(station="BEAM", name="X", aos=t0, los=t0 + timedelta(minutes=6), running=True)]
clk = [t0 - timedelta(hours=1)]
st = iv.Store(os.path.join(d, "p.json"))
ex = iv.Executor(E(), st, lambda: [], lambda *a: gp, now=lambda: clk[0], rotor=R(), park_default=(5.0, 45.0))
ex.tick()
assert not R.rot.cmds, "nothing moves at startup"
clk[0] = t0 - timedelta(seconds=100)          # inside the lead time of a groundtrack pass: busy
ex.tick()
clk[0] = t0 + timedelta(minutes=3)
ex.tick()
assert not R.rot.cmds, "nothing moves during a pass"
clk[0] = t0 + timedelta(minutes=6, seconds=40)  # pass over, tail elapsed
ex.tick()
assert R.rot.cmds == [(5.0, 45.0)] and "parked" in ex.rotor_text, R.rot.cmds
ex.tick(); ex.tick()
assert len(R.rot.cmds) == 1, "parks once, then leaves the rotor alone"
# a saved choice wins; clearing it turns parking off
st.set_park(270, 45)
assert st.park((5.0, 45.0)) == (270.0, 45.0)
clk[0] = t0 + timedelta(minutes=3); ex.tick()
clk[0] = t0 + timedelta(minutes=7); ex.tick()
assert R.rot.cmds[-1] == (270.0, 45.0), R.rot.cmds
st.set_park(None, None)
assert st.park((5.0, 45.0)) is None
n = len(R.rot.cmds)
clk[0] = t0 + timedelta(minutes=3); ex.tick()
clk[0] = t0 + timedelta(minutes=7); ex.tick()
assert len(R.rot.cmds) == n, "cleared: no parking"
try:
    st.set_park(400, 45)
    raise SystemExit("bad azimuth accepted")
except ValueError:
    pass
# Park now, and not during a pass
st.set_park(5, 45)
r = ex.park_now()
assert r["ok"] and R.rot.cmds[-1] == (5.0, 45.0), r
ex.rotor_text = "rotor tracking X"
assert not ex.park_now()["ok"]
print("park OK")
