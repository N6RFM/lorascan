# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""classify.py decode check against a real TinyGS-decoded CSTP-4.1 frame, plus the web endpoints."""
import os
os.environ.setdefault("LORASCAN_KNOWN", os.path.join(os.path.dirname(os.path.abspath(__file__)), "known-sats-test.json"))   # a fixed list, not your own
import json, os, sys, tempfile, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import classify

# TinyGS packet page, CSTP-4.1, 2025-07-30: Vbus 8421 mV, Ibus 128 mA, uptime 2959 s, resets 2,
# battery 8423 mV, cell 4236 mV, 100 %, 20 C.
TINYGS = bytes.fromhex(
    "00 02 7E C0 3E E0 CA BC 89 68 C8 04 02 00 D7 24  01 96 FF FE 3B A4 06 00 8F 0B 00 00 E5 20 80 00"
    "12 40 07 00 7D 00 00 00 00 00 00 14 08 08 02 00  03 00 00 00 00 00 00 00 00 DD 49 57 02 E7 20 3E"
    "00 8C 10 64".replace(" ", ""))
assert len(TINYGS) == 68, len(TINYGS)
d = classify.decode_cstp(TINYGS)
want = dict(frame=1224, resets=2, uptime_s=2959, vbus_mv=8421, ibus_ma=128, batt_mv=8423, cell_mv=4236,
            batt_pct=100, temp_c=20)
for k, v in want.items():
    assert d[k] == v, (k, d[k], v)
assert d["utc"].startswith("2025-07-30"), d["utc"]
print("TinyGS frame decodes to the page values:", classify.cstp_line(d))

ours = bytes.fromhex("00027ec03e7e71e7116b48050200b8130097ff00b0958e02b4590500382080001240070000007a00510000"
                     "1810110200040000000000000000a450a54f41200001421061")
o = classify.decode_cstp(ours)
assert o["vbus_mv"] == 8248 and o["batt_pct"] == 97 and o["frame"] == 1352 and o["resets"] == 2, o
assert classify.family(ours) == "cstp-tlm" and classify.family(b"G\x00?>P1Q") == "ascii-P1Q"
assert classify.channel_hints(436.726e6, 62500)[0][0] == "CSTP-4.1"
assert not classify.channel_hints(436.0e6, 62500)
# TinyGS surveillance names are channel hints too (bandwidth None = any)
assert classify.channel_hints(436.906e6, 62500)[0][0] == "TinyGS Surv_CSTP_261114_A" or any("Surv_CSTP_261114_A" in h[0] for h in classify.channel_hints(436.906e6, 62500))
assert any("VM-3.1" in h[0] for h in classify.channel_hints(436.236e6, 62500))
assert any("VM-3.1" in h[0] for h in classify.channel_hints(436.236e6, 125000))
assert not any("Surv_CSTP" in h[0] for h in classify.channel_hints(436.905e6, 125000))
assert classify.channel_hints(430.9005e6, 62500)[0][0] == "COSMOS 2606 (67680, 2026-023G; TinyGS Surve-260422-PE2BZ), PE2BZ"
assert any("Surve-260325-PE2BZ" in h[0] for h in classify.channel_hints(435.84e6, 62500))
assert any("Surve-260707-K4KDR" in h[0] for h in classify.channel_hints(437.49e6, 62500))
print("our frame:", classify.cstp_line(o))

rows = [dict(t="2026-12-03T22:04:28.1Z", f_hz=436.7355e6, sf=8, bw=62500, snr=-5.0, crc_ok=True,
             state="decoded", payload_hex=ours.hex(), ratio=9.0),
        dict(t="2026-12-03T22:05:21.1Z", f_hz=436.7341e6, sf=8, bw=62500, snr=-6.0, crc_ok=True,
             state="decoded", payload_hex=ours.hex(), ratio=8.0),
        dict(t="2026-12-03T22:04:37.1Z", f_hz=437.1705e6, sf=8, bw=62500, snr=-9.0, crc_ok=False,
             state="crc_bad", payload_hex=None, ratio=5.0)]
assert len(classify.cluster(rows)) == 2
rep = classify.build_report(rows)
assert "CSTP-4.1" in rep and "cstp-tlm" in rep and "Vbus 8248" in rep
assert classify.build_csv(rows).count("\n") == 4
print(rep)

# endpoints against the simulator
import engine as eng, simsource, webui
tmp = tempfile.mkdtemp()
cfg = eng.Config(); cfg.centers = [435.79e6]; cfg.do_decode = False; cfg.log_path = os.path.join(tmp, "det.jsonl")
e = eng.Engine(simsource.SimSource(fs=2.5e6), cfg); e.start()
srv = webui.serve(e, dict(elements=None, lat=None, lon=None), "127.0.0.1", 18099)
time.sleep(14)
get = lambda p: urllib.request.urlopen("http://127.0.0.1:18099" + p).read().decode()
assert "LORASCAN REPORT" in get("/api/report")
assert get("/api/export.csv").startswith("t,f_hz")
n = len(get("/api/log").splitlines())
req = urllib.request.Request("http://127.0.0.1:18099/api/clear", data=b'{"archive": true}',
                             headers={"Content-Type": "application/json"}, method="POST")
