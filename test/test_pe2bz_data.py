# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""data/pe2bz/g0x49_per_pass.csv (PE2BZ's own file): best = lowest rms, and the totals the docs quote for it."""
import csv, os
from datetime import datetime
here = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(here, "..", "data", "pe2bz", "g0x49_per_pass.csv"))))
for r in rows:                                                                  # his times read "Sun 22 Nov 10:01" (UTC, 2026)
    r["t"] = datetime.strptime("2026 " + r["start"], "%Y %a %d %b %H:%M")
    assert r["start"][:3] == r["t"].strftime("%a"), r                       # the weekday agrees with the date
assert len(rows) == 18, len(rows)
for r in rows:
    rms = dict(G=float(r["G"]), H=float(r["H"]), J=float(r["J"]))
    assert min(rms, key=rms.get) == r["best"], r                         # a mistyped value would break this
assert [r["t"] for r in rows] == sorted(r["t"] for r in rows)
best = [r["best"] for r in rows]
assert (best.count("G"), best.count("H"), best.count("J")) == (14, 3, 1), best          # "G first on 14 of 18 passes"
multi = [r for r in rows if int(r["n"]) >= 2]
assert len(multi) == 10 and sum(r["best"] == "G" for r in multi) == 8                  # "8 of 10 multi-frame passes"
air = [r for r in rows if r["rcv"] in ("R2", "Mini")]
assert len(air) == 6 and all(r["best"] == "G" for r in air)
assert (min(float(r["G"]) for r in air), max(float(r["G"]) for r in air)) == (11, 59)
assert (min(float(r["H"]) for r in air), max(float(r["H"]) for r in air)) == (43, 492)
assert max(float(r["age_d"]) for r in rows if r["t"].month == 11) == 1.3
assert max(float(r["age_d"]) for r in rows) == 3.8
print("pe2bz data OK")
