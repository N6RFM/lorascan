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

# ---- cross-check against the SatNOGS DB's own ids (fake DB; the follow filter is "unsupported" and returns everything)
DB = [dict(norad_cat_id=64882, norad_follow_id=None, name="Foo-1", names="", sat_id="AAAA-1111", status="alive", decayed=None),
      dict(norad_cat_id=98291, norad_follow_id=69794, name="HUCSat", names="", sat_id="BBBB-2222", status="alive", decayed=None),
      dict(norad_cat_id=69794, norad_follow_id=None, name="HUCSat", names="", sat_id="CCCC-3333", status="alive", decayed=None),
      dict(norad_cat_id=98999, norad_follow_id=70000, name="NewSat", names="", sat_id="DDDD-4444", status="alive", decayed=None),
      dict(norad_cat_id=555, norad_follow_id=None, name="Old", names="", sat_id="EEEE-5555", status="re-entered", decayed=None),
      dict(norad_cat_id=60001, norad_follow_id=None, name="Something-9", names="", sat_id="FFFF-6666", status="alive", decayed=None),
      dict(norad_cat_id=60002, norad_follow_id=None, name="TIANQI-18", names="", sat_id="GGGG-7777", status="alive", decayed=None)]
calls = []


def fakedb(url):
    calls.append(url)
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    if "norad_cat_id" in q:
        return [e for e in DB if e["norad_cat_id"] == int(q["norad_cat_id"][0])]
    return list(DB)


R = lambda n, expect=None: S.resolve(n, expect, get=fakedb)       # noqa: E731
assert R(64882)["use_id"] == 64882 and R(64882)["sat_id"] == "AAAA-1111" and R(64882)["ok"]
r = R(69794)                                                      # real id with its own entry: send to it, not to the temp one
assert r["ok"] and r["use_id"] == 69794 and r["sat_id"] == "CCCC-3333", r
r = R(70000)                                                      # only a temporary entry follows it: use the temporary id
assert r["ok"] and r["use_id"] == 98999 and "temporary id 98999 following 70000" in r["note"], r
assert not R(12345)["ok"] and "not in the SatNOGS DB" in R(12345)["note"]
assert not R(555)["ok"] and "decayed" in R(555)["note"]
assert not R(60001, r"tian\s*qi")["ok"] and "not what was identified" in R(60001, r"tian\s*qi")["note"]
assert R(60002, r"tian\s*qi")["ok"]
def boom(url):
    raise OSError("offline")
rb = S.resolve(1, get=boom)
assert not rb["ok"] and "could not check" in rb["note"]

# batches follow the DB's id, hold back what the DB cannot place, and never send a held-back frame
json.dump([dict(grade="identified", norad=70000, name="2026-001A", frames=[dict(t="2026-12-03T22:04:37+00:00", hex="aa")]),
           dict(grade="identified", norad=12345, name="2026-002A", frames=[dict(t="2026-12-03T22:04:37+00:00", hex="bb")]),
           dict(grade="identified", norad=64882, name="2025-155G", frames=[dict(t="2026-12-03T22:04:37+00:00", hex="cc")])],
          open(idj, "w"))
cache = os.path.join(d, "ids.json")
res = S.cached_resolver(cache, get=fakedb)
bb = S.build_batches(idj, None, set(), resolver=res)
by = {x["our_norad"]: x for x in bb}
assert by[70000]["norad"] == 98999 and by[70000]["frames"] and by[70000]["note"]
assert not by[12345]["ok"] and by[12345]["frames"] == [] and by[64882]["norad"] == 64882
txt, n = S.preview_text(bb, "N6RFM/5", 32.94, -97.13)
assert n == 2 and "98999" in txt and "Held back" in txt and "NORAD 12345" in txt, txt
sent = []
S.upload(bb, "N6RFM/5", 32.94, -97.13, os.path.join(d, "l2.jsonl"), pause=0,
         send=lambda norad, *a, **k: (sent.append(norad) or True, "ok"))
