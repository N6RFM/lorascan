# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Identify summary grading, and installing an elements file from the web UI."""
import json as _j
import os
import shutil
import sys
import tempfile
import types
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import identify as I   # noqa: E402
import webui           # noqa: E402

T0 = datetime(2026, 12, 3, 22, 4, tzinfo=timezone.utc)


def grp(n, sf=8, bw=62500, f=437.16e6):
    return [dict(sf=sf, bw=bw, f_hz=f, _t=T0) for _ in range(n)]


def row(name, norad, rms, span=2000.0, A=437.1612e6):
    return dict(name=name, norad=norad, rms=rms, span=span, A=A, min_el=5, max_el=40)


assert I.grade(grp(6), [row("A", 1, 6.7), row("B", 2, 168)]) == "identified"
assert I.grade(grp(4), [row("A", 1, 99.5), row("B", 2, 354.8)]) == "probable"
assert I.grade(grp(8), [row("A", 1, 136.8), row("B", 2, 182.3)]) == "ambiguous"
assert I.grade(grp(1), [row("A", 1, 0.0)]) == "single"
assert I.grade(grp(5, 10, 125000, 400.27e6), [row("A", 1, 5.0), row("B", 2, 500)]) == "tianqi"
assert I.grade(grp(3), [row("A", 1, 5.0, span=10), row("B", 2, 500)]) == "ambiguous"   # no Doppler span
assert I.grade(grp(3), []) == "nofit"

res = []
for rows_, n, g in [([row("2025-155G", 64882, 6.7), row("S", 5, 168)], 6, "identified"),
                    ([row("2025-155G", 64882, 5.0), row("S", 5, 108)], 3, "identified"),
                    ([row("STARLINK-1", 9, 136.8), row("STARLINK-2", 8, 182)], 8, "ambiguous"),
                    ([row("LES-5", 2866, 0.0)], 1, "single")]:
    res.append(dict(rows=rows_, n=n, sf=8, bw=62500, t0=T0, t1=T0, fmid=437.16e6, grade=g, best=0))
res.append(dict(rows=[], n=5, sf=10, bw=125000, t0=T0, t1=T0, fmid=400.27e6, grade="tianqi", best=0))
txt = I.summarize(res, 23, 16928)
row55 = [l for l in txt.split("\n") if "2025-155G" in l]
assert len(row55) == 1 and " 2 " in row55[0]                      # two passes merged into one row
assert "STARLINK-1" in txt.split("WORTH A LOOK")[1] and "1 groups with a single frame" in txt
assert "1 Tianqi groups" in txt
print(txt)

# elements install: right kind replaces the file and keeps a backup, wrong kind is refused
d = tempfile.mkdtemp()
dst = os.path.join(d, "elements.txt")
shutil.copy(os.path.join(ROOT, "test", "cat.tle"), dst)
eng = types.SimpleNamespace(_elem_cache=(1.0, "x"), elements_state=lambda: dict(text="age ok"),
                            cfg=types.SimpleNamespace(log_path=os.path.join(d, "detections.jsonl")))
ident = dict(elements=dst)
new = open(os.path.join(ROOT, "test", "cat.tle"), "rb").read()
r = webui.install_elements(eng, ident, new)
assert r["ok"] and r["n"] >= 1 and os.path.exists(dst + ".bak") and eng._elem_cache == (0.0, None), r
r = webui.install_elements(eng, ident, b'[{"OBJECT_NAME":"X"}]')
assert not r["ok"] and "not TLE" in r["text"], r
r = webui.install_elements(eng, ident, b"garbage that is not tle\nat all\nreally")
assert not r["ok"], r
assert open(dst, "rb").read() == new                        # a refused file never replaces the good one
assert not [f for f in os.listdir(d) if f.startswith(".elements-")]   # temp files cleaned up
# without --elements the file goes to active.json next to the log (JSON), so TLE text is refused and JSON is installed and remembered
ident2 = dict(elements=None)
assert not webui.install_elements(eng, ident2, new)["ok"] and ident2["elements"] is None
js = _j.dumps([dict(OBJECT_NAME="OBJECT AA", OBJECT_ID="2025-313AA", EPOCH="2026-12-05T12:00:00.000000", MEAN_MOTION=15.245, ECCENTRICITY=0.0012,
                    INCLINATION=97.39, RA_OF_ASC_NODE=275.1, ARG_OF_PERICENTER=245.0, MEAN_ANOMALY=114.9, EPHEMERIS_TYPE=0,
                    CLASSIFICATION_TYPE="U", NORAD_CAT_ID=67272, ELEMENT_SET_NO=999, REV_AT_EPOCH=3000, BSTAR=0.0001,
                    MEAN_MOTION_DOT=0.0001, MEAN_MOTION_DDOT=0)]).encode()
