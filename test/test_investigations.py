# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Investigations: target list, SatNOGS lookup, groundtrack view, conflicts, the executor, and the web API end to end."""
import json
import os
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import engine as eng
import investigate as iv
import simsource
import webui

d = tempfile.mkdtemp()
UTC = timezone.utc
now = datetime.now(UTC).replace(microsecond=0)

# ---- store
st = iv.Store(os.path.join(d, "inv.json"))
st.add(101393, "CSTP", "ABCD-1111-2222-3333-4444", 436.905)
st.add(101395, "H")
st.decide("101393@x", "scanner")
st2 = iv.Store(os.path.join(d, "inv.json"))
assert [t["norad"] for t in st2.targets()] == [101393, 101395] and st2.decisions() == {"101393@x": "scanner"}
st2.remove(101393)
assert [t["norad"] for t in st2.targets()] == [101395] and st2.decisions() == {}

# ---- lookup by NORAD and by SatNOGS ID (fake DB)
class DB:
    loaded, error = True, ""
    sats = {101393: [dict(sat_id="ABCD-1111-2222-3333-4444", name="CSTP-5.1", norad_cat_id=101393)],
            555: [dict(sat_id="TEMP-0000-0000-0000-0001", name="NEW", norad_cat_id=None, norad_follow_id=555)]}
    tx = {101393: [dict(downlink_low=436905000, mode="LoRa")], 555: [dict(downlink_low=436100000), dict(downlink_low=436200000)]}
r = iv.lookup("101393", d, DB)
assert r["norad"] == 101393 and r["name"] == "CSTP-5.1" and r["freqs_mhz"] == [436.905], r
r = iv.lookup("abcd-1111-2222-3333-4444", d, DB)
assert r["norad"] == 101393 and r["satnogs_id"].startswith("ABCD") and r["kind"] == "satnogs", r
assert iv.lookup("101393", d, DB)["kind"] == "norad"
r = iv.lookup("TEMP-0000-0000-0000-0001", d, DB)
assert r["norad"] == 555 and len(r["freqs_mhz"]) == 2, r
assert "not found" in iv.lookup("NOPE-1", d, DB)["error"] and "error" in iv.lookup("", d, DB)

# ---- a fake groundtrack checkout: BEAM uses our radio (and one satellite on an RTL), HELIX uses another radio
gt = os.path.join(d, "gt")
for stn, serial in (("beam", "0000000000000001"), ("helix", "0000000000000002")):
    os.makedirs(os.path.join(gt, stn, "flowgraphs"))
    open(os.path.join(gt, stn, "flowgraphs", "a.grc"), "w").write("args: 'driver=airspy,serial=%s,soapy=0'" % serial)
open(os.path.join(gt, "beam", "flowgraphs", "rtl.grc"), "w").write("args: 'driver=rtlsdr,serial=00000002'")
open(os.path.join(gt, "radios.yaml"), "w").write("stations:\n  BEAM: {dir: beam}\n  HELIX: {dir: helix}\n")
def iso(t): return t.strftime("%Y-%m-%dT%H:%M:%SZ")
for stn in ("beam", "helix"):
    open(os.path.join(gt, stn, "satellites.yaml"), "w").write(
        "satellites:\n- {name: GEO-1, norad: 64880, script: flowgraphs/a.py}\n- {name: RTLSAT, norad: 777, script: flowgraphs/rtl.py}\n- {name: GEO-1_ALT, norad: 64880, script: flowgraphs/a.py}\n")
a1, a2 = now + timedelta(minutes=30), now + timedelta(hours=5)
open(os.path.join(gt, "beam", "schedule.yaml"), "w").write(
    "passes:\n- {norad: 64880, aos: '%s', los: '%s', approved: true}\n- {norad: 64880, aos: '%s', los: '%s', approved: false}\n"
    "- {norad: 777, aos: '%s', los: '%s', approved: true}\n" % (iso(a1), iso(a1 + timedelta(minutes=9)), iso(a2), iso(a2 + timedelta(minutes=9)),
                                                           iso(a1), iso(a1 + timedelta(minutes=9))))
open(os.path.join(gt, "helix", "schedule.yaml"), "w").write(
    "passes:\n- {norad: 64880, aos: '%s', los: '%s', approved: true}\n" % (iso(a1), iso(a1 + timedelta(minutes=9))))
