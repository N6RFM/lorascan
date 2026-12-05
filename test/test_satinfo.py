# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/satinfo.py on a synthetic log folder."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = tempfile.mkdtemp()
T = ["2026-12-04T10:00:00.123456+00:00", "2026-12-04T10:00:20.500000+00:00", "2026-12-04T10:00:40.250000+00:00"]
dets = [dict(t=t.replace("+00:00", "Z"), f_hz=437.786e6 + i * 100, sf=9, bw=125000, snr=-8.5 + i, crc_ok=i < 2,
             payload_hex=("ab%02x" % i) * 8 if i < 2 else "") for i, t in enumerate(T)]
open(os.path.join(d, "detections.jsonl"), "w").write("\n".join(json.dumps(x) for x in dets) + "\n")
ident = [dict(grade="identified", norad=61747, name="POLYTECH_UNIVERSE-4", rms=40.0, n=3, t0=T[0], t1=T[2], sf=9, bw=125000,
              f_mhz=437.786, db_name="Polytech Universe-4", sat_id="XXX", tinygs="Polytech_Universe-4",
              frames=[dict(t=T[0], hex=dets[0]["payload_hex"]), dict(t=T[1], hex=dets[1]["payload_hex"])]),
         dict(grade="probable", norad=99999, name="OTHER", rms=90.0, n=2, f_mhz=436.0, db_name="", sat_id="", tinygs="",
              frames=[])]
json.dump(ident, open(os.path.join(d, "identify-last.json"), "w"))
open(os.path.join(d, "satnogs-sent.jsonl"), "w").write(json.dumps(dict(key="k", norad=61747, t="2026-12-04T10:00:00.123Z")) + "\n")
fits = dict(a=dict(rows=[dict(name="OTHER", norad=99999, rms=30.0), dict(name="POLYTECH_UNIVERSE-4", norad=61747, rms=44.0)],
                   fmid=437.1e6, n=4, grade="ambiguous"))
json.dump(fits, open(os.path.join(d, "identify-fits.json"), "w"))


def run(*a):
    r = subprocess.run([sys.executable, os.path.join(HERE, "tools", "satinfo.py"), *a, "--dir", d], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


o = run("polytech universe", "--frames", "--detections")
assert "POLYTECH_UNIVERSE-4  NORAD 61747" in o and "3 detections, 2 decoded frame(s), 1 sent to SatNOGS, 1 not sent" in o, o
assert "ab00" * 8 in o and "CRC ok" in o and "crc bad" in o and "OTHER" not in o.split("=" * 100)[1] and "not sent" in o, o
assert "NORAD 61747" in run("61747")
csv = run("61747", "--csv").splitlines()
assert len(csv) == 2 and csv[0].startswith("POLYTECH_UNIVERSE-4,2026-12-04 10:00:00,437.7860,-8.5,ab00ab00") and csv[0].count(",") == 4, csv
f = run("61747", "--fits")
assert "rank" in f and "Passes where it was among the best candidates: 1" in f and "    2" in f, f
assert "Nothing in the last Identify run" in run("nosuchsat")
print("satinfo OK")
