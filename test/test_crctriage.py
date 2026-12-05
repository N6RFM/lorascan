# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/crctriage.py: which decode variant rescues a CRC-bad snippet (with stand-in decoders), and the plumbing."""
import json
import os
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))
import crctriage as T                                       # noqa: E402


def pk(ok, n=12):
    return SimpleNamespace(crc_valid=ok, payload_bytes=np.arange(n, dtype=np.uint8), snr_est=-9.0,
                           header_info=dict(payload_len=n, has_crc=True, cr=1, mode="explicit"),
                           crc_bytes=np.array([0xAB, 0xCD], dtype=np.uint8))


y = np.zeros(64, dtype=np.complex64)
nort = lambda z, p: z                                       # no retime in the stand-in


def run(decode, **kw):
    return T.run_variants(y, 8, 62500, 436.07e6, decode=decode, retime=nort, **kw)


assert [v[:3] for v in T.variants(8, 62500)] == [(8, 62500, "as detected"), (6, 31250, "alias SF6/31.25k")], T.variants(8, 62500)

# 1. only LDRO forced on gives a valid CRC
rows = run(lambda z, sf, bw, f0, alg, ldro: (pk(bool(ldro)), alg, 8, "hard", sf, bw))
code, text = T.verdict(rows)
assert code == "rescued" and "LDRO forced on" in text and "as detected" in text, text
# 2. only the narrower alias works, with LDRO off
rows = run(lambda z, sf, bw, f0, alg, ldro: (pk(sf == 6 and not ldro), alg, 8, "hard", sf, bw))
code, text = T.verdict(rows)
assert code == "rescued" and "alias SF6/31.25k" in text and "LDRO off" in text, text
# 3. a header decodes everywhere but the CRC never matches
rows = run(lambda z, sf, bw, f0, alg, ldro: (pk(False), alg, 8, "hard", sf, bw))
code, text = T.verdict(rows)
assert code == "crcbad" and "header says 12 bytes" in text and "CRC sent abcd" in text and "noise, interference or clock drift" in text, text
# 4. nothing decodes
code, text = T.verdict(run(lambda *a: None))
assert code == "nohdr" and "NO HEADER" in text
# 5. the clock-error grid finds a timing that works
seen = []
def drifty(z, sf, bw, f0, alg, ldro):
    return (pk(z is not y and not ldro and sf == 8 and seen.append(1) is None and len(seen) > 3), alg, 8, "hard", sf, bw)
rows = T.run_variants(y, 8, 62500, 436.07e6, ppm=True, decode=drifty, retime=lambda z, p: z.copy() if p else z)
assert T.verdict(rows)[0] == "rescued" and T.verdict(rows)[1].count("ppm") == 1, T.verdict(rows)

# selection by carrier and time, from the snippet names
d = tempfile.mkdtemp()
for name, f in (("det_0001_20261205T162407_SF8_BW62500", 436.0705e6), ("det_0002_20261205T163632_SF8_BW62500", 437.0044e6),
                ("det_0003_20261204T100000_SF10_BW125000", 400.265e6)):
    np.save(os.path.join(d, name + ".npy"), np.zeros(256, dtype=np.complex64))
    json.dump(dict(f_est_hz=f, sf=8, bw=62500, fs=125000), open(os.path.join(d, name + ".json"), "w"))
assert len(T.select([d])) == 3 and len(T.select([d], mhz=(435.9, 437.1))) == 2
assert len(T.select([d], since=T._utc("2026-12-05 16:30"))) == 1 and len(T.select([d], until=T._utc("2026-12-05 00:00"))) == 1

# the real decoder on noise: no header anywhere
try:
    import softlora                                         # noqa: F401
except ImportError:
    print("crctriage OK (decoder part skipped: no softlora)")
    sys.exit(0)
rng = np.random.default_rng(1)
np.save(os.path.join(d, "det_0002_20261205T163632_SF8_BW62500.npy"), (rng.normal(size=2048) + 1j * rng.normal(size=2048)).astype(np.complex64))
out = subprocess.run([sys.executable, os.path.join(HERE, "tools", "crctriage.py"), d, "--mhz", "437.0", "437.1", "--verbose"],
                     capture_output=True, text=True)
assert out.returncode == 0, out.stderr
assert "1 snippet(s)" in out.stdout and "NO HEADER" in out.stdout and "alias SF6/31.25k" in out.stdout and "summary: 1 nohdr" in out.stdout, out.stdout
print("crctriage OK")
