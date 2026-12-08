# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""The spectrum row the band map's waterfall paints.  Display only: detection never reads it.

One row is the average of `k` short FFTs spread evenly across a block (default 16): the noise then ripples by about
5.6 / sqrt(k) dB, like an ordinary SDR waterfall.  k = 1 is raw and noisy, a large k is smooth (a long average hides
the ripple completely, which is what the old display did)."""
import numpy as np

L = 1024                      # FFT length of one segment: 2.4 kHz bins at 2.5 MS/s, about one waterfall pixel
KMIN, KMAX, KDEFAULT = 1, 256, 16
_WIN = np.hanning(L).astype(np.float32)
_NORM = float(np.sum(_WIN.astype(np.float64) ** 2)) * L


def clamp_avg(k):
    try:
        k = int(round(float(k)))
    except (TypeError, ValueError):
        return KDEFAULT
    return max(KMIN, min(KMAX, k))


def psd_row(block, k=KDEFAULT):
    """uint8 row, 3 units per dB (0 = -110 dB), L bins from -fs/2 to +fs/2 around the slice centre."""
    n = len(block)
    k = max(1, min(clamp_avg(k), n // L))
    starts = np.linspace(0, n - L, k).astype(np.int64)
    seg = np.stack([block[s:s + L] for s in starts]) * _WIN
    p = (np.abs(np.fft.fft(seg, axis=1)) ** 2).mean(axis=0) / _NORM
    db = 10.0 * np.log10(np.fft.fftshift(p) + 1e-20)
    return np.clip((db + 110.0) * 3.0, 0, 255).astype(np.uint8)
