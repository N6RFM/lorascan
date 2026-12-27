# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""scan.py settings file: values become defaults, the command line wins, mistakes give clear errors."""
import argparse, json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import scan

def parser():
    ap = argparse.ArgumentParser(); ap.add_argument("--config")
    ap.add_argument("--spy"); ap.add_argument("--radio"); ap.add_argument("--sim", action="store_true")
    ap.add_argument("--lat", type=float); ap.add_argument("--band", type=float, nargs=2, action="append")
    ap.add_argument("--save-iq"); ap.add_argument("--rotor", action="store_true")
    return ap

def load(cfg, argv):
    p = os.path.join(tempfile.mkdtemp(), "s.json"); open(p, "w").write(json.dumps(cfg))
    ap = parser(); applied = scan.apply_config(ap, p, argv); return ap.parse_args(argv), applied

a, ap_ = load({"_note": "x", "spy": "h:1", "lat": 40.0, "band": [435, 437.7], "save_iq": "iq", "rotor": True}, [])
assert a.spy == "h:1" and a.lat == 40.0 and a.band == [[435, 437.7]] and a.save_iq == "iq" and a.rotor, a
assert "_note" not in ap_
a, _ = load({"spy": "h:1", "lat": 40.0}, ["--lat", "41"]); assert a.lat == 41.0           # command line wins
a, _ = load({"spy": "h:1"}, ["--radio", "soapy"]); assert a.spy is None and a.radio == "soapy"   # other radio chosen
a, _ = load({"band": [430, 440]}, ["--band", "1", "2"]); assert a.band == [[1.0, 2.0]]
for bad in ({"nope": 1}, {"config": "x"}):
    try: load(bad, []); raise SystemExit("FAIL: accepted %r" % bad)
    except SystemExit as e:
        assert str(e) != "0" and not str(e).startswith("FAIL"), e
print("ok")
