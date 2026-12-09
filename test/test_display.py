# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Waterfall row: the noise ripple falls as the averaging rises, a tone shows, and the page can set the averaging."""
import json
import os
import sys
import urllib.request

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import display
import engine as eng
import simsource
import webui

rng = np.random.default_rng(1)
n = 1 << 21
noise = ((rng.standard_normal(n) + 1j * rng.standard_normal(n)) * 0.01).astype(np.complex64)
std = {}
for k in (1, 4, 16, 64, 256):
    row = display.psd_row(noise, k)
    assert len(row) == display.L and row.dtype == np.uint8
    std[k] = float(np.std(row.astype(float))) / 3.0          # dB
assert std[1] > 4.0 and std[16] < 2.0 and std[256] < 0.7 and std[1] > std[4] > std[16] > std[64] > std[256], std
# a tone 300 kHz above the centre stands well above the floor, in the right place
t = np.arange(n) / 2.5e6
tone = noise + (0.05 * np.exp(2j * np.pi * 300e3 * t)).astype(np.complex64)
row = display.psd_row(tone, 16).astype(float)
peak = int(np.argmax(row))
assert abs(peak - (display.L // 2 + round(300e3 / 2.5e6 * display.L))) <= 1, peak
assert row[peak] - np.median(row) > 3 * 20, (row[peak], np.median(row))
assert display.clamp_avg(0) == 1 and display.clamp_avg(9999) == display.KMAX and display.clamp_avg("x") == display.KDEFAULT

import tempfile
cfg = eng.Config()
cfg.centers = [436.0e6]
cfg.do_decode = False
cfg.log_path = os.path.join(tempfile.mkdtemp(), "det.jsonl")
e = eng.Engine(simsource.SimSource(fs=2.5e6), cfg)
ident = dict()
srv = webui.serve(e, ident, "127.0.0.1", 0)
base = "http://127.0.0.1:%d" % srv.server_address[1]
req = urllib.request.Request(base + "/api/display", data=json.dumps(dict(avg=64)).encode(), headers={"Content-Type": "application/json"})
assert json.loads(urllib.request.urlopen(req, timeout=10).read())["avg"] == 64 and e.wf_avg == 64
assert e.snapshot()["cfg"]["wf_avg"] == 64
page = urllib.request.urlopen(base + "/").read()
assert b"c-smooth" in page and b"c-contrast" in page and b"c-bright" in page
assert b"p-beam" in page and b'id="tl"' in page and b'class="fold"' in page
assert "o" in webui._INV, "the radio/beam controller starts with the scanner, not with the first visit to the Investigations page"
bj = json.loads(urllib.request.urlopen(base + "/api/beam", timeout=10).read())
assert bj["ok"] and set(("available", "on", "err", "action", "why", "rotor")) <= set(bj) and bj["on"] is False and bj["available"] is False, bj
srv.shutdown()
print("display OK", {k: round(v, 2) for k, v in std.items()})
