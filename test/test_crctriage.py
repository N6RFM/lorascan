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
assert code == "rescued" and "LDRO forced on" in text and "as detected" in text and "as as" not in text, text
# 2. only the narrower alias works, with LDRO off
rows = run(lambda z, sf, bw, f0, alg, ldro: (pk(sf == 6 and not ldro), alg, 8, "hard", sf, bw))
code, text = T.verdict(rows)
assert code == "rescued" and "alias SF6/31.25k" in text and "LDRO off" in text, text
# 3. a header decodes everywhere but the CRC never matches
rows = run(lambda z, sf, bw, f0, alg, ldro: (pk(False), alg, 8, "hard", sf, bw))
code, text = T.verdict(rows)
assert code == "crcbad" and "header says 12 bytes" in text and "CRC sent abcd" in text and "noise or interference" in text, text
# 3b. a header that claims "no CRC" is noise that passed the header check
def nocrc(z, sf, bw, f0, alg, ldro):
    p = pk(False, 194); p.header_info = dict(payload_len=194, has_crc=False, cr=3, mode="explicit")
    return (p, alg, 8, "hard", sf, bw)
code, text = T.verdict(run(nocrc))
assert code == "falsehdr" and "no CRC" in text, text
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

# how the scanner saw each snippet, from the detection log
import datetime as dt                                       # noqa: E402
logp = os.path.join(d, "det.jsonl")
open(logp, "w").write("\n".join(json.dumps(r) for r in (
    dict(t="2026-12-05T16:24:07.300Z", f_hz=436.0705e6, state="crc_bad", note=None),
    dict(t="2026-12-05T16:36:32.314Z", f_hz=437.0044e6, state="decoded", note="x"))) + "\nnot json\n")
st = T.live_states(logp)
assert len(st) == 2
assert T.live_of(st, dt.datetime(2026, 12, 5, 16, 24, 7, tzinfo=dt.timezone.utc), 436.0706e6)[2] == "crc_bad"
assert T.live_of(st, dt.datetime(2026, 12, 5, 16, 24, 7, tzinfo=dt.timezone.utc), 437.5e6) is None          # other carrier
assert T.live_of(st, dt.datetime(2026, 12, 5, 12, 0, 0, tzinfo=dt.timezone.utc), 436.0705e6) is None       # other time
assert T.live_of(st, None, 1.0) is None

# --update-log marks matching crc_bad entries as decoded and keeps a backup
lp2 = os.path.join(d, "upd.jsonl")
open(lp2, "w").write(json.dumps(dict(t="2026-12-05T16:36:32.314Z", f_hz=437.0044e6, state="crc_bad", crc_ok=False, payload_hex="00", note=None)) + "\n"
                     + json.dumps(dict(t="2026-12-05T10:00:00.000Z", f_hz=437.0044e6, state="crc_bad")) + "\n")
fr = [dict(t="2026-12-05T16:36:32.000Z", f_hz=437.0044e6, sf=8, bw=62500, payload_hex="414243", note="rescued offline: clock -10 ppm")]
assert T.update_log(lp2, fr) == 1 and os.path.exists(lp2 + ".bak")
ents = [json.loads(x) for x in open(lp2)]
assert ents[0]["state"] == "decoded" and ents[0]["crc_ok"] and ents[0]["payload_text"] == "ABC" and ents[1]["state"] == "crc_bad"
assert T.update_log(lp2, fr) == 0                                  # already decoded: nothing to do

# the real decoder on noise: no header anywhere
try:
    import softlora                                         # noqa: F401
except ImportError:
    print("crctriage OK (decoder part skipped: no softlora)")
    sys.exit(0)
rng = np.random.default_rng(1)
np.save(os.path.join(d, "det_0002_20261205T163632_SF8_BW62500.npy"), (rng.normal(size=2048) + 1j * rng.normal(size=2048)).astype(np.complex64))
run_cli = lambda *a: subprocess.run([sys.executable, os.path.join(HERE, "tools", "crctriage.py"), d, *a], capture_output=True, text=True)
out = run_cli("--mhz", "437.0", "437.1", "--verbose", "--log", os.path.join(d, "none.jsonl"))
assert out.returncode == 0, out.stderr
assert "1 snippet(s)" in out.stdout and "NO HEADER" in out.stdout and "alias SF6/31.25k" in out.stdout and "1 no header at all" in out.stdout, out.stdout
# the scanner decoded this one fine: skipped unless --all
out = run_cli("--mhz", "437.0", "437.1", "--log", logp)
assert "1 snippet(s) skipped" in out.stdout and "nothing to triage" in out.stdout, out.stdout
assert "scanner said: decoded" in run_cli("--mhz", "437.0", "437.1", "--log", logp, "--all", "--no-ppm").stdout
print("crctriage OK")
