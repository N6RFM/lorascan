# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from scipy.signal import resample_poly
from lora_detect import SliceDetector
from lora_tx import modulate

FS = 2.5e6
def make_block(N, center, pkts, snr_db, rng):
    x = (rng.standard_normal(N) + 1j*rng.standard_normal(N)).astype(np.complex64)/np.sqrt(2)
    for (f_abs, sf, bw, t0, nsym) in pkts:
        w = modulate(b'', sf, rng=rng)
        q = int(FS/bw)
        w = resample_poly(w, q, 1)
        A = np.sqrt(10**(snr_db/10) * bw / FS)
        n0 = int(t0*FS)
        t = np.arange(len(w))/FS
        w = A*w*np.exp(2j*np.pi*(f_abs-center)*t)
        x[n0:n0+len(w)] += w[:N-n0].astype(np.complex64)
    return x

rng = np.random.default_rng(3)
cases = [  # f_abs, sf, bw, t0
    (436.0972e6, 8, 62500, 0.31),
    (435.8400e6, 8, 125000, 0.20),
    (436.3503e6, 9, 62500, 0.45),
    (436.5503e6, 10, 62500, 0.10),
    (435.40231e6, 8, 62500, 0.33),   # near channel midpoint (grid is 31.25 kHz)
    (436.00007e6, 8, 62500, 0.28),
]
det = SliceDetector(FS, 2.0e6, [62500,125000], {62500:[8,9,10,11,12],125000:[8,9,10]},
                    skip_hz=[(433.05e6,434.79e6)], workers=2)
print("N =", det.N, f"({det.N/FS:.2f} s)")
center = 436.0e6
for f_abs, sf, bw, t0 in cases:
    x = make_block(det.N, center, [(f_abs, sf, bw, t0, 0)], -6, rng)
    t = time.time(); row, hits = det.process(x, center); dt = time.time()-t
    print(f"\ninjected f={f_abs/1e6:.5f} SF{sf} BW{bw/1e3:g}k t0={t0}  (process {dt:.2f}s)")
    for h in hits:
        print(f"  hit SF{h['sf']} BW{h['bw']/1e3:g}k f={h['f_hz']/1e6:.5f} src={h['f_src']} "
              f"err={h['f_hz']-f_abs:+.0f} Hz  t={h['t_off_s']:.3f}s nwin={h['nwin']} ratio={h['ratio']:.0f}")
    if not hits: print("  NO HIT")

# false alarms on noise
fa = 0
for k in range(6):
    x = make_block(det.N, center, [], 0, rng)
    _, hits = det.process(x, center); fa += len(hits)
print("\nfalse alarms in 6 noise-only blocks:", fa)