r = webui.install_elements(eng, ident2, js)
assert r["ok"] and ident2["elements"] == os.path.join(d, "active.json") and os.path.exists(ident2["elements"]) and ".bak" not in r["text"], r
shutil.rmtree(d)

# ---- SatNOGS DB cross-check: names, LoRa listed near the frequency, promotion and demotion
import json as _json   # noqa: E402
import satnogs_db as D  # noqa: E402

SATS = [dict(norad_cat_id=64882, norad_follow_id=None, name="CSTP-4.3", sat_id="EVPS-1", status="in orbit"),
        dict(norad_cat_id=1, norad_follow_id=None, name="STARLINK-1", sat_id="S-1", status="in orbit"),
        dict(norad_cat_id=2, norad_follow_id=None, name="NOLORA", sat_id="S-2", status="in orbit"),
        dict(norad_cat_id=3, norad_follow_id=None, name="QUIET", sat_id="S-3", status="in orbit"),
        dict(norad_cat_id=98999, norad_follow_id=70000, name="TEMP", sat_id="S-4", status="in orbit"),
        dict(norad_cat_id=4, norad_follow_id=None, name="OLD", sat_id="S-5", status="in orbit")]
TXS = [dict(norad_cat_id=64882, mode="LoRa", downlink_low=436905000, status="active", alive=True),
       dict(norad_cat_id=2, mode="FM", downlink_low=437500000, status="active", alive=True),
       dict(norad_cat_id=98999, norad_follow_id=70000, mode="LoRa", downlink_low=437100000, status="active", alive=True),
       dict(norad_cat_id=4, mode="LoRa", downlink_low=437100000, status="inactive", alive=False)]
n_get = []


def fakeget(url):
    n_get.append(url)
    return SATS if "/satellites/" in url else TXS


cd = tempfile.mkdtemp()
db = D.SatnogsDB(cd, get=fakeget)
assert db.load() and db.name(64882) == ("CSTP-4.3", "EVPS-1", "in orbit")
assert db.lora_near(64882, 436.90e6)["status"] == "lora" and "436.905" in db.lora_near(64882, 436.90e6)["text"]
assert db.lora_near(64882, 437.5e6)["status"] == "other"          # LoRa listed, but 600 kHz away
assert db.lora_near(2, 437.5e6)["status"] == "other" and "FM" in db.lora_near(2, 437.5e6)["text"]
assert db.lora_near(3, 437.1e6)["status"] == "none" and db.lora_near(999, 437.1e6)["status"] == "absent"
assert db.lora_near(70000, 437.1e6)["status"] == "lora"           # found through the followed id
assert db.lora_near(4, 437.1e6)["status"] == "lora-inactive"
k = len(n_get)
assert D.SatnogsDB(cd, get=fakeget).load() and len(n_get) == k      # second run reads the cache files
assert not D.SatnogsDB(tempfile.mkdtemp(), get=lambda u: 1 / 0).load()

def R(norad, rms, A=436.905e6, span=2000.0):
    return dict(name=f"OBJ-{norad}", norad=norad, rms=rms, span=span, A=A)

def mk(rows_, g, n=5):
    return dict(rows=rows_, n=n, sf=8, bw=62500, t0=T0, t1=T0, fmid=436.9e6, grade=g, frames=[])

rs = [mk([R(64882, 6.0), R(1, 200.0)], "identified"),                # clear Doppler winner, DB lists LoRa: stays identified
      mk([R(2, 6.0, 437.5e6), R(1, 200.0)], "identified"),          # clear winner, but the DB says FM: doubtful
      mk([R(1, 120.0), R(64882, 130.0)], "ambiguous"),               # Doppler cannot separate; only 64882 has LoRa here
      mk([R(1, 120.0), R(64882, 5000.0)], "ambiguous"),              # the LoRa one fits far too badly to be promoted
      mk([R(1, 120.0), R(3, 130.0, 437.1e6)], "ambiguous")]          # nobody has LoRa here: stays ambiguous