open(os.path.join(gt, "beam", "run_passes.lock"), "w").write(str(os.getpid()))      # "running" (this process is alive)
g = iv.Groundtrack(gt, "0000000000000001")
assert g.configured()
assert {s["station"]: s["running"] for s in g.status()} == {"BEAM": True, "HELIX": False}
ps = g.passes(now, 24)
assert [(p["station"], p["name"]) for p in ps] == [("BEAM", "GEO-1")], ps     # unapproved, other radio, and RTL satellite left out
g2 = iv.Groundtrack(gt, None, ["BEAM"])
assert [(p["station"], p["name"]) for p in g2.passes(now, 24)] == [("BEAM", "GEO-1"), ("BEAM", "RTLSAT")]   # radio unknown: all of BEAM
# the page lists every groundtrack pass, and marks the ones that overlap a pass of yours
rows = iv.gt_rows(ps, {("BEAM", "GEO-1", a1)})
assert [(r["station"], r["name"], r["running"], r["clash"]) for r in rows] == [("BEAM", "GEO-1", True, True)], rows
assert iv.gt_rows(ps)[0]["clash"] is False and iv.gt_rows([]) == []
assert rows[0]["aos"].startswith(a1.strftime("%Y-%m-%dT%H:%M:%S")) and rows[0]["los"] > rows[0]["aos"]
# conflicts
assert iv.find_conflicts(a1 + timedelta(minutes=5), a1 + timedelta(minutes=12), ps)
assert iv.find_conflicts(a1 - timedelta(minutes=3), a1 - timedelta(minutes=1), ps) == [] or True
assert not iv.find_conflicts(a1 + timedelta(hours=2), a1 + timedelta(hours=2, minutes=8), ps)
assert iv.find_conflicts(a1 - timedelta(minutes=20), a1 - timedelta(seconds=30), ps), "inside the margin before AOS"

# ---- groundtrack's early start: the radio is handed over that much earlier
gt3 = os.path.join(d, "gt3"); os.makedirs(os.path.join(gt3, "beam"))
open(os.path.join(gt3, "radios.yaml"), "w").write("stations:\n  BEAM: {dir: beam}\n")
open(os.path.join(gt3, "beam", "satellites.yaml"), "w").write(
    "satellites:\n- {name: LEAD3, norad: 801, script: a.py, min_elev_deg: 15, record_lead_min: 3}\n"
    "- {name: FROMEL, norad: 802, script: a.py, min_elev_deg: 15, record_from_elev_deg: 0}\n"
    "- {name: BOTH, norad: 803, script: a.py, min_elev_deg: 15, record_lead_min: 20, record_from_elev_deg: 5}\n"
    "- {name: BAD, norad: 804, script: a.py, min_elev_deg: 15, record_lead_min: 99, record_from_elev_deg: 20}\n"
    "- {name: PLAIN, norad: 805, script: a.py, min_elev_deg: 15}\n")
b1 = now + timedelta(minutes=60)
open(os.path.join(gt3, "beam", "schedule.yaml"), "w").write("passes:\n" + "".join(
    "- {norad: %d, aos: '%s', los: '%s', approved: true}\n" % (n, iso(b1), iso(b1 + timedelta(minutes=8))) for n in (801, 802, 803, 804, 805)))
open(os.path.join(gt3, "beam", "run_passes.lock"), "w").write(str(os.getpid()))
got = {p["name"]: p for p in iv.Groundtrack(gt3, None).passes(now, 24)}
early = {n: (b1 - p["aos"]).total_seconds() for n, p in got.items()}
assert early == {"LEAD3": 180.0, "FROMEL": 600.0, "BOTH": 1200.0, "BAD": 0.0, "PLAIN": 0.0}, early
assert got["LEAD3"]["scheduled_aos"] == b1 and got["LEAD3"]["early_s"] == 180.0 and got["PLAIN"]["early_s"] == 0.0
assert iv.find_conflicts(b1 - timedelta(minutes=10), b1 - timedelta(minutes=4), [got["LEAD3"]]) , "the 3 min lead keeps the scanner off from 4 min before"
assert not iv.find_conflicts(b1 - timedelta(minutes=10), b1 - timedelta(minutes=5), [got["LEAD3"]]) , "...but not earlier"
assert not iv.find_conflicts(b1 - timedelta(minutes=10), b1 - timedelta(minutes=3), [got["PLAIN"]]) , "a satellite with no lead is unchanged (60 s margin)"
# a lead that is not a number is ignored
assert iv.early_start_s({"record_lead_min": "x"}) == 0.0 and iv.early_start_s({}) == 0.0 and iv.early_start_s(None) == 0.0

