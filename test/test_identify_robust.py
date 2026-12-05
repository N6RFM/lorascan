# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""identify.robust_fit: a stray detection no longer ruins the fit of the right satellite."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import identify as I                                          # noqa: E402

rng = np.random.default_rng(1)
shape = np.linspace(9000, -9000, 9)                           # a Doppler curve
f = shape - 2600 + rng.normal(0, 60, 9)                       # a constant transmit offset of -2.6 kHz, 60 Hz noise

A, rms, kept = I.robust_fit(f, shape)
assert abs(A + 2600) < 100 and rms < 120 and kept == 9, (A, rms, kept)          # clean pass: nothing dropped

f1 = f.copy()
f1[3] -= 15000.0                                              # one stray estimate 15 kHz off
A, rms, kept = I.robust_fit(f1, shape)
assert abs(A + 2600) < 100 and rms < 120 and kept == 8, (A, rms, kept)          # dropped: fit stays good
plain = float(np.sqrt(np.mean((f1 - shape - np.mean(f1 - shape)) ** 2)))
assert plain > 3000, plain                                    # what the old fit reported for the same data

# a wrong candidate cannot look good by discarding its misses: with a third of the points off, the plain fit stands
f2 = f.copy()
f2[[1, 4, 7]] += np.array([8000.0, -7000.0, 9000.0])
A, rms, kept = I.robust_fit(f2, shape)
assert kept == 9 and rms > 2000, (rms, kept)

# a candidate whose curve does not match at all keeps every point
A, rms, kept = I.robust_fit(f, shape[::-1])
assert kept == 9 and rms > 3000, (rms, kept)

# tiny groups are left alone
A, rms, kept = I.robust_fit(np.array([100.0, 120.0]), np.zeros(2))
assert kept == 2
assert I.CACHE_VERSION >= 2
print("identify_robust OK")
