# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""review.py and the /review routes of webui.py on a synthetic log folder."""
import json
import os
import sys
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import review                                             # noqa: E402

d = tempfile.mkdtemp()
T = ["2026-12-04T10:00:00.123456+00:00", "2026-12-04T10:00:20.500000+00:00", "2026-12-04T10:00:40.250000+00:00"]
dets = [dict(t=t.replace("+00:00", "Z"), f_hz=437.786e6 + i * 100, sf=9, bw=125000, snr=-8.5 + i, crc_ok=i < 2,
             payload_hex=("ab%02x" % i) * 8 if i < 2 else "") for i, t in enumerate(T)]
open(os.path.join(d, "detections.jsonl"), "w").write("\n".join(json.dumps(x) for x in dets) + "\n")
frames = [dict(t=T[0], hex=dets[0]["payload_hex"]), dict(t=T[1], hex=dets[1]["payload_hex"])]
ident = [dict(grade="identified", norad=61747, name="POLYTECH_UNIVERSE-4", rms=40.0, n=3, t0=T[0], t1=T[2], sf=9, bw=125000,
              f_mhz=437.786, db_name="Polytech Universe-4", sat_id="XXX", tinygs="Polytech_Universe-4", frames=frames),
         dict(grade="probable", norad=99999, name="OTHER", rms=90.0, n=2, f_mhz=436.0, db_name="", sat_id="", tinygs="", frames=[])]
json.dump(ident, open(os.path.join(d, "identify-last.json"), "w"))
open(os.path.join(d, "satnogs-sent.jsonl"), "w").write(json.dumps(dict(key="k", norad=61747, t="2026-12-04T10:00:00.123Z")) + "\n")
json.dump(dict(a=dict(rows=[dict(name="OTHER", norad=99999, rms=30.0), dict(name="POLYTECH_UNIVERSE-4", norad=61747, rms=44.0)],
                      fmid=437.1e6, n=4, sf=9, bw=125000, frames=[], grade="ambiguous", t0=T[0], t1=T[2])),
          open(os.path.join(d, "identify-fits.json"), "w"))

rv = review.Review(d)
s = {x["norad"]: x for x in rv.sats()}
assert s[61747]["frames"] == 2 and s[61747]["sent"] == 1 and s[61747]["unsent"] == 1 and s[99999]["frames"] == 0, s
assert s[61747]["not_eligible"] == 0
sat = rv.sat(61747, with_dets=True)
assert len(sat["passes"][0]["dets"]) == 3 and [f["sent"] for f in sat["passes"][0]["frames"]] == [True, False], sat
assert rv.candidate_passes(61747)[0]["rank"] == 2 and len(rv.passes()) == 1
csv = rv.csv([61747]).splitlines()
assert len(csv) == 3 and csv[1].endswith(",yes," + dets[0]["payload_hex"]) and ",437.7860,-8.5,yes," in csv[1], csv

class FakeDB:
    loaded = True
    sats = {}
    def __init__(self):
        self.names = {61747: ("Polytech Universe-4", "AAA", "alive"), 70001: ("Object G", "BBB", "alive"),
                      70002: ("Gone-1", "CCC", "re-entered"), 70003: ("Quiet-1", "DDD", "alive")}
        self.modes = {61747: dict(status="lora", text="LoRa 437.786 MHz", sf=9, bw=125000), 70001: dict(status="other", text="listed: FM 401.315 (no LoRa here)")}
    def name(self, n): return self.names.get(int(n), ("", "", ""))
    def lora_near(self, n, f):
        if int(n) in self.modes: return self.modes[int(n)]
        return dict(status="none", text="no transmitter listed") if int(n) in self.names else dict(status="absent", text="not in the SatNOGS DB")


class FakeTG:
    loaded = True
    def find(self, n, *names, f_hz=None): return dict(listed=True, name="SATDOS-X", how="name") if int(n) == 70003 else dict(listed=False, name="", how="")


