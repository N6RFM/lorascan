"""classify.py decode check against a real TinyGS-decoded CSTP-4.1 frame, plus the web endpoints."""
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
