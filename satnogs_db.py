# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Read-only look at the SatNOGS DB (https://db.satnogs.org) to check what the identification guessed.

Two bulk downloads (all satellites, all transmitters), cached for a day next to the detection log, then local lookups:

    db = SatnogsDB(cache_dir); db.load()
    db.name(64882)                 # -> ("CSTP-4.3", "EVPS-3932-6760-8444-4986", "in orbit")
    db.lora_near(64882, 436.9e6)   # -> dict(status="lora", text="LoRa 436.905 MHz")

lora_near() status: "lora" (a LoRa transmitter within 60 kHz), "lora-inactive", "other" (transmitters listed, none
LoRa at that frequency), "none" (satellite known, no transmitter listed), "absent" (not in the DB), "unknown" (DB not
loaded).  Entries are found by norad_cat_id or by norad_follow_id, since a new object can sit under a temporary id.
"""
import json
import os
import time
import urllib.request

from version import __version__

API = "https://db.satnogs.org/api/"
CACHE_S = 86400.0
TOL_HZ = 60e3


def _get_json(url, timeout=120, limit=80 * 1024 * 1024):
    req = urllib.request.Request(url, headers={"User-Agent": f"lorascan/{__version__}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read(limit))
    return data["results"] if isinstance(data, dict) and "results" in data else data


def _modem(t):
    """(sf, bw_hz) a LoRa transmitter entry states, None where it says nothing: BW in the baud field or the
    description ('SF=10 BW=125 kHz'), SF in the description."""
    import re
    txt = str(t.get("description") or "")
    m = re.search(r"\bSF\s*[=:]?\s*(\d{1,2})\b", txt, re.I)
    sf = int(m.group(1)) if m else None
    bw = None
    try:
        b = float(t.get("baud") or 0)
        if 7800 <= b <= 500000:
            bw = b
    except (TypeError, ValueError):
        pass
    if bw is None:
        m = re.search(r"\bBW\s*[=:]?\s*(\d+(?:\.\d+)?)\s*k", txt, re.I)
        bw = float(m.group(1)) * 1e3 if m else None
    return sf, bw


def _is_lora(t):
    return any("lora" in str(t.get(k) or "").lower() for k in ("mode", "downlink_mode", "description"))


class SatnogsDB:
    def __init__(self, cache_dir=".", get=_get_json, now=time.time, api=API):
        self.dir, self.get, self.now, self.api = cache_dir, get, now, api
        self.sats, self.tx, self.loaded, self.error = {}, {}, False, ""

    def _list(self, what):
        path = os.path.join(self.dir, f"satnogs-db-{what}.json")
        if os.path.exists(path) and self.now() - os.path.getmtime(path) < CACHE_S:
            try:
                return json.load(open(path))
            except (OSError, ValueError):
                pass
        data = self.get(f"{self.api}{what}/?format=json")
        try:
            tmp = path + ".tmp"
            json.dump(data, open(tmp, "w"))
            os.replace(tmp, path)
        except OSError:
            pass
        return data

    def load(self):
        try:
            sats, txs = self._list("satellites"), self._list("transmitters")
        except Exception as e:                              # noqa: BLE001
            self.error = f"{type(e).__name__}: {e}"
            return False
        self.sats, self.tx = {}, {}
        for s in sats:
            for k in ("norad_cat_id", "norad_follow_id"):
                if s.get(k):
                    self.sats.setdefault(int(s[k]), []).append(s)
        for t in txs:
            for k in ("norad_cat_id", "norad_follow_id"):
                if t.get(k):
                    self.tx.setdefault(int(t[k]), []).append(t)
        self.loaded = bool(self.sats)
        return self.loaded

    def name(self, norad):
        e = self.sats.get(int(norad))
        if not e:
            return "", "", ""
        e = e[0]
        return e.get("name") or "", e.get("sat_id") or "", e.get("status") or ""

    def lora_near(self, norad, f_hz, tol=TOL_HZ):
        if not self.loaded:
            return dict(status="unknown", text="SatNOGS DB not loaded")
        norad = int(norad)
        if norad not in self.sats and norad not in self.tx:
            return dict(status="absent", text="not in the SatNOGS DB")
        txs = self.tx.get(norad, [])
        if not txs:
            return dict(status="none", text="no transmitter listed")
        best = None
        for t in txs:
            lo = t.get("downlink_low")
            if lo and _is_lora(t) and abs(float(lo) - f_hz) <= tol:
                active = t.get("alive") is not False and str(t.get("status") or "active").lower() == "active"
                cand = (not active, abs(float(lo) - f_hz), float(lo), t)
                best = cand if best is None or cand[:3] < best[:3] else best
        if best:
            sf, bw = _modem(best[3])
            return dict(status="lora-inactive" if best[0] else "lora", text=f"LoRa {best[2] / 1e6:.3f} MHz"
                        + (" (inactive)" if best[0] else ""), sf=sf, bw=bw)
        kinds = []
        for t in txs[:3]:
            lo = t.get("downlink_low")
            kinds.append(f"{t.get('mode') or '?'} {float(lo) / 1e6:.3f}" if lo else str(t.get("mode") or "?"))
        return dict(status="other", text="listed: " + ", ".join(kinds) + " (no LoRa here)")