empty, n0 = S.preview_text([], "N6RFM/5", 32.94, -97.13, os.path.join(d, "nope.json"))
assert n0 == 0 and "press Identify" in empty and "Tianqi" in empty and "wait for" not in empty, empty
empty2, _ = S.preview_text([], "N6RFM/5", 32.94, -97.13, idj)
assert "no CONFIRMED satellite" in empty2, empty2
assert sorted(sent) == [64882, 98999]                              # the temporary id goes out as itself, 12345 never
n_calls = len(calls)
S.build_batches(idj, None, set(), resolver=S.cached_resolver(cache, get=fakedb))
assert len(calls) == n_calls                                       # second look comes from the cache file
# ---- a satellite the DB files under another id (temporary entry, no link to the NORAD number): offered, never automatic
import satnogs_db   # noqa: E402

class _DB:                                                          # just what name_finder reads
    sats = {98765: [dict(sat_id="AAAA", name="PROVES Electra", names="Proves-Electra", norad_cat_id=98765, norad_follow_id=None, status="alive")],
            98500: [dict(sat_id="BBBB", name="SM-3.1", names="", norad_cat_id=98500, norad_follow_id=67999, status="alive")],
            98600: [dict(sat_id="CCCC", name="Decayed One", names="", norad_cat_id=98600, norad_follow_id=None, status="re-entered")]}
nf = S.name_finder(_DB())
assert [c["use_id"] for c in nf(["PROVES_ELECTRA"], 70001)] == [98765]                # case and punctuation ignored
assert nf(["PROVES_ELECTRA"], 98765) == []                                                # never our own entry
assert nf(["Decayed One"], 1) == [] and nf(["nothing"], 1)  == []
assert nf(["SM-3.1"], 67276)[0]["follows"] == 67999                                      # follows another number: not offered below
notfound = lambda norad, expect=None: dict(ok=False, use_id=None, sat_id="", db_name="", note="not in the SatNOGS DB under this NORAD id")
ij = os.path.join(d, "alt.json")
json.dump([dict(grade="identified", norad=70001, name="PROVES-ELECTRA", tinygs="PROVES_Electra", db_name="",
                frames=[dict(t="2026-12-04T15:21:10.500Z", hex="aa55"), dict(t="2026-12-04T15:22:10.500Z", hex="bb66")]),
           dict(grade="identified", norad=67276, name="2025-313AE", tinygs="SM-3.1", db_name="",
                frames=[dict(t="2026-12-05T04:26:10.500Z", hex="cc77")])], open(ij, "w"))
b0 = S.build_batches(ij, None, set(), resolver=notfound, namefind=nf)
by0 = {x["our_norad"]: x for x in b0}
assert not by0[70001]["ok"] and by0[70001]["frames"] == [] and by0[70001]["alt_frames"] == 2 and by0[70001]["alts"][0]["use_id"] == 98765
assert not by0[67276]["ok"] and not by0[67276]["alts"] and by0[67276]["alt_other"] == 1      # follows a different NORAD: never offered
ch = S.alt_choices(b0)
assert [(c["our_norad"], c["use_id"], c["n"]) for c in ch] == [(70001, 98765, 2)], ch
txt0, n0 = S.preview_text(b0, "N6RFM/5", 32.94, -97.13)
assert n0 == 0 and "id 98765" in txt0 and "in its box below" in txt0 and "follow a different NORAD" in txt0, txt0
b1 = S.build_batches(ij, None, set(), resolver=notfound, namefind=nf, alt={"70001": 98765})
by1 = {x["our_norad"]: x for x in b1}
assert by1[70001]["ok"] and by1[70001]["norad"] == 98765 and len(by1[70001]["frames"]) == 2 and "your choice" in by1[70001]["note"], by1[70001]
assert not by1[67276]["ok"]
b2 = S.build_batches(ij, None, set(), resolver=notfound, namefind=nf, alt={"70001": 11111})   # an id the DB did not offer is ignored
assert not {x["our_norad"]: x for x in b2}[70001]["ok"]
# the user types a SatNOGS id for a satellite the DB does not link (also one with no name match at all: 67276)
known = {98290: dict(ok=True, use_id=98290, sat_id="EEEE", db_name="PROVES - Electra", note=""),
         98290 + 1: dict(ok=False, use_id=98291, sat_id="", db_name="", note="the SatNOGS DB lists it as decayed / re-entered")}
