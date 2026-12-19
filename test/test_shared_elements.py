# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""shared_elements.py: two programs, one folder - the first downloads, the second reads, refusals hold everyone back."""
import json
import os
import sys
import tempfile
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import shared_elements as S

H = 3600.0
URL = "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json"
d = tempfile.mkdtemp()
calls = []


def good(url):
    calls.append(url)
    return b'[{"NORAD_CAT_ID": 1}]'


def refused(code):
    def f(url):
        calls.append(url)
        raise urllib.error.HTTPError(url, code, "x", {}, None)
    return f


t0 = 1_000_000.0
r = S.get_active(URL, good, "lorascan", 2.09, now=t0, d=d)                                  # empty folder: lorascan downloads
assert r["how"] == "downloaded" and len(calls) == 1 and os.path.exists(os.path.join(d, S.FILE)), r
r = S.get_active(URL, good, "groundtrack", 12, now=t0 + 5 * H, d=d)                         # groundtrack needs 12 h: reads
assert r["how"] == "shared" and r["by"] == "lorascan" and len(calls) == 1 and "lorascan" in r["msg"], r
r = S.get_active(URL, good, "lorascan", 2.09, now=t0 + 1 * H, d=d)                          # lorascan, file 1 h old: reads
assert r["how"] == "shared" and len(calls) == 1
r = S.get_active(URL, good, "lorascan", 2.09, now=t0 + 3 * H, d=d)                          # 3 h old: downloads again
assert r["how"] == "downloaded" and len(calls) == 2
r = S.get_active(URL, good, "groundtrack", 0.5, now=t0 + 3 * H + 2400, d=d)                 # wants 30 min, but asked 40 min ago: reads
assert r["how"] == "shared" and len(calls) == 2, r
assert "asked" in r["msg"] and "40 min" in r["msg"], r["msg"]
# a refusal by one program holds the other back for 24 h
t1 = t0 + 20 * H
try:
    S.get_active(URL, refused(403), "groundtrack", 12, now=t1, d=d)
    raise SystemExit("403 not raised")
except urllib.error.HTTPError:
    pass
assert len(calls) == 3
r = S.get_active(URL, good, "lorascan", 2.09, now=t1 + 6 * H, d=d)                          # 6 h later lorascan alone would retry
assert r["how"] == "shared" and "refused" in r["msg"] and len(calls) == 3, r
r = S.get_active(URL, good, "lorascan", 2.09, now=t1 + 24 * H + 60, d=d)                    # after 24 h it may
assert r["how"] == "downloaded" and len(calls) == 4 and S.info(d)["blocked_until"] == 0
# an ordinary error: 30 min wait, no 24 h block
t2 = t1 + 40 * H
try:
    S.get_active(URL, refused(500), "lorascan", 2.09, now=t2, d=d)
except urllib.error.HTTPError:
    pass
assert S.info(d)["blocked_until"] == 0
r = S.get_active(URL, good, "groundtrack", 1, now=t2 + 600, d=d)
assert r["how"] == "shared" and "failed" in r["msg"] and len(calls) == 5
# nothing to read and not allowed: Held
d2 = tempfile.mkdtemp()
try:
    S.get_active(URL, refused(403), "lorascan", 2.09, now=t0, d=d2)
except urllib.error.HTTPError:
    pass
os.remove(os.path.join(d2, S.FILE)) if os.path.exists(os.path.join(d2, S.FILE)) else None
try:
    S.get_active(URL, good, "groundtrack", 12, now=t0 + 60, d=d2)
    raise SystemExit("Held not raised")
except S.Held as e:
    assert "refused" in str(e)
# the 60 MB a day limit
d3 = tempfile.mkdtemp()
big = lambda u: b"x" * 31_000_000                                                           # noqa: E731
S.get_active(URL, big, "lorascan", 2.09, now=t0, d=d3)
S.get_active(URL, big, "lorascan", 2.09, now=t0 + 3 * H, d=d3)
r = S.get_active(URL, big, "lorascan", 2.09, now=t0 + 6 * H, d=d3)
assert r["how"] == "shared" and "MB" in r["msg"], r
assert "fetched" in S.describe(d, now=t0 + 3 * H) and S.describe(tempfile.mkdtemp()).startswith("no shared")
json.load(open(os.path.join(d, S.STATE)))                                                   # the state is valid JSON
print("shared elements OK")

# lorascan's refresh() reads what groundtrack fetched, and shares what it fetches itself
import time
import elements_src as E
omm = [dict(OBJECT_NAME="X", OBJECT_ID="2025-001A", EPOCH="2026-12-19T00:00:00", MEAN_MOTION=15.2, ECCENTRICITY=0.001, INCLINATION=97.4,
            RA_OF_ASC_NODE=10.0, ARG_OF_PERICENTER=20.0, MEAN_ANOMALY=30.0, EPHEMERIS_TYPE=0, CLASSIFICATION_TYPE="U",
            NORAD_CAT_ID=7, ELEMENT_SET_NO=1, REV_AT_EPOCH=1, BSTAR=0.0001, MEAN_MOTION_DOT=0.0, MEAN_MOTION_DDOT=0.0)]
os.environ["SATELEMENTS_DIR"] = tempfile.mkdtemp()
now = time.time()
S.get_active(URL, lambda u: json.dumps(omm).encode(), "groundtrack", 12, now=now - 1800)       # groundtrack fetched 30 min ago
net = []
E.fetch = lambda u, timeout=60: net.append(u) or b""                                          # any real download would be recorded
f = tempfile.mkdtemp()
r = E.refresh(f, now=now, pause=0)
assert r["ok"] and not net and r["rows"][0]["new"] and "groundtrack" in r["rows"][0]["msg"], r
r = E.refresh(f, now=now + 60, pause=0)                                                       # again: lorascan's own wait applies
assert not r["rows"][0]["new"] and not net
os.environ["SATELEMENTS_DIR"] = tempfile.mkdtemp()                                            # empty folder: lorascan downloads and shares
E.fetch = lambda u, timeout=60: net.append(u) or json.dumps(omm).encode()
r = E.refresh(tempfile.mkdtemp(), now=now, pause=0)
assert r["ok"] and len(net) == 1 and "shared folder" in r["rows"][0]["msg"], r
assert S.info(now=now)["by"] == "lorascan"
print("shared elements + refresh OK")

# a refusal on a single-satellite request holds everyone back; read_file never downloads
d4 = tempfile.mkdtemp()
assert S.read_file(12, d=d4) is None and S.blocked_until(d=d4) == 0
S.get_active(URL, good, "lorascan", 2.09, now=t0, d=d4)
assert S.read_file(12, now=t0 + H, d=d4) and S.read_file(12, now=t0 + 13 * H, d=d4) is None
S.note_refusal(403, "groundtrack", now=t0 + H, d=d4)
assert S.blocked_until(now=t0 + 2 * H, d=d4) == t0 + H + 24 * H and S.blocked_until(now=t0 + 30 * H, d=d4) == 0
print("shared elements: refusal notes OK")

d5 = tempfile.mkdtemp()
assert S.put_file(b"[1]", "hand", fetched=t0, d=d5) and S.info(d5, now=t0 + H)["by"] == "hand"
assert not S.put_file(b"[2]", "hand", fetched=t0 - 5, d=d5) and open(os.path.join(d5, S.FILE), "rb").read() == b"[1]"
assert S.get_active(URL, good, "groundtrack", 12, now=t0 + H, d=d5)["how"] == "shared"
print("shared elements: put_file OK")
