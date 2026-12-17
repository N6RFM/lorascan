# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/satnogs_check.py: forward and reverse cross-check against a (fake) SatNOGS DB."""
import io, os, sys, tempfile
from contextlib import redirect_stdout
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import satnogs_db, satnogs_check

def block0(text, key):
    i = text.index(key)
    return text[i:i + 400]
def sat(n, name, status="alive"):
    return dict(norad_cat_id=n, name=name, sat_id="SID-%d" % n, status=status)
def tx(n, mhz, mode="LoRa", alive=True):
    return dict(norad_cat_id=n, downlink_low=int(mhz * 1e6), mode=mode, alive=alive, status="active" if alive else "invalid", description="")
sats = [sat(64895, "CSTP-4.1"), sat(64883, "CSTP-4.2"), sat(67275, "OBJECT AD"), sat(67277, "OBJECT AF"), sat(61747, "Polytech Universe-4"),
        sat(61744, "CSTP-2.1"), sat(67262, "ANSAT-1")]
txs = [tx(64895, 435.330), tx(64883, 435.700), tx(67275, 435.840), tx(67275, 436.176), tx(67277, 435.840),   # AF listed on AD's channel
       tx(61744, 435.950, mode="FM"), tx(67262, 435.735), tx(64882, 999.0)]
def get(url, **kw):
    return sats if "/satellites/" in url else txs
db = satnogs_db.SatnogsDB(tempfile.mkdtemp(), get=get)
assert db.load()
import tinygs_list
TG = """CSTP 4.1
1 64895U 25155V   26337.85006032  .00009007  00000-0  29150-3 0  9991
2 64895  97.4804 307.4586 0005150 310.6406  49.4387 15.32270685106708
"""
tg = tinygs_list.TinyGS(tempfile.mkdtemp(), get=lambda: TG)
assert tg.load()
buf = io.StringIO()
with redirect_stdout(buf):
    assert satnogs_check.main(["--launches", "2024-199", "2025-155", "2025-313"], db=db, tg=tg) == 0
out = buf.getvalue()
assert "TinyGS: listed as CSTP 4.1 (by norad)" in block0(out, "2025-155 V  64895"), out
assert "TinyGS: not listed" in block0(out, "2025-155 H  64883"), out
def block(text, key):
    i = text.index(key)
    return text[i:i + 330]
assert "CSTP-4.1" in block(out, "2025-155 V  64895") and "LoRa within 60 kHz" in block(out, "2025-155 V  64895"), out        # agrees
assert "NO LoRa NEAR OUR CHANNEL" in block(out, "2025-155 H  64883"), out                                              # listed, but 435.700
assert "NOT IN THE DB" in block(out, "2025-155 J  64884"), out                                                         # absent
assert "placeholder name" in block(out, "2025-313 AD 67275  40"), out                                                    # OBJECT AD
assert "no LoRa transmitter listed" in block(out, "2024-199 N  61747"), out                                            # no transmitter
assert "no LoRa transmitter listed" in block(out, "2024-199 K  61744") or "NO LoRa" in block(out, "2024-199 K  61744"), out  # FM only
# reverse: AF (67277) is listed on 435.840, the channel of our AD (67275): a mismatch; AD itself is ok
assert any(l.startswith("67277") and "<--" in l and "67275" in l for l in out.splitlines()), out
assert any(l.startswith("67275") and "= our 2025-313 AD" in l for l in out.splitlines()), out
assert any(l.startswith("64882") and "no channel of ours" in l for l in out.splitlines()), out
assert out.count("67275 OBJECT AD") == 2 and sum(1 for l in out.splitlines() if l.startswith("64895")) == 1, out    # no repeated lines
assert any(l.startswith("67277") and "0 kHz away" in l for l in out.splitlines()), out                          # the distance is shown                      # 999 MHz: nothing of ours
assert "reverse:" in out.splitlines()[-1] and "MISMATCH" in out.splitlines()[-1], out
# a launch filter leaves the others out
buf = io.StringIO()
with redirect_stdout(buf):
    satnogs_check.main(["--launches", "2024-199"], db=db, tg=tg)
assert "2025-155" not in buf.getvalue() and "2024-199 N" in buf.getvalue()
buf = io.StringIO()
with redirect_stdout(buf):
    satnogs_check.main(["--launches", "2026-257"], db=db, tg=tg)
assert "2026-257 D  101391" in buf.getvalue() and "NOT IN THE DB" in buf.getvalue() and "2026-257 J  101396" in buf.getvalue()
print("satnogs_check OK")