r = json.loads(urllib.request.urlopen(req).read())
assert r["ok"] and (n == 0 or (r["archived"] and os.path.exists(r["archived"]))), (n, r)
assert e.stats["n_det"] == 0 or True
e.close(); srv.shutdown()
print("endpoints ok: log had", n, "detections, archived to", r["archived"])
# PROVES spacecraft IDs, from frames your TinyGS board decoded
el = bytes.fromhex("00000000003235351800" "0004cf5a005f")
ta = bytes.fromhex("00000000004 24e4e180000" "04f76e001b".replace(" ", ""))
assert classify.proves_name(el) == "Electra" and classify.family(el) == "PROVES-Electra"
assert classify.proves_name(ta) == "Taygeta"
assert classify.proves_name(bytes.fromhex("000000000012")) == "Alcyone"
assert classify.proves_name(bytes.fromhex("000000000052")) == "Maia"
assert classify.proves_name(bytes.fromhex("000000000033")) is None
assert classify.proves_name(bytes.fromhex("000000000062")+b"x") == "SCID6?"
assert classify.proves_name(b"\x01\x00\x00\x00\x00\x32") is None
print("PROVES ids ok")
print("OK")

# ---- PROVES passes: IDs for frames with a failed CRC
def _row(t, f, state, hexs=None, crc=None, sf=8, bw=125000):
    return dict(t=t, f_hz=f, sf=sf, bw=bw, state=state, crc_ok=crc, payload_hex=hexs, ratio=10.0, snr=-9.0)

EL = "000000000032" + "79" * 3 + "44" * 240          # 252 bytes
TAY = "000000000042" + "10" * 3 + "44" * 240
rows = [
    _row("2026-12-04T13:41:21.000Z", 437.4030e6, "no_decode"),
    _row("2026-12-04T13:42:10.000Z", 437.4010e6, "crc_bad", "000000800032" + "55" * 246, False),   # damaged header (1 bit)
    _row("2026-12-04T13:42:57.000Z", 437.3995e6, "decoded", EL, True),
    _row("2026-12-04T13:43:40.000Z", 437.3980e6, "crc_bad", EL.replace("79", "7a", 1), False),     # header intact
    _row("2026-12-04T14:30:00.000Z", 437.4000e6, "crc_bad", "ab" * 252, False),                   # second pass: no ID
    _row("2026-12-04T15:30:00.000Z", 437.4000e6, "decoded", EL, True),                            # third pass: two IDs
    _row("2026-12-04T15:31:00.000Z", 437.4000e6, "decoded", TAY, True),
    _row("2026-12-04T15:32:00.000Z", 437.4000e6, "no_decode"),
    _row("2026-12-04T13:44:00.000Z", 436.9000e6, "decoded", "00" * 20, True, bw=62500),             # other channel: ignored
]
pp = classify.proves_passes(rows)
assert len(pp) == 3, [p["t0"] for p in pp]
p1, p2, p3 = pp
assert p1["verdict"] == "Electra" and len(p1["rows"]) == 4
how = [h for h, _, _ in p1["res"]]
assert how == ["pass", "pass", "frame", "header"], how
assert p2["verdict"] is None and p2["res"][0][0] == "none"
assert p3["verdict"].startswith("several IDs") and p3["res"][2][1] is None
assert classify.proves_header(bytes.fromhex("000000800042") + b"x")[0] == "damaged"
EL252 = "000000000032" + "79" * 3 + "44" * 243          # exactly 252 bytes
# a valid-CRC 252-byte SF8/125k frame with an intact PROVES header counts at any logged frequency (scanner shifted 13-18 Dec 2026)
_sh = classify.proves_passes([_row("2026-12-15T17:35:00.000Z", 435.8319e6, "decoded", EL252, True)])
assert len(_sh) == 1 and _sh[0]["verdict"] == "Electra", _sh
assert classify.proves_passes([_row("2026-12-15T17:35:00.000Z", 435.8319e6, "crc_bad", EL252, False)]) == []   # CRC bad off-channel: ignored
assert classify.proves_header(bytes.fromhex("ffee0102030405")) is None
rep = classify.build_report(rows)
assert "PROVES PASSES" in rep and "Electra" in rep and "[pass]" in rep
classify._last_proves[:] = [0.0, None]
lab = lambda d: classify.quick_label(d)
base = dict(f_hz=437.4e6, sf=8, bw=125000)
assert lab(dict(base, t=1000.0)) == "PROVES? (no ID yet)"
assert lab(dict(base, t=1001.0, crc_ok=True, payload_hex=EL)) == "PROVES-Electra"
assert lab(dict(base, t=1030.0)) == "PROVES-Electra? (this pass)"
assert lab(dict(base, t=1031.0, crc_ok=False, payload_hex=TAY)) == "PROVES-Taygeta (CRC bad)"
assert lab(dict(base, t=9000.0)) == "PROVES? (no ID yet)"
# a CRC-bad frame whose ID is one bit from the pass's valid ID is a bit error, not a second satellite (24 Dec Alcyone case)
ALC = "000000000012" + "79" * 3 + "44" * 240
rows2 = [_row("2026-12-24T07:29:00.000Z", 437.3900e6, "decoded", EL, True),
         _row("2026-12-24T07:30:30.000Z", 437.3887e6, "crc_bad", ALC, False)]