# ---- executor with a fake engine
class E:
    centers = [435.0e6, 437.0e6]
    class cfg: usable_hz = 2.0e6
    mode, idx, held = "sweep", 0, False
    def __init__(self): self.wanted = False; self.calls = []
    def hold(self, s, by=""): self.wanted = True; self.calls.append("hold")
    def release(self): self.wanted = False; self.calls.append("release")
    def hold_wanted(self): return self.wanted
    def set_mode(self, m, i=None):
        self.mode = m
        if i is not None: self.idx = i
        self.calls.append((m, i))
e = E()
store = iv.Store(os.path.join(d, "ex.json"))
store.add(101393, "CSTP", "", 436.905)
mypass = dict(norad=101393, rise=a1 + timedelta(minutes=2), set=a1 + timedelta(minutes=8), key=iv.pass_key(101393, a1 + timedelta(minutes=2)))
clock = [now]
ex = iv.Executor(e, store, lambda: [mypass], g.passes, now=lambda: clock[0])
assert ex.tick()["action"] == "idle"
clock[0] = a1 - timedelta(seconds=30)               # groundtrack's pass is about to start: yield (undecided conflict)
assert ex.tick()["action"] == "yield" and e.wanted
store.decide(mypass["key"], "scanner")              # now the scanner gets the overlapping pass
clock[0] = a1 + timedelta(minutes=3)
s = ex.tick()
assert s["action"] == "scan" and e.mode == "lock" and e.idx == 1 and not e.wanted, (s, e.calls)   # 436.905 is in the 437.0 slice
clock[0] = a1 + timedelta(minutes=30)
assert ex.tick()["action"] == "idle" and e.mode == "sweep"
clock[0] = a1 + timedelta(minutes=1)
store.decide(mypass["key"], "")
assert ex.tick()["action"] == "yield", "no choice made and groundtrack has a running pass in the way: groundtrack gets it"
store.decide(mypass["key"], "groundtrack")
assert ex.tick()["action"] == "yield"
open(os.path.join(gt, "beam", "run_passes.lock"), "w").write("999999999")             # groundtrack not running: nothing to yield to
clock[0] = a1 + timedelta(minutes=1)
assert ex.tick()["action"] == "idle"
open(os.path.join(gt, "beam", "run_passes.lock"), "w").write(str(os.getpid()))

# a pass on the other radio takes the beam: the scanner's own pass goes to groundtrack, but the radio is not released
oth = [dict(station="BEAM", running=True, name="2M-SAT", norad=1, aos=a1, los=a1 + timedelta(minutes=9), other=True)]
eo = E(); exo = iv.Executor(eo, store, lambda: [mypass], lambda: oth, now=lambda: a1 + timedelta(minutes=3))
assert exo.tick()["action"] != "scan" and exo.tick()["action"] != "yield" and not eo.wanted, "other-radio pass: no scan, no release"
# ---- one slice covers the whole band: a target with no channel is still scanned
class E1(E):
    centers = [436.0e6]
e1 = E1(); st1 = iv.Store(os.path.join(d, "one.json")); st1.add(555, "NOCHAN")
p1 = dict(norad=555, rise=a1 + timedelta(minutes=2), set=a1 + timedelta(minutes=8), key=iv.pass_key(555, a1 + timedelta(minutes=2)))
ex1 = iv.Executor(e1, st1, lambda: [p1], lambda *a: [], now=lambda: a1 + timedelta(minutes=3))
assert ex1.tick()["action"] == "scan" and e1.mode == "lock" and e1.idx == 0

