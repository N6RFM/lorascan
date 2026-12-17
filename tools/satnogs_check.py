#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Cross-check our identifications against the SatNOGS DB (https://db.satnogs.org): NORAD numbers, names and LoRa channels.

Two checks, for the 2024-199, 2025-155, 2025-313 and 2026-257 launches (--launches picks some):

  1. Forward: for every object in our table (OURS below: launch, object, NORAD, first byte, name, our channel), what the SatNOGS DB
     holds under that NORAD: name, status, and whether a LoRa transmitter is listed within 60 kHz of the channel we hear it on.
  1b. TinyGS: the same NORAD number looked up in the list of satellites TinyGS tracks (names and catalogue numbers only; the list holds
     no frequencies), printed on each forward line.
  2. Reverse: every LoRa transmitter the DB lists for a NORAD number of those launches, and which of our channels it is near (--tol-rev,
     15 kHz). A transmitter near the channel of a different object of ours is a candidate cross-assignment, the DB or we have two
     objects swapped; the distance is printed, because a unit that hops channels can be on a neighbour's channel and still be itself.

Needs the network once a day (two bulk downloads, cached as satnogs-db-*.json in --cache-dir).  Run it at a station:

    python3 tools/satnogs_check.py
    python3 tools/satnogs_check.py --launches 2025-155 2026-257 --tol 30
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

# (launch, object, NORAD, first byte or "beacon", our name, MHz we hear it on).  Edit as we learn.
OURS = [
    ("2026-257", "D", 101391, "4d", "Germes 4 (KAIS)", 436.340),
    ("2026-257", "E", 101392, "4c", "CSTP x.01", 435.135),
    ("2026-257", "F", 101393, "beacon", "CSTP x.02", 436.905),
    ("2026-257", "F", 101393, "48", "CSTP x.02", 436.650),
    ("2026-257", "G", 101394, "49", "CSTP x.03", 436.990),
    ("2026-257", "H", 101395, "4a", "CSTP x.04", 435.415),
    ("2026-257", "J", 101396, "4b", "CSTP x.05", 435.060),
    ("2025-155", "V", 64895, "3c", "CSTP-4.1", 435.330),
    ("2025-155", "H", 64883, "3d", "CSTP-4.2", 435.495),
    ("2025-155", "G", 64882, "3e", "CSTP-4.3", 435.572),
    ("2025-155", "J", 64884, "3f", "CSTP-4.4", 435.655),
    ("2025-313", "AA", 67272, "46", "Grifon-2", 436.815),
    ("2025-313", "AF", 67277, "42", "", 436.075),
    ("2025-313", "AG", 67278, "41", "", 436.552),
    ("2025-313", "AG", 67278, "beacon", "", 435.416),
    ("2025-313", "Q", 67262, "45", "ANSAT-1", 435.735),
    ("2025-313", "V", 67267, "47", "", 436.995),
    ("2025-313", "AD", 67275, "40", "SM-3.1", 435.840),
    ("2025-313", "AE", 67276, "43", "VM-3.1", 436.235),
    ("2025-313", "AE", 67276, "beacon", "VM-3.1", 435.141),
    ("2025-313", "AK", 67281, "125 kHz", "", 401.315),
    ("2025-313", "AJ", 67280, "125 kHz", "", 401.440),
    ("2024-199", "K", 61744, "3b", "CSTP-2.11", 435.950),
    ("2024-199", "N", 61747, "38", "Polytech Universe-4", 435.250),
    ("2024-199", "AU", 61777, "36", "CSTP-2.1", 436.080),
]
RANGES = {"2024-199": (61740, 61800), "2025-155": (64870, 64900), "2025-313": (67255, 67290), "2026-257": (101385, 101420)}


def norm(s):
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())


def lora_txs(db, norad):
    return [t for t in db.tx.get(int(norad), []) if t.get("downlink_low") and any(
        "lora" in str(t.get(k) or "").lower() for k in ("mode", "downlink_mode", "description"))]


def _state(t):
    return "inactive" if (t.get("alive") is False or str(t.get("status") or "active").lower() != "active") else "active"