mk = lambda n, name, f: dict(norad=n, name=name, f_min=f, f_max=f, freqs=[f])
xs = review.crosscheck([mk(61747, "2025-100A", 437.786), mk(70001, "2025-155G", 401.315), mk(70002, "GONE", 437.0),
                        mk(70003, "QUIET", 437.0), mk(70004, "2025-313AE", 436.9), mk(70005, "2025-313AF", 435.8)],
                       {}, FakeDB(), FakeTG(),
                       lambda names, our, expect=None: [dict(use_id=98423, sat_id="E", db_name="Object AF", follows=None)] if int(our) == 70005 else [])
assert xs[61747]["code"] == "ok" and xs[61747]["listed"] == "Polytech Universe-4" and "LoRa 437.786" in xs[61747]["text"], xs[61747]
assert xs[70001]["code"] == "other" and xs[70001]["listed"] == "2025-155G", xs[70001]       # "Object G" is not a name
assert xs[70002]["code"] == "decayed" and xs[70003]["code"] == "ok" and xs[70003]["listed"] == "SATDOS-X"
assert xs[70004]["code"] == "absent" and xs[70005]["code"] == "alt" and "98423" in xs[70005]["text"], xs[70005]
# live lookups unavailable: what the last Identify run saved still gives the real name and a green check
sv = review.crosscheck([dict(mk(57191, "2025-155G", 436.765), tinygs="CSTP-4.3", db_name="")], {}, None, None)[57191]
assert sv["code"] == "ok" and sv["listed"] == "CSTP-4.3" and "TinyGS" in sv["text"], sv
assert review.crosscheck([mk(1, "X", 1.0)], {}, None, None)[1]["code"] == "unknown"

import webui                                              # noqa: E402
eng = SimpleNamespace(bus=None, cfg=SimpleNamespace(log_path=os.path.join(d, "detections.jsonl")))
srv = ThreadingHTTPServer(("127.0.0.1", 0), webui.make_handler(eng, dict(lat=None, lon=None, elements=None)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
page = urllib.request.urlopen(base + "/review").read().decode()
assert "Review &amp; submit" in page and "/api/review/sats" in page
got = json.load(urllib.request.urlopen(base + "/api/review/sats"))
assert [x["norad"] for x in got] == [99999, 61747] or {x["norad"] for x in got} == {61747, 99999}
one = json.load(urllib.request.urlopen(base + "/api/review/sat?norad=61747&cand=1"))
assert one["name"] == "POLYTECH_UNIVERSE-4" and one["candidates"][0]["rank"] == 2
assert urllib.request.urlopen(base + "/api/review/csv?norad=61747").read().decode().startswith("satellite,UTC")
try:
    urllib.request.urlopen(base + "/api/review/sat?norad=abc")
    raise SystemExit("bad norad accepted")
except urllib.error.HTTPError as e:
    assert e.code == 400
srv.shutdown()

# frames of a pass that is only "probable" / "dbresolved" can never be uploaded: not counted as waiting to be sent
ident3 = [dict(ident[0], grade="dbresolved"), ident[1]]
json.dump(ident3, open(os.path.join(d, "identify-last.json"), "w"))
s3 = {x["norad"]: x for x in review.Review(d).sats()}
assert s3[61747]["unsent"] == 0 and s3[61747]["not_eligible"] == 1 and s3[61747]["sent"] == 1, s3[61747]
json.dump(ident, open(os.path.join(d, "identify-last.json"), "w"))

# the review page's tick boxes: only the ticked satellites are previewed / uploaded
import satnogs                                            # noqa: E402
ident2 = [dict(g, grade="identified", frames=[dict(t=T[1], hex="cd" * 8)]) for g in ident]
json.dump(ident2, open(os.path.join(d, "identify-last.json"), "w"))
satnogs.cached_resolver = lambda path: (lambda n, expect=None: dict(ok=True, use_id=n, sat_id="", db_name="", note=""))
job = webui.SatnogsJob()
job._namefind = lambda engine: None
assert sorted(b["our_norad"] for b in job._batches(eng, {})) == [61747, 99999]
assert [b["our_norad"] for b in job._batches(eng, {}, only=[99999])] == [99999]
assert job._batches(eng, {}, only=[]) == []
print("review OK")
