# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""lora_decode.decode: a CRC-bad frame is retried with small clock corrections (stand-in decoder)."""
import os
import sys
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import lora_decode as L                                      # noqa: E402

if not L.HAVE_SOFTLORA:
    print("decode_ppm skipped (no softlora)")
    sys.exit(0)

y0 = np.zeros(64, dtype=np.complex64)


def pkt(ok):
    return SimpleNamespace(crc_valid=ok, ok=True, payload_bytes=np.arange(6, dtype=np.uint8), payload_text="", snr_est=-9.0,
                           freq_offset_hz=None)


def make(good_ppm):
    calls = []

    def fake_try(y, sf, bw, f_est, opts, algs, tried, label):
        if label is not None:
            return None, None                                  # no alias reading works
        marker = int(y[0].real)
        calls.append(marker)
        ok = good_ppm is not None and marker == good_ppm
        return (pkt(ok), algs[0][0], 8, "hard", sf, bw), (sf, bw)
    return fake_try, calls


def make_ldro(good_ppm, alg_ok="gr-lora-sdr"):
    """LDRO stand-in: valid only for the one algorithm, and at the one clock correction (None = never)."""
    def fake(y, sf, bw, f_est, tried, algorithm="xhonneux"):
        tried.append(f"LDRO {algorithm}")
        ok = good_ppm is not None and int(y[0].real) == good_ppm and algorithm == alg_ok
        return (pkt(ok), algorithm, 8, "hard", sf, bw)
    return fake


L.extract_channel = lambda iq, fs, c, f, out_fs: y0
L.retime = lambda y, ppm: np.full(64, ppm, dtype=np.complex64) if ppm else y

# the clock grid finds -10 ppm: CRC becomes valid, and the result says so
fake, calls = make(-10)
L._try = fake
r = L.decode(None, 2.5e6, 436e6, 436.07e6, 8, 62500, {})
assert r["decoded"] and r["crc_ok"] and r["ppm"] == -10 and "-10 ppm: CRC ok" in r["tried"][-1], r
assert calls[0] == 0 and calls[-1] == -10 and 10 not in calls, calls            # stops at the first one that works

# nothing helps: still CRC bad, no ppm, and every grid value was tried once
fake, calls = make(None)
L._try = fake
L.try_ldro = make_ldro(None)
r = L.decode(None, 2.5e6, 436e6, 436.07e6, 8, 62500, {})
assert r["decoded"] and not r["crc_ok"] and "ppm" not in r and r["tried"][-1] == "clock grid with LDRO: CRC still bad", r
assert sorted(set(calls) - {0}) == sorted(L.PPM_GRID)

# LDRO alone (second algorithm only), at SF8 once the header decoded: found without the clock grid
fake, calls = make(None)
L._try = fake
L.try_ldro = make_ldro(0)
r = L.decode(None, 2.5e6, 436e6, 436.07e6, 8, 62500, {})
assert r["crc_ok"] and r["ldro"] and "ppm" not in r and set(calls) == {0}, (r, calls)

# LDRO and a clock correction together (+40 ppm)
fake, calls = make(None)
L._try = fake
L.try_ldro = make_ldro(40)
r = L.decode(None, 2.5e6, 436e6, 436.07e6, 8, 62500, {})
assert r["crc_ok"] and r["ldro"] and r["ppm"] == 40 and "+40 ppm, LDRO: CRC ok" in r["tried"][-1], r

# switched off
fake, calls = make(-10)
L._try = fake
L.try_ldro = make_ldro(None)
r = L.decode(None, 2.5e6, 436e6, 436.07e6, 8, 62500, {"ppm": False})
assert not r["crc_ok"] and set(calls) == {0}, (r, calls)

# a good CRC at once: the grid is never started
fake, calls = make(0)
L._try = fake
r = L.decode(None, 2.5e6, 436e6, 436.07e6, 8, 62500, {})
assert r["crc_ok"] and "ppm" not in r and set(calls) == {0}
print("decode_ppm OK")
