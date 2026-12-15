# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""tools/assign.py: one-to-one assignment of the satellites of a launch to first bytes (numbers from two real Texas passes)."""
import io, json, os, sys, tempfile
from contextlib import redirect_stdout
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import assign

V, H, G, J = 64895, 64883, 64882, 64884

# fit_group's ranking text: other objects between, and the family block repeats a line (the first one counts)
text = """3 frames: []
best 40 of 16966 objects:
  1 STARLINK-31396          59409  rms     33 Hz  carrier 435.2505 MHz  el  10- 55
  2 2025-155G               64882  rms    104 Hz  carrier 435.5751 MHz  el   2- 83
  3 2025-155V               64895  rms    150 Hz  carrier 435.5750 MHz  el   2- 85
2026-257 family:
 12 2025-155G               64882  rms    999 Hz  carrier 435.5751 MHz  el   2- 83
"""
r = assign.parse_ranking(text, [V, H, G, J])
assert r == {G: 104.0, V: 150.0}, r

# 15 Dec: the expected assignment (3c V, 3d H, 3e G, 3f J) is within a few Hz of the best (3c J and 3f V swapped)
d15 = {"3c": {G: 55, V: 79, J: 85, H: 158}, "3d": {H: 161, J: 228, V: 446, G: 514},
       "3e": {G: 104, V: 150, J: 182, H: 318}, "3f": {V: 72, J: 81, G: 106, H: 196}}
exp = {"3c": V, "3d": H, "3e": G, "3f": J}
rk = assign.best_assignments(d15, [V, H, G, J], 0)
assert len(rk) == 24 and rk[0][0] == 422 and rk[0][1] == {"3c": J, "3d": H, "3e": G, "3f": V}, rk[:2]
assert rk[1][0] == 425 and rk[1][1] == exp
# 14 Dec: objects that are not in the ranking count as bad fits, and the expected assignment wins outright
d14 = {"3c": {V: 131, G: 174, J: 384}, "3d": {J: 68, H: 128, G: 272, V: 314},
       "3e": {G: 180, J: 304, H: 406}, "3f": {J: 126, G: 140, V: 178, H: 312}}
rk = assign.best_assignments(d14, [V, H, G, J], 0)
assert rk[0][0] == 565 and rk[0][1] == exp and rk[1][0] == 691, rk[:2]
assert len(assign.best_assignments(d14, [V, H, G, J], 3)) == 3
# fewer bytes than objects: each byte still gets its own object
two = assign.best_assignments({"3d": d14["3d"], "3e": d14["3e"]}, [V, H, G, J], 0)
assert two[0][1] == {"3d": J, "3e": G} or two[0][1] == {"3d": H, "3e": G}, two[0]

# end to end with the fit replaced by the numbers above (nothing is fitted here)
d = tempfile.mkdtemp()
p = os.path.join(d, "det.jsonl")
rows = []
for day, hh, base in (("2026-01-01", 21, 0), ("2026-01-02", 10, 1)):
    for i, b in enumerate(("3c", "3d", "3e", "3f")):
        for k in range(5):
            rows.append(json.dumps(dict(t="%sT%02d:%02d:%02d.000Z" % (day, hh, 20 + k, 10 * i), f_hz=(435.3 + 0.1 * i) * 1e6,
                                        payload_hex=(b + "00" * 200)[:260], crc_ok=True)))
open(p, "w").write("\n".join(rows) + "\n")
tables = [d14, d15]
calls = []
def fake_fit(frames, a):
    n = len(calls) // 4
    b = ("3c", "3d", "3e", "3f")[len(calls) % 4]
    calls.append(b)
    row = tables[n][b]
    names = {V: "2025-155V", H: "2025-155H", G: "2025-155G", J: "2025-155J"}
    return "best\n" + "\n".join("  %d %-22s %6d  rms %6.0f Hz  carrier 435.3 MHz  el 1- 2" % (i + 1, names[k], k, v)
                                for i, (k, v) in enumerate(sorted(row.items(), key=lambda kv: kv[1])))
assign.fit_pass = fake_fit
buf = io.StringIO()
with redirect_stdout(buf):
    rc = assign.main(["--bytes", "3c", "3d", "3e", "3f", "--norad", str(V), str(H), str(G), str(J), "--detections", p, "--lat", "40", "--lon", "-90"])
out = buf.getvalue()
assert rc == 0 and out.count("=== 2026") == 2 and "all 2 passes" in out, out
assert "total    565 Hz  3c=64895  3d=64883  3e=64882  3f=64884   <- expected" in out, out
assert "total    990 Hz" in out and out.rstrip().endswith("<- expected") or "<- expected" in out.split("all 2 passes")[1], out
with redirect_stdout(io.StringIO()):
    assert assign.main(["--bytes", "99", "--norad", "1", "--detections", p, "--lat", "40", "--lon", "-90"]) == 1
print("assign OK")
