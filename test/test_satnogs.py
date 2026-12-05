# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""SatNOGS DB upload: callsign check, what is offered, request format (against a local fake server), no double sends."""
import json
import os
import sys
import tempfile
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import satnogs as S          # noqa: E402
import tianqi_id as T        # noqa: E402

# callsigns
assert S.check_callsign("n6rfm/5") == "N6RFM/5" and S.check_callsign("W1AW") == "W1AW"
for bad in ("", "hello world", "N6RFM/", "12345", "N6RFM/TOOLONGSUFFIX"):
    try:
        S.check_callsign(bad)
        raise SystemExit("accepted " + bad)
    except ValueError:
        pass
assert S.fmt_lonlat(32.94, -97.13) == ("97.13000W", "32.94000N") and S.fmt_lonlat(-33.9, 151.2) == ("151.20000E", "33.90000S")
assert S.fmt_time("2026-12-05T01:17:40.5+00:00") == "2026-12-05T01:17:40.500Z"

# what is offered: only IDENTIFIED groups, plus Tianqi named on two passes
d = tempfile.mkdtemp()
idj = os.path.join(d, "identify-last.json")
json.dump([dict(grade="identified", norad=64882, name="2025-155G", frames=[dict(t="2026-12-03T22:04:37+00:00", hex="AABB"),
                                                                      dict(t="2026-12-03T22:08:01+00:00", hex="CCDD")]),
           dict(grade="probable", norad=1, name="MAYBE-SAT", frames=[dict(t="2026-12-03T22:04:37+00:00", hex="00")])],
          open(idj, "w"))


class Fake(T.Tianqi):
    def __init__(self):
        super().__init__()
        self._tq = {18: []}
        self._nor = {18: [60001]}
        self.table = {1000: {18}, 8000: {18}}

    def above(self, t):
        return self.table.get(round(t))


tq = Fake()
fr = bytes.fromhex("ebfa2810c9ec341230").ljust(100, b"\0")
tq.add(fr, 1000.0)
assert tq.confirmed() == []                                  # one pass is not enough
tq.add(bytes.fromhex("ebfb2810ca061a123000").ljust(100, b"\0"), 8000.0)
assert [c["norad"] for c in tq.confirmed()] == [60001]
b = S.build_batches(idj, tq, set())
assert [x["norad"] for x in b] == [64882, 60001] or [x["norad"] for x in b] == [60001, 64882]
assert all(x["norad"] != 1 for x in b)                       # PROBABLE is never offered
text, n = S.preview_text(b, "N6RFM/5", 32.94, -97.13)
assert n == 4 and "N6RFM/5" in text and "97.13000W" in text

# the real request, against a local server
got = []


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        got.append((self.path, self.headers["Content-Type"], urllib.parse.parse_qs(body)))
        self.send_response(400 if len(got) == 3 else 201)
        self.end_headers()
        self.wfile.write(b'{"detail":"bad frame"}' if len(got) == 3 else b"")

    def log_message(self, *a):
        pass


srv = HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_port}/api/telemetry/"
led = os.path.join(d, "ledger.jsonl")
r = S.upload(b, "N6RFM/5", 32.94, -97.13, led, pause=0, url=url)
assert r["sent"] == 3 and r["failed"] == 1 and not r["stopped"] and "bad frame" in r["errors"][0], r
path, ctype, q = got[0]
assert path == "/api/telemetry/" and ctype == "application/x-www-form-urlencoded"
assert q["source"] == ["N6RFM/5"] and q["locator"] == ["longLat"] and q["longitude"] == ["97.13000W"] \
    and q["latitude"] == ["32.94000N"] and q["timestamp"][0].endswith("Z") and q["frame"][0] == q["frame"][0].lower() \
    and q["version"][0].startswith("lorascan "), q

# sent frames are never offered again; the failed one still is
keys = S.load_ledger(led)
assert len(keys) == 3
b2 = S.build_batches(idj, tq, keys)
assert sum(len(x["frames"]) for x in b2) == 1 and sum(x["skipped"] for x in b2) == 3

# repeated failures stop the upload
r = S.upload(b2 * 6, "N6RFM/5", 32.94, -97.13, led, pause=0, send=lambda *a, **k: (False, "HTTP 500"))
assert r["stopped"] and r["failed"] == S.MAX_FAILS_IN_A_ROW
srv.shutdown()
print("satnogs OK")
