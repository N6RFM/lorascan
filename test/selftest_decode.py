#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Decode self-test. Run this on the machine where softlora is installed:

    python3 test/selftest_decode.py

Part 1  one synthetic packet with a known +2500 Hz offset goes straight into softlora. Checks that
        decoding works and, importantly, which SIGN softlora's freq_offset_hz uses; scanner
        frequencies depend on it (lora_decode.decode adds the offset to the snippet centre).
Part 2  the whole scanner (sweep disabled) against the simulator for ~45 s: detector -> snippet ->
        softlora -> log. Every simulated packet should decode with a valid CRC and a frequency
        within a few hundred Hz of the transmitter.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np                       # noqa: E402
from scipy.signal import resample_poly   # noqa: E402

import lora_decode                       # noqa: E402

if not lora_decode.HAVE_SOFTLORA:
    sys.exit("FAIL: softlora is not importable: " + lora_decode.SOFTLORA_ERR)

from softlora import LoRaDecoder         # noqa: E402
from lora_tx import modulate, HAVE_CODING  # noqa: E402

if not HAVE_CODING:
    sys.exit("FAIL: softlora.coding helpers not importable; the simulator cannot encode packets")

# ------------------------------------------------------------------ part 1
print("== part 1: softlora on a known packet")
rng = np.random.default_rng(1)
sf, bw, delta = 8, 62500, 2500.0
payload = b"SELFTEST-0123456"
base = modulate(payload, sf, cr=1)
y = resample_poly(base, 2, 1)                              # fs = 2 * bw
t = np.arange(len(y)) / (2 * bw)
y = y * np.exp(2j * np.pi * delta * t)
pad = np.zeros(4000, dtype=complex)
y = np.concatenate([pad, y, pad])
noise = (rng.standard_normal(len(y)) + 1j * rng.standard_normal(len(y))) / np.sqrt(2)
y = (y + 0.3 * noise).astype(np.complex64)               # about +13 dB SNR in the LoRa band
dec = LoRaDecoder(sf=sf, bw=bw, fs=2 * bw, fc=436e6, implicit_header=True, payload_len=16,
                  crc_enabled=True, code_rate=1)
pk = [p for p in dec.decode_iq(y) if p.ok]
ok1 = bool(pk) and pk[0].crc_valid and bytes(pk[0].payload_bytes) == payload
print("  decoded:", [bytes(p.payload_bytes) for p in pk], "crc_valid:", [p.crc_valid for p in pk])
sign_ok = False
if pk and pk[0].freq_offset_hz is not None:
    fo = pk[0].freq_offset_hz
    print(f"  injected offset +{delta:.0f} Hz, softlora freq_offset_hz = {fo:+.0f} Hz")
    if abs(fo - delta) < 400:
        sign_ok = True
        print("  sign convention OK (positive = signal above the snippet centre)")
    elif abs(fo + delta) < 400:
        print("  SIGN IS FLIPPED: in lora_decode.decode use  f_est - fo  instead of  f_est + fo")
    else:
        print("  freq_offset_hz does not match the injected offset; do not trust decode frequencies yet")
print("  part 1:", "PASS" if ok1 and sign_ok else "FAIL")

# ------------------------------------------------------------------ part 2
print("\n== part 2: scanner end to end against the simulator (45 s)")
import engine as eng                      # noqa: E402
import simsource                          # noqa: E402

cfg = eng.Config()
cfg.centers = [435.79e6]
cfg.log_path = "/tmp/selftest_det.jsonl"
open(cfg.log_path, "w").close()
cfg.decode.update(implicit=True, payload_len=16, code_rate=1)
src = simsource.SimSource(fs=2.5e6)
e = eng.Engine(src, cfg)
e.start()
time.sleep(45)
e.close()
time.sleep(1.5)                           # let decode jobs finish
txs = src.txs
n = good = 0
ferr = []
for d in e.dets.values():
    tx = min(txs, key=lambda x: abs(x.freq - d["f_hz"]))
    if abs(tx.freq - d["f_hz"]) > 5e3:
        continue
    n += 1
    okp = d.get("crc_ok") and (d.get("payload_text") or "").startswith(tx.name)
    good += bool(okp)
    if okp:
        ferr.append(d["f_hz"] - tx.freq)
    print(f"  #{d['id']:>2} {tx.name} {d['f_hz']/1e6:.4f} MHz SF{d['sf']} {d['state']:<9} "
          f"{(d.get('payload_text') or '')[:20]!r:<24} src={d['f_src']}")
print(f"  {good}/{n} detections decoded with CRC ok and the right payload")
if ferr:
    print(f"  frequency error vs transmitter: mean {np.mean(ferr):+.0f} Hz, worst {np.max(np.abs(ferr)):.0f} Hz")
ok2 = n > 0 and good >= 0.7 * n and (not ferr or np.max(np.abs(ferr)) < 600)
print("  part 2:", "PASS" if ok2 else "FAIL")
sys.exit(0 if (ok1 and sign_ok and ok2) else 1)
