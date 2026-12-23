# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""The scanner compares the server's own report of the radio's center with what it asked for, and asks again."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import engine as eng
import simsource
import spyserver


def wait(cond, s=15.0):
    t = time.time() + s
    while time.time() < t:
        if cond():
            return True
        time.sleep(0.1)
    return False


def start(port, stuck):
    srv = simsource.FakeSpyServer(port=port, max_rate=2_500_000)
    srv.stuck_device = stuck
    srv.min_decim = 0           # a full-rate (stage 0) stream, as the scanner uses
    srv.start()
    cfg = eng.Config()
    cfg.centers = [436.0e6]
    cfg.do_decode = False
    cfg.log_path = "/tmp/radiocheck_det.jsonl"
    open(cfg.log_path, "w").close()
    src = spyserver.SpyServerSource("127.0.0.1", port, link_max_sps=2.5e6)
    src.connect()
    src.start(436.0e6)
    cfg.fs = src.fs
    e = eng.Engine(src, cfg)
    e.start()
    assert wait(lambda: e.stats["rx_samples"] > 1e6), "no samples"
    return srv, e


BASE = 3        # the test's own start(), the engine's start() and its first slice switch
srv, e = start(5589, None)
time.sleep(3.0)
seen = e.status()["radio"]
assert seen and abs(seen["device_center"] - 436.0e6) < 1 and seen["can_control"] == 1, seen
assert len(srv.retunes) == BASE, srv.retunes            # healthy: the server reports what we asked, so no repeats
e.close()

# another program left the hardware at 435.25 MHz: the scanner asks again, three times at most, 5 s apart
srv, e = start(5590, 435.25e6)
assert wait(lambda: len(srv.retunes) == BASE + 3, 25.0), srv.retunes
time.sleep(6.0)
assert len(srv.retunes) == BASE + 3, srv.retunes
seen = e.status()["radio"]
assert abs(seen["device_center"] - 435.25e6) < 1 and abs(seen["iq_center"] - 436.0e6) < 1, seen
e.close()
print("radio check OK")
