# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""elements_src.py: parsing the source formats, merging, the minimum wait, falling back to kept copies, and the Update button."""
import json
import os
import sys
import tempfile
import types
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import elements_src as E
import webui

ISS1 = "1 25544U 98067A   21001.50000000  .00001000  00000-0  23456-4 0  9990"
ISS2 = "2 25544  51.6400 100.0000 0005000  50.0000 310.0000 15.50000000 10001"
omm = lambda n, ep, nm="X": dict(OBJECT_NAME=nm, OBJECT_ID="2025-001A", EPOCH=ep, MEAN_MOTION=15.2, ECCENTRICITY=0.001, INCLINATION=97.4,   # noqa: E731
                                 RA_OF_ASC_NODE=10.0, ARG_OF_PERICENTER=20.0, MEAN_ANOMALY=30.0, EPHEMERIS_TYPE=0, CLASSIFICATION_TYPE="U",
                                 NORAD_CAT_ID=n, ELEMENT_SET_NO=1, REV_AT_EPOCH=1, BSTAR=0.0001, MEAN_MOTION_DOT=0.0, MEAN_MOTION_DDOT=0.0)

# formats
assert E.to_omm(json.dumps([omm(101391, "2026-12-05T01:00:00.000000", "A")]))[0]["NORAD_CAT_ID"] == 101391          # six-digit numbers survive
t3 = E.to_omm(f"ISS (ZARYA)\n{ISS1}\n{ISS2}\n")
t2 = E.to_omm(f"{ISS1}\n{ISS2}\n")
assert t3[0]["NORAD_CAT_ID"] == 25544 and t3[0]["OBJECT_NAME"] == "ISS (ZARYA)" and t2[0]["NORAD_CAT_ID"] == 25544
sn = E.to_omm(json.dumps([dict(tle0="0 ISS", tle1=ISS1, tle2=ISS2, norad_cat_id=25544)]))
assert sn[0]["OBJECT_NAME"] == "ISS", sn[0]["OBJECT_NAME"]
for bad in ("not elements at all", "[]", '{"a": 1}'):
    try:
        E.to_omm(bad)
        raise SystemExit("accepted " + repr(bad))
    except ValueError:
        pass
# merge: newest epoch wins
m = E.merge([[omm(1, "2026-12-01T00:00:00.000000", "old"), omm(2, "2026-12-05T00:00:00.000000", "b")], [omm(1, "2026-12-04T00:00:00.000000", "new")]])
assert [r["OBJECT_NAME"] for r in m] == ["new", "b"], m
# validation
assert E.clean_sources([dict(name="a", url="https://x/y", min_hours="2")])[0]["min_hours"] == 2.0
assert E.clean_sources([dict(name="c", url=E.CELESTRAK % "active", min_hours=0.1)])[0]["min_hours"] >= 2.08      # CelesTrak: never sooner than its cycle
for bad in ([dict(name="", url="https://x")], [dict(name="a", url="ftp://x")], [dict(name="a", url="https://x"), dict(name="a", url="https://y")],
            [dict(name="act", url=E.CELESTRAK % "active"), dict(name="ama", url=E.CELESTRAK % "amateur")]):   # a subset beside the Active list
    try:
        E.clean_sources(bad)
        raise SystemExit("accepted " + repr(bad))
    except ValueError:
        pass
E.clean_sources([dict(name="act", url=E.CELESTRAK % "active", enabled=False), dict(name="ama", url=E.CELESTRAK % "amateur")])   # fine when Active is off

H = 3600.0
# ---- an ordinary source: download, wait, fall back
d = tempfile.mkdtemp()
E.save_sources(d, [dict(name="TLE list", url="https://example.org/x.txt", min_hours=1), dict(name="Other", url="https://example.net/y.json", min_hours=1)])
calls = []
body = {"https://example.org/x.txt": f"ISS\n{ISS1}\n{ISS2}\n".encode(),
        "https://example.net/y.json": json.dumps([omm(101391, "2026-12-05T01:00:00.000000", "A")]).encode()}
def fetcher(url):
    calls.append(url)
    return body[url]
r = E.refresh(d, fetcher=fetcher, now=1000.0, pause=0)
assert r["ok"] and [o["NORAD_CAT_ID"] for o in r["objects"]] == [25544, 101391] and len(calls) == 2, r["text"]
r = E.refresh(d, fetcher=fetcher, now=1000.0 + 1800, pause=0)               # 30 min later: nothing is due
assert len(calls) == 2 and r["ok"] and "not again before" in r["text"], r["text"]
def refused(url):
    raise urllib.error.HTTPError(url, 500, "Server Error", {}, None)
r = E.refresh(d, fetcher=refused, now=1000.0 + 3 * H, pause=0)              # both due, both fail: the kept copies serve
assert r["ok"] and len(r["objects"]) == 2 and "download failed" in r["text"] and "kept copy" in r["text"], r["text"]
n_calls = []
def counting(url):
    n_calls.append(url)
    raise urllib.error.HTTPError(url, 500, "Server Error", {}, None)
E.refresh(d, fetcher=counting, now=1000.0 + 3 * H + 60, pause=0)           # a minute after a failure: not tried again
assert n_calls == [], n_calls
E.refresh(d, fetcher=counting, now=1000.0 + 3 * H + 40 * 60, pause=0)      # 40 min after: one more try each
assert len(n_calls) == 2, n_calls

