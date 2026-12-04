#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Is the radio hearing anything?  Reads each sweep slice for a couple of seconds and prints the noise
floor, the strongest carriers and whether the ADC is clipping.

    python3 test/psd_check.py HOST:PORT [gain [center_MHz ...]]

With no centers it checks the five default sweep slices. Try "99.5 162.5" (FM broadcast, NOAA) to
check the radio and antenna on signals that are certain to be strong.
"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from scipy.signal import welch
from spyserver import SpyServerSource

host, _, port = (sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555").partition(":")
gain = int(sys.argv[2]) if len(sys.argv) > 2 else None
src = SpyServerSource(host, int(port or 5555), gain=gain)
fs = src.start(431.0e6)
gen = src.blocks()
print(src.describe(), f"gain={gain}")


def grab(seconds, discard):
    got, keep, t0 = 0, [], time.time()
    for x in gen:
        if time.time() - t0 < discard:
            continue
        keep.append(x); got += len(x)
        if got >= seconds * fs:
            return np.concatenate(keep)


for c in [float(a) * 1e6 for a in sys.argv[3:]] or (431.000e6, 432.050e6, 435.790e6, 437.438e6, 439.231e6):
    src.retune(c)
    x = grab(2.0, 1.5)
    f, p = welch(x, fs=fs, nperseg=8192, return_onesided=False, scaling="density")
    o = np.argsort(f); f, p = f[o], p[o]
    db = 10 * np.log10(p + 1e-30)
    m = np.abs(f) < 1.0e6
    fl = np.median(db[m])
    pk = np.argsort(db[m])[::-1]
    print(f"\nslice {c/1e6:.3f} MHz  floor {fl:.1f} dB  max {db[m].max():.1f} dB  "
          f"peak |IQ| {np.abs(x).max():.3f} (1.0 = full scale)  rms {np.sqrt(np.mean(np.abs(x)**2)):.4f}")
    shown = []
    for i in pk:
        fi = f[m][i]
        if db[m][i] < fl + 8 or len(shown) >= 6:
            break
        if all(abs(fi - s) > 15e3 for s in shown):
            shown.append(fi)
            print(f"   {(c + fi)/1e6:9.4f} MHz   +{db[m][i]-fl:5.1f} dB over floor")
    if not shown:
        print("   nothing more than 8 dB above the floor in the central 2 MHz")
src.close()