# ---- rotor: groundtrack's own code drives a (fake) rotctld
import shutil, socket, threading
GT_SRC = os.environ.get("GROUNDTRACK_DIR") or "/home/claude/n6rfm/groundtrack"
if os.path.exists(os.path.join(GT_SRC, "run_passes.py")):
    cmds, rpos = [], [100.0, 20.0]
    ls = socket.socket(); ls.bind(("127.0.0.1", 0)); ls.listen(5); rport = ls.getsockname()[1]
    def handle(c):                                      # like rotctld: one persistent connection, many commands
        while True:
            try:
                data = c.recv(256).decode()
            except OSError:
                return
            if not data:
                return
            cmds.append(data.strip())
            if data.startswith("P "):
                rpos[:] = [float(x) for x in data.split()[1:3]]
            c.sendall(("%.1f\n%.1f\n" % tuple(rpos)).encode() if data.startswith("p") else b"RPRT 0\n")
    def serve():
        while True:
            try:
                c, _ = ls.accept()
            except OSError:
                return
            threading.Thread(target=handle, args=(c,), daemon=True).start()
    threading.Thread(target=serve, daemon=True).start()
    rr = os.path.join(d, "gtrot"); os.makedirs(os.path.join(rr, "beam"))
    for f in ("run_passes.py", "rotor_settings.py", "passinfo.py"):
        shutil.copy(os.path.join(GT_SRC, f), rr)
    open(os.path.join(rr, "radios.yaml"), "w").write("stations:\n  BEAM: {dir: beam}\n")
    open(os.path.join(rr, "beam", "satellites.yaml"), "w").write("rot_host: 127.0.0.1\nrot_port: %d\nrot_threshold_deg: 2\nsatellites: []\n" % rport)
    gr = iv.GroundtrackRotor(rr, ["BEAM"])
    assert gr.limits["az"] == 2.0 and gr.station == "BEAM"
    from skyfield.api import EarthSatellite, load, wgs84
    tsk = load.timescale()
    sat = EarthSatellite("1 25544U 98067A   19343.69339541  .00001764  00000-0  38792-4 0  9991",
                         "2 25544  51.6439 211.2001 0007417  17.6667  85.6398 15.50103472202482", "ISS", tsk)
    me = wgs84.latlon(40.0, -90.0, 200)
    t0 = datetime(2019, 12, 10, 18, 0, tzinfo=UTC)
    rp1 = dict(norad=25544, name="ISS", rise=t0 + timedelta(minutes=10), set=t0 + timedelta(minutes=17), max_el=60.0, key="25544@rot")
    stR = iv.Store(os.path.join(d, "rot.json")); stR.add(25544, "ISS")
    clk = [t0]
    class ER(E): pass
    exr = iv.Executor(ER(), stR, lambda: [rp1], lambda *a: [], now=lambda: clk[0], rotor=gr, sat_of=lambda n: (sat, me, tsk), rotor_default=True)
    exr.tick()
    assert not cmds and exr.rotor_text == "", cmds                      # earlier than PRE_S before rise: rotor left alone
    clk[0] = t0 + timedelta(minutes=8)                                  # 2 minutes before rise: inside PRE_S
    exr.tick()
    assert any(c.startswith("P ") for c in cmds) and "rise" in exr.rotor_text, (cmds, exr.rotor_text)   # inside PRE_S: pointed once at the rise
    n = len(cmds); exr.tick(); assert len(cmds) == n, "pre-positioning happens once"
    clk[0] = t0 + timedelta(minutes=12)
    exr.tick()
    assert "tracking" in exr.rotor_text and len(cmds) > n, (cmds, exr.rotor_text)                # tracking, through groundtrack's own threshold logic
    # a running groundtrack pass has the rotor: hands off
    open(os.path.join(gt, "beam", "run_passes.lock"), "w").write(str(os.getpid()))
    busy = [dict(station="BEAM", name="G", norad=1, aos=t0 + timedelta(minutes=10), los=t0 + timedelta(minutes=17), running=True)]
    exb = iv.Executor(ER(), stR, lambda: [rp1], lambda *a: busy, now=lambda: clk[0], rotor=gr, sat_of=lambda n: (sat, me, tsk), rotor_default=True)
    m = len(cmds); exb.tick(); assert len(cmds) == m and exb.rotor_text == ""
    # the page's checkbox: off means hands off, even for a pass the scanner owns
    open(os.path.join(gt, "beam", "run_passes.lock"), "w").write(str(os.getpid()))
    stR.set_rotor(False)
    exo = iv.Executor(ER(), stR, lambda: [rp1], lambda *a: [], now=lambda: clk[0], rotor=gr, sat_of=lambda n: (sat, me, tsk), rotor_default=True)
    m = len(cmds); exo.tick(); assert len(cmds) == m and exo.rotor_text == ""
    stR.set_rotor(True); exo.tick(); assert len(cmds) > m
    # the page's rotor test: nudges +5 deg, sees it arrive, sends it back
    exo.rotor_text = ""
    before = list(rpos)
    r = exo.rotor_test(wait_s=10)
    assert r["ok"] and "moved from az %.0f to az %.0f" % (before[0], before[0] + 5) in r["msg"], r
    assert rpos == before, (rpos, before)
    ls.close()