I.annotate(rs, db)
assert [r["grade"] for r in rs] == ["identified", "unlisted", "dbresolved", "ambiguous", "ambiguous"], [r["grade"] for r in rs]
assert rs[2]["best"] == 1 and rs[0]["rows"][0]["dbname"] == "CSTP-4.3"
out = I.summarize(rs, 25, 99, ["SatNOGS DB"])
assert "CSTP-4.3" in out and "FIT IS GOOD BUT NOT LISTED" in out and "RESOLVED FROM CLOSE CALLS" in out and "SatNOGS DB checked" in out, out
assert out.index("CONFIRMED") < out.index("CSTP-4.3") < out.index("FIT IS GOOD BUT NOT LISTED")   # confirmed list comes first, name first
assert "NOT checked" in I.summarize(rs, 25, 99, [])
# without the DB nothing changes
rs2 = [mk([R(64882, 6.0), R(1, 200.0)], "identified")]
I.annotate(rs2, None)
assert rs2[0]["grade"] == "identified"

# ---- TinyGS list: parsing, Alpha-5 numbers, lookup by number and by name, and its effect on the grades
import tinygs_list as TG   # noqa: E402

TXT = """Norbi
1 46494U 20068J   26337.50000000  .00000000  00000-0  00000-0 0  9990
2 46494  97.0000 100.0000 0001000   0.0000   0.0000 15.00000000    10
CSTP 4.3
1 64882U 25155G   26337.50000000  .00000000  00000-0  00000-0 0  9990
2 64882  97.0000 100.0000 0001000   0.0000   0.0000 15.00000000    10
Alpha Five
1 A0001U 26200A   26337.50000000  .00000000  00000-0  00000-0 0  9990
2 A0001  97.0000 100.0000 0001000   0.0000   0.0000 15.00000000    10
"""
assert TG.catalog_number("A0001") == 100001 and TG.catalog_number("B2345") == 112345 and TG.catalog_number("64882") == 64882
assert TG.parse(TXT) == [("Norbi", 46494), ("CSTP 4.3", 64882), ("Alpha Five", 100001)]
tgd = tempfile.mkdtemp()
tg = TG.TinyGS(tgd, get=lambda: TXT)
assert tg.load()
assert tg.find(64882)["listed"] and tg.find(64882)["how"] == "norad" and tg.find(100001)["name"] == "Alpha Five"
assert tg.find(5, "cstp-4.3")["how"] == "name" and not tg.find(5, "XY")["listed"]
assert not TG.TinyGS(tempfile.mkdtemp(), get=lambda: 1 / 0).load()
k = []
TG.TinyGS(tgd, get=lambda: k.append(1) or TXT).load()
assert not k                                                      # cached for a day

# a Doppler winner with nothing in SatNOGS is still IDENTIFIED when TinyGS tracks it; neither list knowing it: doubtful
rs3 = [mk([R(46494, 6.0, 437.5e6), R(1, 200.0)], "identified"),      # in TinyGS only (SatNOGS has no entry)
       mk([R(3, 6.0, 437.1e6), R(1, 200.0)], "identified"),          # known to neither as LoRa
       mk([R(1, 120.0), R(46494, 130.0)], "ambiguous")]              # TinyGS rescues the ambiguous group
I.annotate(rs3, db, tg)
assert [r["grade"] for r in rs3] == ["identified", "unlisted", "dbresolved"], [r["grade"] for r in rs3]
out3 = I.summarize(rs3, 9, 9, ["SatNOGS DB", "TinyGS"])
assert "listed by TinyGS" in out3 and "Norbi" in out3 and "SatNOGS DB and TinyGS checked" in out3, out3
rs4 = [mk([R(46494, 6.0, 437.5e6), R(1, 200.0)], "identified")]
I.annotate(rs4, db, None)                                           # without TinyGS the same winner is doubtful
assert rs4[0]["grade"] == "unlisted"
# the ID list: names first, constellations flagged as not LoRa, probable split by whether the lists know it
rs5 = [mk([dict(R(57345, 20.0), name="STARLINK-6373"), R(1, 400.0)], "probable"),
       mk([dict(R(64882, 20.0), name="2025-155G"), R(1, 400.0)], "probable")]
