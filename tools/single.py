#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Which satellites could have sent ONE detection?  (a lead, not an identification)

    .venv/bin/python tools/single.py --time 2026-12-06T01:19:09Z --mhz 436.7006 --nominal 436.703 \
        --elements active.json --lat 32.94 --lon -97.13 --alt 210

A pass with a single detection cannot be Doppler-fitted.  This lists every object above the horizon at that moment whose
predicted Doppler shift, added to the nominal channel frequency, lands within --tol Hz of the frequency measured (default 3000,
which covers a transmitter that is a few kHz off its nominal).  Sorted by the miss.  Starlink is left out (--starlink keeps it).
Many objects fit a single point; use it to rule satellites OUT and to pick candidates to check on the next pass.
"""
import argparse
import os
import sys
from datetime import datetime, timezone

import numpy as np
from skyfield.api import load, wgs84

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from retune_scheduler import load_elements          # noqa: E402

C_KM_S = 299792.458


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def candidates(sats, me, when, f_meas_hz, f_nom_hz, tol_hz=3000.0, min_el=0.0, starlink=False, ts=None):
    """[(miss_hz, norad, name, el, predicted_doppler_hz)] sorted by |miss|."""
    ts = ts or load.timescale()
    t = ts.from_datetime(when)
    out = []
    for n, s in sats.items():
        name = getattr(s, "name", "") or str(n)
        if not starlink and name.upper().startswith("STARLINK"):
            continue
        try:
            diff = (s - me).at(t)
            alt = diff.altaz()[0].degrees
            if alt < min_el:
                continue
            pos, vel = diff.position.km, diff.velocity.km_per_s
        except Exception:                                  # noqa: BLE001  decayed or bad elements
            continue
        rr = float(np.dot(pos, vel) / np.linalg.norm(pos))  # km/s, + = receding
        dop = -f_nom_hz * rr / C_KM_S
        miss = f_meas_hz - f_nom_hz - dop
        if abs(miss) <= tol_hz:
            out.append((miss, n, name, float(alt), dop))
    return sorted(out, key=lambda r: abs(r[0]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--time", required=True, help="UTC time of the detection, e.g. 2026-12-06T01:19:09Z")
    ap.add_argument("--mhz", type=float, required=True, help="measured frequency")
    ap.add_argument("--nominal", type=float, help="the channel's nominal MHz (default: the measured frequency, which assumes no Doppler)")
    ap.add_argument("--elements", default="active.json")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0)
    ap.add_argument("--tol", type=float, default=3000.0, help="Hz the miss may be (default 3000)")
    ap.add_argument("--min-el", type=float, default=0.0)
    ap.add_argument("--starlink", action="store_true")
    ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args(argv)
    ts = load.timescale()
    sats = load_elements(a.elements, ts)
    nom = (a.nominal if a.nominal else a.mhz) * 1e6
    rows = candidates(sats, wgs84.latlon(a.lat, a.lon, a.alt), parse_time(a.time), a.mhz * 1e6, nom, a.tol, a.min_el, a.starlink, ts)
    print(f"{len(sats)} objects; {len(rows)} above {a.min_el:g} deg with a Doppler fitting within {a.tol:g} Hz "
          f"(measured {a.mhz:.4f}, nominal {nom / 1e6:.4f} MHz)")
    print(f"  {'miss Hz':>8} {'NORAD':>7} {'el':>5} {'Doppler Hz':>11}  name")
    for miss, n, name, el, dop in rows[:a.top]:
        print(f"  {miss:>8.0f} {n:>7} {el:>5.0f} {dop:>11.0f}  {name}")
    if len(rows) > a.top:
        print(f"  ... {len(rows) - a.top} more (--top)")
    print("A single detection fits many objects: this rules satellites out, it does not name one.")


if __name__ == "__main__":
    main()