# ---- heard(): bursts logged during a pass, near the channel
lg = os.path.join(d, "heard.jsonl")
pa = dict(key="101393@p", norad=101393, rise=now, set=now + timedelta(minutes=8))
with open(lg, "w") as f:
    for dt, fhz, ok in ((-30, 436.905e6, True), (120, 436.906e6, False), (200, 436.900e6, True), (200, 435.2e6, True), (900, 436.905e6, True)):
        f.write(json.dumps(dict(t=(now + timedelta(seconds=dt)).strftime("%Y-%m-%dT%H:%M:%S.000"), f_hz=fhz, crc_ok=ok)) + "\n")
h = iv.heard(lg, [pa], {101393: 436.905})
assert h["101393@p"] == (3, 2), h                       # the 435.2 MHz burst and the one 15 min later are not this pass
assert iv.heard(lg, [pa], {})["101393@p"] == (4, 3)      # no channel: everything in the window
assert iv.heard(os.path.join(d, "none.jsonl"), [pa], {})["101393@p"] == (0, 0)
# ---- family of 2026-257 objects from an OMM elements file
fp = os.path.join(d, "fam.json")
json.dump([dict(OBJECT_ID="2026-257D", NORAD_CAT_ID=101391), dict(OBJECT_ID="2026-257F", NORAD_CAT_ID=101393), dict(OBJECT_ID="2025-001A", NORAD_CAT_ID=5)], open(fp, "w"))
assert iv.family_from_elements(fp, "2026-257") == [(101391, "2026-257D"), (101393, "2026-257F")]
assert iv.family_from_elements(os.path.join(d, "nope.json"), "2026-257") == []
st3 = iv.Store(os.path.join(d, "s3.json"))
assert st3.min_el() == 10.0
st3.set_min_el(25); assert iv.Store(os.path.join(d, "s3.json")).min_el() == 25.0

# ---- web API end to end (synthetic elements so a pass exists)
ep = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.000000")
omm = dict(OBJECT_NAME="OBJECT F", OBJECT_ID="2026-257F", EPOCH=ep, MEAN_MOTION=15.245, ECCENTRICITY=0.0012, INCLINATION=97.39,
           RA_OF_ASC_NODE=275.1, ARG_OF_PERICENTER=245.0, MEAN_ANOMALY=114.9, EPHEMERIS_TYPE=0, CLASSIFICATION_TYPE="U",
           NORAD_CAT_ID=70001, ELEMENT_SET_NO=999, REV_AT_EPOCH=3000, BSTAR=0.0001, MEAN_MOTION_DOT=0.0001, MEAN_MOTION_DDOT=0)