# ---- CelesTrak: its own rules
d = tempfile.mkdtemp()
E.save_sources(d, [dict(name="CelesTrak active", url=E.CELESTRAK % "active", min_hours=2)])
big = json.dumps([omm(i, "2026-12-05T01:00:00.000000") for i in range(1, 40)]).encode()
cl = []
def celestrak(url):
    cl.append(url)
    return big
r = E.refresh(d, fetcher=celestrak, now=10_000.0, pause=0)
assert r["ok"] and len(cl) == 1
for mins in (10, 60, 124):                                                  # inside 2 h 5 min: never again, however often it is pressed
    r = E.refresh(d, fetcher=celestrak, now=10_000.0 + mins * 60, pause=0)
assert len(cl) == 1 and "not again before" in r["text"], r["text"]
r = E.refresh(d, fetcher=celestrak, now=10_000.0 + 126 * 60, pause=0)       # past it: one download
assert len(cl) == 2
# a 403 is not retried: 6 h of silence, whatever is pressed
def forbidden(url):
    cl.append(url)
    raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
t0 = 10_000.0 + 10 * H
r = E.refresh(d, fetcher=forbidden, now=t0, pause=0)
assert len(cl) == 3 and "refused (HTTP 403)" in r["text"] and r["ok"], r["text"]      # the kept copy still serves
for mins in (1, 30, 120, 300):
    E.refresh(d, fetcher=forbidden, now=t0 + mins * 60, pause=0)
assert len(cl) == 3, len(cl)                                                # five more presses, no further request
E.refresh(d, fetcher=forbidden, now=t0 + 6 * H + 60, pause=0)                # after the 6 h it may try once
assert len(cl) == 4
assert E.status(d, now=t0 + 6 * H + 120)[0]["next_in"] > 0
# one CelesTrak request per 10 minutes across sources, and the daily byte limit
d = tempfile.mkdtemp()
E.save_sources(d, [dict(name="Weather", url=E.CELESTRAK % "weather"), dict(name="Stations", url=E.CELESTRAK % "stations")])
cl2 = []
def cel2(url):
    cl2.append(url)
    return big
r = E.refresh(d, fetcher=cel2, now=50_000.0, pause=0)
assert len(cl2) == 1 and "another request to this site" in r["text"], (cl2, r["text"])
E.refresh(d, fetcher=cel2, now=50_000.0 + 11 * 60, pause=0)                  # the second goes 11 minutes later
assert len(cl2) == 2
d = tempfile.mkdtemp()
E.save_sources(d, [dict(name="Weather", url=E.CELESTRAK % "weather")])
huge = json.dumps([omm(i, "2026-12-05T01:00:00.000000", "x" * 1000) for i in range(1, 70000)]).encode()      # about 80 MB in one go
cl3 = []
def cel3(url):
    cl3.append(url)
    return huge
E.refresh(d, fetcher=cel3, now=100_000.0, pause=0)
E.refresh(d, fetcher=cel3, now=100_000.0 + 3 * H, pause=0)
assert len(cl3) == 1, len(cl3)                                              # 80 MB already today: refused for the rest of the 24 h
# a copy of the active file made by hand a few minutes ago counts as the CelesTrak download
d2 = tempfile.mkdtemp()
cur = os.path.join(d2, "active.json")
open(cur, "w").write(json.dumps([omm(7, "2026-12-05T00:00:00.000000", "mine")]))
cl4 = []
r = E.refresh(d2, existing_file=cur, fetcher=lambda u: cl4.append(u), now=os.path.getmtime(cur) + 600, pause=0)
assert cl4 == [] and r["ok"] and r["objects"][0]["NORAD_CAT_ID"] == 7 and "not again before" in r["text"], r["text"]
st = E.status(d2, now=os.path.getmtime(cur) + 600)
assert st[0]["fetched"].endswith("ago") and st[0]["next_in"] > 0

# ---- the Update button end to end (no network): installs the merge into the elements file, and does not rewrite it when nothing was due
d3 = tempfile.mkdtemp()
eng = types.SimpleNamespace(_elem_cache=(1.0, "x"), elements_state=lambda: dict(text="age ok"), cfg=types.SimpleNamespace(log_path=os.path.join(d3, "det.jsonl")))
E.save_sources(d3, [dict(name="Mine", url="https://example.org/five.json", min_hours=1)])
E.fetch = lambda url: json.dumps([omm(5, "2026-12-05T00:00:00.000000", "five")]).encode()
ident = dict(elements=None)
res = webui.update_elements(eng, ident)
assert res["ok"] and ident["elements"] == os.path.join(d3, "active.json") and "Sources:" in res["text"] and res["sources"], res
assert json.load(open(ident["elements"]))[0]["NORAD_CAT_ID"] == 5
assert len(E.list_archive(os.path.join(d3, "elements-archive"))) == 1                # a dated copy was kept for nearest-epoch fitting
mt = os.path.getmtime(ident["elements"])
res = webui.update_elements(eng, ident)                                     # pressed again at once: nothing downloaded, file untouched
assert res["ok"] and res["text"].startswith("Nothing to download yet") and os.path.getmtime(ident["elements"]) == mt, res
res = webui.update_elements(eng, dict(elements=os.path.join(d3, "e.txt")))
assert not res["ok"] and "JSON" in res["text"], res
print("elements sources OK")
