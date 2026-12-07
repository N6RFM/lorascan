# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Radio lease: hold() makes the scanner let go of the radio, release() or an expired lease takes it back."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import engine as eng
import simsource


class Src(simsource.SimSource):
    """Sim source that records what the engine does to it."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.calls = []
        self.open = True

    def start(self, c):
        self.calls.append("start")
        self.open = True
        return super().start(c)

    def release(self):
        self.calls.append("release")
        self.open = False


def wait(cond, s=15.0):
    t = time.time() + s
    while time.time() < t:
        if cond():
            return True
        time.sleep(0.1)
    return False


cfg = eng.Config()
cfg.centers = [435.79e6]
cfg.do_decode = False
cfg.log_path = "/tmp/hold_det.jsonl"
open(cfg.log_path, "w").close()
src = Src(fs=2.5e6)
e = eng.Engine(src, cfg)
e.start()
assert wait(lambda: e.stats["rx_samples"] > 1e6), "no samples before the hold"

# hold -> radio released, stream stops
st = e.hold(3.0, "test")
assert wait(lambda: e.held), "scanner never let go"
assert src.calls == ["start", "release"], src.calls
assert e.status()["held"] is True
n = e.stats["rx_samples"]
time.sleep(1.0)
assert e.stats["rx_samples"] == n, "samples still flowing while held"

# lease renewal keeps it held past the original 3 s; then it lapses by itself
time.sleep(1.5)
e.hold(3.0, "test")
time.sleep(2.0)
assert e.held, "renewal did not extend the hold"
assert wait(lambda: not e.held, 12.0), "lease never expired"
assert src.calls == ["start", "release", "start"], src.calls
assert wait(lambda: e.stats["rx_samples"] > 1e6), "no samples after the hold"

# explicit release ends it early
e.hold(600.0, "test")
assert wait(lambda: e.held)
t0 = time.time()
e.release()
assert wait(lambda: not e.held, 5.0)
assert time.time() - t0 < 5.0
assert e.hold_state()["wanted"] is False
e.close()
print("hold/release OK:", src.calls)
