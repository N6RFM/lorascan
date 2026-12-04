#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Look closely at one saved detection snippet: where is the energy, and what decodes at which offset?

    python3 tools/iqlook.py iq/det_0008_20261204T152003_SF8_BW125000.npy

1. Spectrum across the snippet (it is 2x the LoRa bandwidth wide, centred on the frequency the detector first guessed),
   in 10 kHz steps, in dB above the noise floor.  A LoRa signal is a flat block as wide as its bandwidth.
2. Where that block is: its centre and width, and so the true carrier relative to the first guess.
3. Decode attempts with the snippet re-centred at: the first guess (0), the block's centre, and +/- half a bandwidth.
"""
import contextlib
import io
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lora_decode  # noqa: E402


def spectrum(y, fs, nfft=4096):
    n = (len(y) // nfft) * nfft
    seg = y[:n].reshape(-1, nfft) * np.hanning(nfft).astype(np.float32)
    p = (np.abs(np.fft.fftshift(np.fft.fft(seg, axis=1), axes=1)) ** 2).mean(axis=0)
    return np.fft.fftshift(np.fft.fftfreq(nfft, 1 / fs)), 10 * np.log10(p + 1e-20)


def main():
    path = sys.argv[1]
    meta = json.load(open(path[:-4] + ".json"))
    y = np.load(path).astype(np.complex64)
    fs, bw, sf = float(meta["fs"]), float(meta["bw"]), int(meta["sf"])
    f0 = float(meta["f_est_hz"])
    f, p = spectrum(y, fs)
    floor = float(np.percentile(p, 20))
    k = max(1, int(15e3 / (f[1] - f[0])))                      # 15 kHz smoothing: a signal is a wide, flat block
    ps = np.convolve(p, np.ones(k) / k, mode="same")
    top = float(np.percentile(ps, 80))
    thr = floor + 0.5 * max(top - floor, 3.0)                  # halfway between noise and signal level
    print(f"{os.path.basename(path)}  first-guess centre {f0/1e6:.5f} MHz  fs {fs/1e3:.0f} kHz  {len(y)/fs:.2f} s  SF{sf}/{bw/1e3:.0f}k")
    print("\noffset from the first guess (kHz), dB above the noise floor:")
    for lo in range(-120, 120, 10):
        m = (f >= lo * 1e3) & (f < (lo + 10) * 1e3)
        v = float(np.mean(10 ** (p[m] / 10)))
        d = 10 * np.log10(v) - floor
        print(f"  {lo:+4d}..{lo+10:+4d}  {d:5.1f} dB  " + "#" * max(0, int(d * 1.5)))
    # the widest contiguous run of bins well above the floor is the signal (isolated edge bumps are ignored)
    idx = np.where(ps > thr)[0]
    runs = np.split(idx, np.where(np.diff(idx) > 1)[0] + 1) if len(idx) else []
    runs = [r for r in runs if len(r) > 10]
    if runs:
        r = max(runs, key=len)
        lo_f, hi_f = f[r[0]], f[r[-1]]
        ctr, wid = (lo_f + hi_f) / 2, hi_f - lo_f
        print(f"\nenergy block: {lo_f/1e3:+.0f} .. {hi_f/1e3:+.0f} kHz  -> width {wid/1e3:.0f} kHz, centre {ctr/1e3:+.1f} kHz "
              f"from the first guess, so carrier ~ {(f0+ctr)/1e6:.5f} MHz")
        if len(runs) > 1:
            print("other runs of energy: " + ", ".join(f"{f[q[0]]/1e3:+.0f}..{f[q[-1]]/1e3:+.0f} kHz" for q in runs if q is not r))
    else:
        ctr = 0.0
        print("\nno block of energy above the noise floor")
    if not lora_decode.HAVE_SOFTLORA:
        print("\nsoftlora not importable: no decode attempts"); return
    t = np.arange(len(y)) / fs
    print("\ndecode attempts (re-centred by the offset):")
    for name, off in [("first guess", 0.0), ("block centre", ctr), ("-bw/2", -bw / 2), ("+bw/2", bw / 2)]:
        z = (y * np.exp(-2j * np.pi * off * t)).astype(np.complex64)
        tried = []
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):   # softlora is chatty
            best, _ = lora_decode._try(z, sf, int(bw), f0 + off, {}, lora_decode.attempts({}), tried, None)
        if best:
            pk = best[0]
            pay = bytes(np.asarray(pk.payload_bytes, dtype=np.uint8))
            who = ""
            try:
                import classify
                r = classify.proves_header(pay)
                who = "  -> " + ("not a PROVES header" if r is None else (r[1] if r[0] == "exact" else "damaged " + str(r[1])))
            except Exception:                              # noqa: BLE001
                pass
            print(f"  {name:12} offset {off/1e3:+7.1f} kHz: decoded, CRC {'OK' if pk.crc_valid else 'bad'}, "
                  f"{len(pay)} bytes, head {pay[:8].hex()}{who}")
        else:
            print(f"  {name:12} offset {off/1e3:+7.1f} kHz: nothing")


if __name__ == "__main__":
    main()
