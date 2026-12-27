# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""A radio that stays on another program's frequency: three retunes, then the connection is dropped and reopened."""
import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import engine

class Src:
    sync_n = 1
    def __init__(s): s.retunes = 0
    def sync(s): return dict(n=5, iq_center=465.988e6, device_center=465.988e6, stage=0, can_control=1)
    def retune(s, c): s.retunes += 1

e = object.__new__(engine.Engine)
e.src, e.centers, e.idx = Src(), [435.85e6], 0
e._tune_n, e._moved_key, e._fix_tries, e._fix_t, e._reconnect, e.discard_until = 0, None, 0, 0.0, False, 0.0
e.cfg = types.SimpleNamespace(retune_discard_s=1.0)
e._radio_log = lambda m: None
t = 100.0
for _ in range(3):
    e._check_radio(t); t += 6
    e._tune_n = 0
assert e.src.retunes == 3 and not e._reconnect
e._check_radio(t + 10); assert not e._reconnect          # not yet: gives the retunes time
e._check_radio(t + 31); assert e._reconnect              # then reconnects
print("ok")