def forward(db, launches, tol_hz, tg=None):
    out = []
    for launch, obj, norad, tag, name, mhz in OURS:
        if launch not in launches:
            continue
        head = "%s %-2s %d  %-8s %-9s our channel %.3f MHz" % (launch, obj, norad, tag, name or "-", mhz)
        sn, sid, status = db.name(norad)
        tgs = ""
        if tg is not None and tg.loaded:
            r = tg.find(norad, "%s%s" % (launch, obj), name, f_hz=mhz * 1e6)
            tgs = " | TinyGS: %s" % ("listed as %s (by %s)" % (r["name"], r["how"]) if r["listed"] else "not listed")
        if not sn and norad not in db.tx:
            out.append((head, "NOT IN THE DB" + tgs, "absent"))
            continue
        txs = lora_txs(db, norad)
        near = [t for t in txs if abs(float(t["downlink_low"]) - mhz * 1e6) <= tol_hz]
        listed = ", ".join("%.3f%s" % (float(t["downlink_low"]) / 1e6, "" if _state(t) == "active" else " (inactive)") for t in txs) or "none"
        notes = []
        if not sn:
            notes.append("transmitters only, no satellite entry")
        elif name and norm(name) != norm(sn) and not norm(sn).startswith("OBJECT"):
            notes.append("NAME DIFFERS (ours %s)" % name)
        elif norm(sn).startswith("OBJECT"):
            notes.append("placeholder name")
        if near:
            notes.append("LoRa within %.0f kHz of our channel" % (tol_hz / 1e3))
            verdict = "agrees" if not notes[0].startswith("NAME") else "name"
        elif txs:
            notes.append("NO LoRa NEAR OUR CHANNEL")
            verdict = "channel"
        else:
            notes.append("no LoRa transmitter listed")
            verdict = "none"
        out.append((head, "DB: %s | %s | %s | LoRa listed: %s | %s" % (sn or "-", sid or "-", status or "-", listed, "; ".join(notes)) + tgs, verdict))
    return out


def reverse(db, launches, tol_hz):
    chans = [(mhz, norad, launch, obj, tag) for launch, obj, norad, tag, _n, mhz in OURS]
    out = []
    for launch in launches:
        lo, hi = RANGES[launch]
        for norad in sorted(k for k in set(db.tx) | set(db.sats) if lo <= k <= hi):
            sn = db.name(norad)[0]
            seen = set()
            for t in lora_txs(db, norad):
                f = float(t["downlink_low"]) / 1e6
                if (round(f, 4), _state(t)) in seen:                  # the DB often lists the same transmitter several times
                    continue
                seen.add((round(f, 4), _state(t)))
                near = sorted((abs(f - c[0]), c) for c in chans if abs(f - c[0]) * 1e6 <= tol_hz)
                if not near:
                    verdict, text = "ours-none", "no channel of ours here"
                else:
                    c = near[0][1]
                    dk = abs(f - c[0]) * 1e3
                    if c[1] == norad:
                        verdict, text = "ok", "= our %s %s `%s` (%.3f MHz, %.0f kHz)" % (c[2], c[3], c[4], c[0], dk)
                    else:
                        verdict, text = "MISMATCH", "near our %s %s `%s` (NORAD %d, %.3f MHz, %.0f kHz away)" % (c[2], c[3], c[4], c[1], c[0], dk)
                out.append(("%d %-20s LoRa %.3f MHz%s" % (norad, (sn or "-")[:20], f, "" if _state(t) == "active" else " (inactive)"), text, verdict))
    return out


def main(argv=None, db=None, tg=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--launches", nargs="+", default=["2024-199", "2025-155", "2025-313", "2026-257"], choices=sorted(RANGES))
    ap.add_argument("--tol", type=float, default=60.0, help="kHz: how close a DB transmitter must be to our channel (default 60)")
    ap.add_argument("--tol-rev", type=float, default=15.0, help="kHz: reverse check, how close counts as the same channel (default 15; a Doppler shift alone is up to 10)")
    ap.add_argument("--cache-dir", default=".", help="where satnogs-db-*.json is kept (default: here)")
    a = ap.parse_args(argv)
    if db is None:
        import satnogs_db
        db = satnogs_db.SatnogsDB(a.cache_dir)
        if not db.load():
            print("could not load the SatNOGS DB: %s" % (db.error or "empty answer"))
            return 1
    if tg is None:
        import tinygs_list
        tg = tinygs_list.TinyGS(a.cache_dir)
        if not tg.load():
            print("could not load the TinyGS list (%s); TinyGS is left out" % (tg.error or "empty answer"))
    tol = a.tol * 1e3
    print("=== forward: our table against the DB, by NORAD (our channel +-%.0f kHz)" % a.tol)
    counts = {}
    for head, text, v in forward(db, a.launches, tol, tg):
        counts[v] = counts.get(v, 0) + 1
        print(head + ("" if v == "agrees" else "   <--") + "\n      " + text)
    print("\n=== reverse: every LoRa transmitter the DB lists for these launches' NORAD numbers")
    rc = {}
    for head, text, v in reverse(db, a.launches, a.tol_rev * 1e3):
        rc[v] = rc.get(v, 0) + 1
        print("%-52s %s%s" % (head, text, "   <--" if v == "MISMATCH" else ""))
    print("\nforward: %s;  reverse: %s" % (", ".join("%d %s" % (n, k) for k, n in sorted(counts.items())) or "nothing",
                                          ", ".join("%d %s" % (n, k) for k, n in sorted(rc.items())) or "nothing"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