res_force = lambda norad, expect=None: known.get(int(norad), dict(ok=False, use_id=None, sat_id="", db_name="", note="not in the SatNOGS DB under this NORAD id"))
def res_all(norad, expect=None):
    return res_force(norad) if int(norad) in known else notfound(norad)
b3 = S.build_batches(ij, None, set(), resolver=res_all, namefind=nf, force={"67276": 98290, "70001": "98291"})
by3 = {x["our_norad"]: x for x in b3}
assert by3[67276]["ok"] and by3[67276]["norad"] == 98290 and by3[67276]["forced"] == 98290 and len(by3[67276]["frames"]) == 1, by3[67276]
assert "PROVES - Electra" in by3[67276]["note"] and "no link to NORAD 67276" in by3[67276]["note"]
assert not by3[70001]["ok"] and "asked for SatNOGS id 98291" in by3[70001]["reason"] and "decayed" in by3[70001]["reason"], by3[70001]
b4 = S.build_batches(ij, None, set(), resolver=res_all, namefind=nf, force={"67276": 55555})        # an id the DB does not have
assert not {x["our_norad"]: x for x in b4}[67276]["ok"] and "asked for SatNOGS id 55555" in {x["our_norad"]: x for x in b4}[67276]["reason"]
hb = {h["our_norad"]: h for h in S.held_back(b3)}
assert hb[67276]["forced"] == 98290 and hb[67276]["frames"] == 1 and hb[70001]["forced"] is None and hb[70001]["cand"]["use_id"] == 98765, hb
b5 = S.build_batches(ij, None, set(), resolver=res_all, namefind=nf, force={"67276": "abc"})        # not a number: ignored
assert not {x["our_norad"]: x for x in b5}[67276]["ok"]
sent2 = []
S.upload([x for x in b1 if x["ok"]], "N6RFM/5", 32.94, -97.13, os.path.join(d, "l3.jsonl"), pause=0,
         send=lambda norad, *a, **k: (sent2.append(norad) or True, "ok"))
assert sent2 == [98765, 98765]
# the same through the web job: the preview offers it, the upload sends it only with the user's choice
import shutil, types, webui   # noqa: E402
sj = webui.SatnogsJob()
eng = types.SimpleNamespace(cfg=types.SimpleNamespace(log_path=os.path.join(d, "det.jsonl")))
shutil.copy(ij, os.path.join(d, "identify-last.json"))
real_cr, real_up = S.cached_resolver, S.upload
S.cached_resolver = lambda *a, **k: notfound
sj._namefind = lambda e: nf
ident = dict(lat=32.94, lon=-97.13, callsign="N6RFM/5")
pv = sj.preview(eng, ident, "N6RFM/5")
assert pv["ok"] and pv["n"] == 0 and pv["alts"] and pv["alts"][0]["use_id"] == 98765, pv
seen = []
S.upload = lambda batches, *a, **k: (seen.append([(x["norad"], len(x["frames"])) for x in batches if x["frames"]]) or dict(sent=2, failed=0, stopped=False, errors=[], total=2))
r = sj.start(eng, ident, "N6RFM/5")                                  # nothing chosen: nothing to send
assert not r["ok"] and not seen, r
r = sj.start(eng, ident, "N6RFM/5", {"70001": 98765})
assert r["ok"], r
sj.thread.join(5)
assert seen == [[(98765, 2)]], seen
S.cached_resolver, S.upload = real_cr, real_up
# after an upload everything is "uploaded earlier": say so, not "no positively identified satellites"
alldone = [dict(norad=64882, our_norad=64882, name="2025-155G", how="Doppler fit", frames=[], skipped=14, sat_id="X",
                db_name="CSTP-4.3", note="", ok=True, reason="", alts=[], alt_frames=0, alt_other=0)]
td, nd = S.preview_text(alldone, "N6RFM/5", 32.94, -97.13)
assert nd == 0 and "Nothing new to send: all 14 frame(s)" in td and "no positively identified" not in td and "uploaded" in td, td
alldone[0]["frames"] = [("2026-12-05T01:00:00.000Z", "aa")]
tn, nn = S.preview_text(alldone, "N6RFM/5", 32.94, -97.13)
assert nn == 1 and "1 new frame(s)" in tn and "14 frame(s) were uploaded earlier" in tn, tn
print("satnogs OK")
