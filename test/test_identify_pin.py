# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""identify: a frame layout only one satellite sends (KOSAR 1.5's TINYGS frames) keeps it among the candidates and names a
pass that is too short for Doppler alone, as long as it fits at all."""
import os
os.environ.setdefault("LORASCAN_KNOWN", os.path.join(os.path.dirname(os.path.abspath(__file__)), "known-sats-test.json"))   # a fixed list, not your own
import sys
from datetime import datetime, timezone
from types import SimpleNamespace

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import identify as I                                          # noqa: E402

K = "54494e594753f2010716e6030022a2020001"
import json
import tempfile

kf = os.path.join(tempfile.mkdtemp(), "k.json")
open(kf, "w").write(json.dumps(dict(sats=[
    dict(mhz=436.100, prefix="54494e594753", norad=[67264], note="KOSAR 1.5"),
    dict(mhz=436.550, norad=[57191, 101395], note="pair"),
    dict(mhz=436.100, norad=[5], note="channel only"),
    dict(norad=[9]), dict(mhz=1.0, norad=[])])))
assert I.load_known(kf) == 3 and I.known_tag(436.55e6) and I.known_tag(437.9e6) == ""
tag = I.known_tag(436.55e6)
assert I.load_known(os.path.join(tempfile.mkdtemp(), "none.json")) == 0 and I.known_tag(436.55e6) == ""   # missing file: no entries
open(kf + "x", "w").write("not json")
assert I.load_known(kf + "x") == 0
assert I.load_known(kf) == 3 and I.known_tag(436.55e6) == tag
# editing one entry changes the cache key only of the passes on its channel
g1 = [dict(sf=8, bw=62500, _t=datetime(2026, 12, 5, tzinfo=timezone.utc), f_hz=436.55e6)]
g2 = [dict(sf=8, bw=62500, _t=datetime(2026, 12, 5, tzinfo=timezone.utc), f_hz=437.9e6)]
k1, k2 = I.group_key(g1), I.group_key(g2)
I.KNOWN[1]["norad"] = [57191, 101395, 7]
assert I.group_key(g1) != k1 and I.group_key(g2) == k2
I.load_known(kf)
F = 436.1075e6
assert I.known_match(F, [K, K, "00027ec03e00"]) == ([67264], "KOSAR 1.5")                  # layout entry wins
assert I.known_match(F, [K, "00027ec03e00", "00027ec03e01"]) == ([5], "channel only")       # layout not in most frames
assert I.known_match(436.5571e6, ["00"]) == ([57191, 101395], "pair") and I.known_match(436.7e6, [K]) is None
assert I.known_match(F, []) == ([5], "channel only")
shipped = I.load_known(I.KNOWN_FILE)
assert shipped >= 10 and I.known_match(436.1075e6, [K])[0] == [67264]                          # the file that ships
assert I.known_match(436.9134e6, [])[0] == [61777, 101393]
assert I.known_match(436.226e6, ["4302810c" + "00" * 126, "4305820c" + "00" * 126])[0] == [67276]       # VM-3.1 by its first byte
assert I.known_match(436.348e6, ["4d06810c" + "00" * 126])[0] == [101391]
I.load_known(I.KNOWN_FILE)
assert I.known_match(436.3595e6, ["4d04800c" + "00" * 126])[0] == [101391] and I.known_match(436.3595e6, ["5a04800c" + "00" * 126]) is None
I.load_known(kf)

# identify_group keeps the pinned satellite in the rows even when twelve others fit better
fits = {n: 4.0 + n for n in range(1, 13)}
fits[67264] = 150.0
elements = {n: SimpleNamespace(name=f"OBJ-{n}", rms=r) for n, r in fits.items()}
I.fit_candidate = lambda sat, obs, ts, tt, f: dict(rms=sat.rms, A=436.1e6, min_el=10.0, max_el=40.0, span=500.0)
ts = SimpleNamespace(from_datetimes=lambda l: l)
t0 = datetime(2026, 12, 5, 17, 34, 36, tzinfo=timezone.utc)
grp = [dict(_t=t0, f_hz=436.1075e6, payload_hex=K, crc_ok=True), dict(_t=t0, f_hz=436.1075e6, payload_hex=K, crc_ok=True)]
rows, n, rej = I.identify_group(grp, elements, None, ts, top=5)
assert len(rows) == 6 and rows[-1]["norad"] == 67264 and rows[0]["norad"] == 1, [r["norad"] for r in rows]
grp2 = [dict(d, payload_hex="00027ec03e00") for d in grp]
I.KNOWN[:] = [e for e in I.KNOWN if e["norad"] != [5]]
rows2, _, _ = I.identify_group(grp2, elements, None, ts, top=5)
assert len(rows2) == 5 and 67264 not in {r["norad"] for r in rows2}      # no layout match: the channel-only entry names 5 instead



class TG:
    loaded = True

    def find(self, norad, *names, f_hz=None):
        return dict(listed=int(norad) == 67264, name="KOSAR 1.5 433" if int(norad) == 67264 else "", how="norad")


class TG2(TG):
    def find(self, norad, *names, f_hz=None):
        return dict(listed=False, name="", how="")


def R(norad, rms):
    return dict(name=f"OBJ-{norad}", norad=norad, rms=rms, span=500.0, A=436.1e6)


def mk(rows_, hexes, grade="ambiguous"):
    return dict(rows=rows_, n=5, sf=8, bw=125000, t0="t", t1="t", fmid=436.1075e6, grade=grade,
                frames=[dict(t="t", hex=h) for h in hexes])


rs = [mk([R(1, 4.0), R(2, 5.0), R(67264, 120.0)], [K, K]),                 # the layout names it
      mk([R(1, 4.0), R(2, 5.0), R(67264, 5000.0)], [K, K]),                # but it must fit the Doppler curve at all
      mk([R(1, 4.0), R(2, 5.0), R(3, 120.0)], [K, K]),                     # the layout's satellite is not among the rows
      mk([R(67264, 6.0), R(1, 200.0)], [K], grade="identified")]           # already identified: left alone
I.annotate(rs, None, TG())
assert rs[0]["grade"] == "dbresolved" and rs[0]["best"] == 2, rs[0]     # listed as LoRa: the normal check resolves it too
assert rs[1]["grade"] == "ambiguous" and rs[2]["grade"] == "ambiguous" and rs[3]["grade"] == "identified"
assert rs[0]["rows"][2]["tg"]["name"] == "KOSAR 1.5 433"
# neither list knows it: only the known-sats entry names it
ru = [mk([R(1, 4.0), R(2, 5.0), R(67264, 120.0)], [K, K])]
I.annotate(ru, None, TG2())
assert ru[0]["grade"] == "dbresolved" and ru[0]["best"] == 2 and ru[0]["was"] == "ambiguous", ru[0]
assert ru[0]["alts"] == [67264] and "KOSAR 1.5" in ru[0]["why"]
# a pass the normal checks already promote must not be demoted by the list (KOSAR 04:29 and 2026-257D were)
rp = [mk([R(67264, 17.0), R(1, 900.0)], [K, K], grade="probable")]
I.annotate(rp, None, TG())
assert rp[0]["grade"] == "identified", rp[0]

# KOSAR's TINYGS frames with a Starlink as the Doppler winner (STARLINK-30806 fitted 34 Hz): the layout wins, and says why
rk = [mk([dict(R(58180, 34.0), name="STARLINK-30806"), R(67264, 900.0)], [K, K], grade="probable"),
      mk([dict(R(58180, 34.0), name="STARLINK-30806"), R(67264, 900.0)], ["00027ec03e00"], grade="probable"),     # other layout: unchanged
      mk([dict(R(58180, 34.0), name="STARLINK-30806")], [K, K], grade="probable")]                              # KOSAR not among the rows
I.annotate(rk, None, TG2())
assert rk[0]["grade"] == "dbresolved" and rk[0]["best"] == 1 and "coincidence" in rk[0]["why"] and rk[0]["alts"] == [67264], rk[0]
assert rk[1]["grade"] == "unlisted" and rk[2]["grade"] == "unlisted", (rk[1]["grade"], rk[2]["grade"])
rk[0]["t0"] = rk[0]["t1"] = datetime(2026, 12, 8, 3, 34, tzinfo=timezone.utc)
txt = I.summarize([rk[0]], 14, 100, checked=("SatNOGS DB",))
sec = txt.split("RESOLVED FROM CLOSE CALLS")[1].split("WORTH A LOOK")[0]
assert "OBJ-67264" in sec and "coincidence" in sec and "STARLINK-30806" in sec, txt
assert "STARLINK-30806" not in txt.split("PROBABLE, NOT LISTED")[1].split("RESOLVED FROM CLOSE CALLS")[0], txt

# two satellites on one channel: both fit -> "one of"; only one fits -> that one; none fits -> unchanged
def mk2(a, b):
    r = mk([R(1, 4.0), R(57191, a), R(101395, b)], ["00"])
    r["fmid"] = 436.5571e6
    return r
rs2 = [mk2(40.0, 90.0), mk2(40.0, 4000.0), mk2(4000.0, 5000.0)]
I.annotate(rs2, None, TG2())
assert rs2[0]["grade"] == "dbresolved" and rs2[0]["best"] == 1 and "one of" in rs2[0]["why"] and rs2[0]["alts"] == [57191, 101395]
assert rs2[1]["grade"] == "dbresolved" and rs2[1]["best"] == 1 and "one of" not in rs2[1]["why"]
assert rs2[2]["grade"] == "ambiguous"
# a transmitter that beacons once a minute drifts ~213 Hz/s at closest approach (VM-3.1, 17:28:59 -> 17:30:01): one pass
from datetime import timedelta
T = datetime(2026, 12, 5, 17, 24, 50, tzinfo=timezone.utc)
track = [(0, 436.2456e6), (63, 436.2454e6), (125, 436.2448e6), (187, 436.2434e6), (249, 436.2388e6), (311, 436.2256e6), (373, 436.2270e6)]
dets = [dict(sf=8, bw=62500, _t=T + timedelta(seconds=s), f_hz=f) for s, f in track]
assert len(I.group_detections(dets)) == 1, [len(g) for g in I.group_detections(dets)]
other = [dict(sf=8, bw=62500, _t=T + timedelta(seconds=311), f_hz=436.2256e6 - 40e3)]
assert len(I.group_detections(dets[:5] + other)) == 2                           # a track 40 kHz away stays separate
print("identify_pin OK")