I.annotate(rs5, db, tg)
o5 = I.summarize(rs5, 9, 9, ["SatNOGS DB", "TinyGS"])
assert "PROBABLE, NOT LISTED" in o5 and "not a LoRa satellite" in o5, o5
assert I.listed_as(dict(name="2025-313AG", dbname="Object AG", tg={})) == "2025-313AG"
assert I.listed_as(dict(name="2025-155G", dbname="CSTP-4.3", tg={})) == "CSTP-4.3"
assert I.listed_as(dict(name="2025-155G", dbname="CSTP-4.3", tg=dict(listed=True, name="CSTP-4.3 TG"))) == "CSTP-4.3 TG"
# TinyGS lists it, SatNOGS knows only a transmitter elsewhere (Grifon-2: 401.315 listed, heard at 436.8): stays
# CONFIRMED on the Doppler fit, with the frequency difference shown in the notes
db.tx[46494] = [dict(mode="FM", downlink_low=401.315e6, status="active", alive=True)]
rs6 = [mk([R(46494, 6.0, 436.815e6), R(1, 200.0)], "identified")]
I.annotate(rs6, db, tg)
assert rs6[0]["grade"] == "identified"
o6 = I.summarize(rs6, 9, 9, ["SatNOGS DB", "TinyGS"])
assert "SatNOGS has FM 401.315 only" in o6 and o6.index("CONFIRMED") < o6.index("Norbi"), o6
# a probable fit on a satellite the lists know counts as verified (CONFIRMED, flagged as a looser fit)
rs7 = [mk([R(64882, 90.0), R(1, 400.0)], "probable"), mk([R(1, 90.0), R(7, 400.0)], "probable")]
I.annotate(rs7, db, tg)
assert [r["grade"] for r in rs7] == ["identified", "unlisted"], [r["grade"] for r in rs7]
o7 = I.summarize(rs7, 9, 9, ["SatNOGS DB", "TinyGS"])
assert "looser fit, verified by the list" in o7 and o7.index("CONFIRMED") < o7.index("CSTP 4.3") < o7.index("PROBABLE, NOT LISTED"), o7
# frame layout and modem checks: a Grifon-named winner whose frames lack the Grifon header is not confirmed
GR = "8effffffff0a0601" + "00" * 8
fm, why = I.format_check(("Grifon-2",), [dict(hex="46028" + "00cffff0000"), dict(hex="4605850cffff")])
assert fm == "mismatch" and "8EFFFFFFFF0A0601" in why, (fm, why)
assert I.format_check(("Grifon-2",), [dict(hex=GR), dict(hex=GR), dict(hex="46aa")])[0] == "match"
assert I.format_check(("CSTP-4.3",), [dict(hex="46aa")]) == ("", "") and I.format_check(("Grifon-2",), []) == ("", "")
rs8 = [mk([dict(R(46494, 6.0, 436.815e6), name="Grifon-9"), R(1, 200.0)], "identified")]
rs8[0]["frames"] = [dict(t="x", hex="46aa0c")]
I.annotate(rs8, db, tg)
assert rs8[0]["grade"] == "mismatch" and rs8[0]["was"] == "identified", rs8[0]["grade"]
o8 = I.summarize(rs8, 9, 9, ["SatNOGS DB", "TinyGS"])
assert "LISTED, BUT THE FRAMES DO NOT FIT" in o8 and "8EFFFFFFFF0A0601" in o8, o8
# SatNOGS modem settings: SF/BW the transmitter states must agree with the group
assert I.modem_check(dict(db=dict(status="lora", sf=10, bw=125000.0)), 8, 62500) == "SF8 heard, SatNOGS lists SF10; BW 62.5k heard, SatNOGS lists 125k"
assert I.modem_check(dict(db=dict(status="lora", sf=None, bw=None)), 8, 62500) == "" and I.modem_check(dict(db=dict(status="other")), 8, 1) == ""
import satnogs_db as SD   # noqa: E402
assert SD._modem(dict(description="LoRa 2W 401,315 MHz SF=10 BW=125 kHz", baud=125000)) == (10, 125000.0)
assert SD._modem(dict(description="LoRa", baud=62500)) == (None, 62500.0) and SD._modem(dict(description="x")) == (None, None)
print("identify summary / elements OK")