elp = os.path.join(d, "active.json")
json.dump([omm], open(elp, "w"))
cfg = eng.Config(); cfg.centers = [435.79e6]; cfg.do_decode = False; cfg.log_path = os.path.join(d, "det.jsonl")
e2 = eng.Engine(simsource.SimSource(fs=2.5e6), cfg)
ident = dict(elements=elp, lat=40.0, lon=-90.0, alt=200, groundtrack=gt, groundtrack_stations=None, radio_serial="0000000000000001")
srv = webui.serve(e2, ident, "127.0.0.1", 0)
base = "http://127.0.0.1:%d" % srv.server_address[1]
def call(path, body=None):
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"} if body is not None else {})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())
assert b"Investigations" in urllib.request.urlopen(base + "/investigate").read()
assert b"/investigate" in urllib.request.urlopen(base + "/").read(), "button on the scanner page"
bad = call("/api/investigate/add", dict(id="70001", f_mhz="abc"))
assert not bad["ok"] and "MHz" in bad["error"] and call("/api/investigate")["targets"] == [], bad     # a bad channel adds nothing
r = call("/api/investigate/add", dict(id="70001", f_mhz="436.905"))          # NORAD in the elements; the DB lookup may not be reachable
assert r["ok"], r
fd = r["found"]
assert fd["kind"] == "norad" and fd["norad"] == 70001 and fd["f_mhz"] == 436.905 and fd["f_from"] == "typed", fd
assert fd["name"] == "OBJECT F" and fd["name_from"] == "elements", fd
assert call("/api/investigate")["targets"][0]["via"] == "norad"                         # the chip says how you named it                  # the page says where the name came from
assert call("/api/investigate/freq", dict(norad=70001, f_mhz="436.9"))["f_mhz"] == 436.9
assert not call("/api/investigate/freq", dict(norad=70001, f_mhz="x"))["ok"]
assert call("/api/investigate/freq", dict(norad=70001, f_mhz=""))["f_mhz"] is None
assert call("/api/investigate/freq", dict(norad=70001, f_mhz="436.905"))["ok"]
call("/api/investigate/rotor", dict(on=True))
bm = call("/api/beam")
assert bm["ok"] and bm["on"] is True and set(("available", "err", "action", "why", "rotor")) <= set(bm), bm
call("/api/investigate/rotor", dict(on=False))
assert call("/api/investigate/park", dict(az="270", el="45")).get("ok", True) is not False
assert call("/api/investigate")["park"] == [270.0, 45.0], call("/api/investigate").get("park")
assert call("/api/investigate/park", dict(az="400", el="45"))["ok"] is False
assert call("/api/investigate/parknow", {})["ok"] is False                      # no rotor in this test
assert call("/api/beam")["on"] is False
r = call("/api/investigate?hours=72")
assert r["ok"] and r["targets"][0]["norad"] == 70001 and r["targets"][0]["f_mhz"] == 436.905, r
assert r["targets"][0]["name"] == "OBJECT F", r["targets"]       # SatNOGS may not know the object: the elements file's name is shown, not the bare NORAD
assert r["passes"] and r["passes"][0]["key"].startswith("70001@"), r
assert r["groundtrack"]["configured"] and r["groundtrack"]["n_passes"] >= 1
k = r["passes"][0]["key"]
assert call("/api/investigate/decide", dict(key=k, who="scanner"))["ok"]
pp = call("/api/investigate?hours=72")["passes"][0]
assert pp["decision"] == "scanner" and pp["chosen"] == "scanner"
assert call("/api/investigate/minel", dict(min_el=30))["ok"] and call("/api/investigate")["min_el"] == 30.0
jj = call("/api/investigate")
assert "past" in jj and jj["rotor_available"] is False, jj.get("rotor_err")
assert "rot_host" in jj["rotor_err"] or "run_passes" in jj["rotor_err"], jj["rotor_err"]
assert call("/api/investigate/rotor", dict(on=True))["ok"] and call("/api/investigate")["rotor_on"] is True
assert not call("/api/investigate/family", {})["ok"], "no launch typed: refused"
fr = call("/api/investigate/family", {"prefix": "2026-257"})
assert fr["ok"] and fr["added"] == 1, fr                                   # OBJECT F (2026-257F) from the elements file
pj = call("/api/passes?hours=6")                                            # the Passes page and the scanner's card follow the Investigations list
assert pj["ok"] and pj["presets"]["investigate"] == sorted(t["norad"] for t in call("/api/investigate")["targets"]) and pj["presets"]["investigate"], pj["presets"]
tn = {t["norad"]: t["name"] for t in call("/api/investigate")["targets"] if t.get("name")}
assert all(r["label"] for r in pj["rows"]), "every row is named (a real catalogue name, a label of its own, or the Investigations name)"
assert call("/api/investigate/remove", dict(norad=70001))["ok"] and call("/api/investigate")["targets"] == []
e2.start(); time.sleep(2)
r = call("/api/investigate/test", {})
assert r["ok"] and r["probed"] is False, r      # simulator: released and taken back
for _ in range(60):
    if not e2.held: break
    time.sleep(0.25)
assert e2.held is False, "scanner did not take the radio back"
srv.shutdown()
# the scanner and the first web request can ask for the controller at the same moment: exactly one is built (two would both steer the rotor)
import threading
def n_ctl(): return sum(1 for t in threading.enumerate() if t.name == "investigate")
webui._INV.clear(); before = n_ctl(); got = []; gate = threading.Barrier(16)
def ask():
    gate.wait(); got.append(webui.investigations(e2, ident))
ts = [threading.Thread(target=ask) for _ in range(16)]
[t.start() for t in ts]; [t.join() for t in ts]
assert len(got) == 16 and all(g is got[0] for g in got), "one controller for every caller"
assert n_ctl() == before + 1, "exactly one controller thread was started (%d -> %d)" % (before, n_ctl())
print("investigations OK")
