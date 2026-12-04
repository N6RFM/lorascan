#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Is there a second signal beside the one we decoded?  Looks at the saved IQ snippets of detections.

Each snippet in iq/ is the detection's channel, 2x the LoRa bandwidth wide (250 kHz for a 125 kHz signal), centred on
the frequency we decoded.  One LoRa signal fills only the middle 125 kHz; the outer edges should hold only noise.
Energy on one outer edge but not the other means something else is transmitting there.

    python3 tools/iqedge.py iq 20261204T1518 20261204T1522        # snippets whose name falls in this UTC range
"""
import glob
import json
import os
import re
import sys

import numpy as np


def psd_db(y, fs, nfft=4096):
    y = np.asarray(y, dtype=np.complex64)
    n = (len(y) // nfft) * nfft
    if n == 0:
        return None, None
    seg = y[:n].reshape(-1, nfft) * np.hanning(nfft).astype(np.float32)
    p = (np.abs(np.fft.fftshift(np.fft.fft(seg, axis=1), axes=1)) ** 2).mean(axis=0)
    f = np.fft.fftshift(np.fft.fftfreq(nfft, 1 / fs))
    return f, 10 * np.log10(p + 1e-20)


def band(f, p, lo, hi):
    m = (f >= lo) & (f <= hi)
    return float(np.mean(10 ** (p[m] / 10)))


def analyse(path):
    meta = json.load(open(path[:-4] + ".json"))
    y = np.load(path)
    fs, bw = float(meta["fs"]), float(meta["bw"])
    f, p = psd_db(y, fs)
    if f is None:
        return None
    # edges: from 0.55*bw to 0.95*bw on each side of the centre; in-band: inner 0.4*bw each side
    e_lo, e_hi = 0.60 * bw, 0.95 * bw
    left = band(f, p, -e_hi, -e_lo)
    right = band(f, p, e_lo, e_hi)
    mid = band(f, p, -0.4 * bw, 0.4 * bw)
    ref = min(left, right)
    return dict(sf=meta["sf"], bw=bw, f_est=meta["f_est_hz"], mid_db=10 * np.log10(mid), left_db=10 * np.log10(left),
                right_db=10 * np.log10(right), asym_db=10 * np.log10(max(left, right) / ref),
                side="LOW" if left > right else "HIGH", edge_vs_mid_db=10 * np.log10(ref / mid))


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "iq"
    lo = sys.argv[2] if len(sys.argv) > 2 else ""
    hi = sys.argv[3] if len(sys.argv) > 3 else ""
    print(f"{'file':44} {'f_est MHz':>10} {'in-band':>8} {'low edge':>9} {'high edge':>9} {'asym':>6}  stronger edge")
    for p in sorted(glob.glob(os.path.join(d, "det_*.npy"))):
        m = re.search(r"(\d{8}T\d{4,6})", p)
        if not m:
            continue
        ts = m.group(1)
        if (lo and ts < lo) or (hi and ts > hi + "9999"):
            continue
        r = analyse(p)
        if r:
            print(f"{os.path.basename(p)[:44]:44} {r['f_est']/1e6:10.5f} {r['mid_db']:8.1f} {r['left_db']:9.1f} "
                  f"{r['right_db']:9.1f} {r['asym_db']:6.1f}  {r['side']}")
    print("\nasym = how much stronger the louder outer edge is than the quieter one (dB). Near 0-2 dB on every packet: "
          "one clean signal. Several dB on one side, in several packets: a second signal.")


if __name__ == "__main__":
    main()