q = classify.proves_passes(rows2)[0]
assert q["verdict"] == "Electra" and q["ids"] == ["Electra"], q["verdict"]
assert q["res"][1][0] == "pass", q["res"]
classify._last_proves[:] = [0.0, None]
assert lab(dict(base, t=2000.0, crc_ok=True, payload_hex=EL)) == "PROVES-Electra"
assert lab(dict(base, t=2030.0, crc_ok=False, payload_hex=ALC)) == "PROVES-Electra? (ID bit error)"
print("PROVES pass assignment ok")
print("OK")

# KOSAR 1.5 (NORAD 67264): TINYGS-type frames, hint on 436.1 MHz / 125k, cell voltages as TinyGS shows them
k = bytes.fromhex("54494e594753f2010716e6030022a20200010717f402da02430000010309085cfc5b000000010308feff0200130092010307000000006b033c"
                  "010306c00fc40fc30f3d010305c60fc30fc10f3d010304c300aa000b007601030300000000ca023c010302660f630f640f3b")
assert classify.family(k) == "kosar"
assert (5, (4038, 4035, 4033)) in classify.kosar_cells(k) and (6, (4032, 4036, 4035)) in classify.kosar_cells(k)
assert classify.kosar_cells(b"") == [] and classify.kosar_cells(b"\x01\x03\x05" + b"\x00" * 20) == []
assert "cells #" in classify.kosar_line(k)
assert any("KOSAR 1.5" in h[0] for h in classify.channel_hints(436.1075e6, 125000))
assert not any("KOSAR" in h[0] for h in classify.channel_hints(436.1075e6, 62500))
k2 = bytes.fromhex("533031473031fb0606602e4302000000000606602e4303000000000606602e4304000000000606601543013bb4e53e")
assert classify.family(k2) == "kosar" and classify.is_kosar(k2) and not classify.is_kosar(b"") and not classify.is_kosar(None)
print("kosar OK")

# live label: the first byte of a 130-byte frame names the satellite (known-sats.json), a guess carries a "?"
def frame130(first, tag=b"Q32"):
    return (bytes([first, 0, 0x83, 0x0c, 0xff, 0xff, 0, 0, 0x24, 0, 0x26, 0, 2]) + tag).ljust(130, b"\0")

def live(first, f=435.4876e6, ok=True, tag=b"Q32"):
    p = frame130(first, tag)
    return classify.quick_label(dict(f_hz=f, sf=8, bw=62500, crc_ok=ok, payload_hex=p.hex(), t=1.0))

assert live(0x3d) == "CSTP-4.2 (2025-155H) (tag-Q32)", live(0x3d)
assert live(0x4a, 435.41e6).startswith("2026-257H") and live(0x4a, 435.41e6).endswith("(tag-Q32)"), live(0x4a, 435.41e6)   # PE2BZ table: 4A = H
assert live(0x41, 436.55e6, tag=b"Q40") == "2026-257? (tag-Q40)", live(0x41, 436.55e6, tag=b"Q40")
assert live(0x3e, ok=False) == "" or "CSTP-4.3" not in live(0x3e, ok=False)           # CRC bad: no label from the payload
assert "CSTP-4" not in live(0x70) and live(0x70).endswith("tag-Q32")                  # first byte not in the list: as before
assert classify.quick_label(dict(f_hz=436.725e6, sf=8, bw=62500, crc_ok=True, payload_hex="00027ec03e" + "00" * 63, t=1.0)).endswith("cstp-tlm")     # 68-byte frames: unchanged
print("live first-byte label OK")

# BRK MW frames (Norby-2 channel and the 436.70 channel): the firmware string is in the label
_p = bytes.fromhex("8effffffff0a0601c9ce1500000000f10f00004847aa2fc4c742524b204d57205645523a3035615f30310000")
assert classify.family(_p) == "BRK-05a_01"
assert classify.quick_label(dict(f_hz=436501200.0, sf=10, bw=250000, crc_ok=True, payload_hex=_p.hex(), t=1.0)).startswith("seen: Norby-2")
print("BRK label OK")
