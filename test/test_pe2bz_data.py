# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""data/pe2bz/g-49-per-pass.csv: the hand transcription is consistent (best = lowest rms) and matches what the docs say about it."""
import csv, os
here = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(here, "..", "data", "pe2bz", "g-49-per-pass.csv"))))
assert len(rows) == 18, len(rows)
for r in rows:
    rms = dict(G=float(r["rms_G_hz"]), H=float(r["rms_H_hz"]), J=float(r["rms_J_hz"]))
    assert min(rms, key=rms.get) == r["best"], r                         # a mistyped value would break this
assert [r["start_utc"] for r in rows] == sorted(r["start_utc"] for r in rows)
best = [r["best"] for r in rows]
assert (best.count("G"), best.count("H"), best.count("J")) == (14, 3, 1), best          # "G first on 14 of 18 passes"
multi = [r for r in rows if int(r["frames"]) >= 2]
assert len(multi) == 10 and sum(r["best"] == "G" for r in multi) == 8                  # "8 of 10 multi-frame passes"
air = [r for r in rows if r["receiver"] in ("R2", "Mini")]
assert len(air) == 6 and all(r["best"] == "G" for r in air)
assert (min(float(r["rms_G_hz"]) for r in air), max(float(r["rms_G_hz"]) for r in air)) == (11, 59)
assert (min(float(r["rms_H_hz"]) for r in air), max(float(r["rms_H_hz"]) for r in air)) == (43, 492)
assert max(float(r["elements_age_days"]) for r in rows if r["start_utc"] < "2026-12") == 1.3
assert max(float(r["elements_age_days"]) for r in rows) == 3.8
print("pe2bz data OK")
