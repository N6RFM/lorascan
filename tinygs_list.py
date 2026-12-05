# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""The satellites the TinyGS network tracks (LoRa and FSK), from the list TinyGS publishes for its own stations:

    https://api.tinygs.com/v1/tinygs_supported.txt      three-line elements, name then TLE

Used by identify as a second opinion: a candidate that TinyGS lists is a known LoRa/FSK satellite.  The list holds names
and catalogue numbers only; the per-satellite modem settings (api.tinygs.com/v3/satellites) are not available to
scripts (the site blocks them by TLS fingerprint), so no frequency is checked from TinyGS.

    tg = TinyGS(cache_dir); tg.load()
    tg.find(64882, "2025-155G", "CSTP-4.3")  -> dict(listed=True, name="CSTP 4.3", how="norad")
"""
import os
import re
import time
import urllib.request

from version import __version__

URL = "https://api.tinygs.com/v1/tinygs_supported.txt"
CACHE_S = 86400.0
_ALPHA5 = "ABCDEFGHJKLMNPQRSTUVWXYZ"          # no I, no O: A=10 ... Z=33


def catalog_number(field):
    """Catalogue number from columns 3-7 of TLE line 1, including the Alpha-5 form (A0001 = 100001)."""
    f = field.strip()
    if len(f) == 5 and f[0].isalpha() and f[0].upper() in _ALPHA5 and f[1:].isdigit():
        return (_ALPHA5.index(f[0].upper()) + 10) * 10000 + int(f[1:])
    return int(f) if f.isdigit() else None


def parse(text):
    """[(name, norad)] from three-line elements."""
    out, lines = [], [l.rstrip() for l in text.splitlines()]
    for i, l in enumerate(lines):
        if l.startswith("1 ") and len(l) >= 7 and i >= 1 and i + 1 < len(lines) and lines[i + 1].startswith("2 "):
            n = catalog_number(l[2:7])
            name = re.sub(r"^0 ", "", lines[i - 1]).strip()
            if n is not None and name:
                out.append((name, n))
    return out


def band_tags(f_hz):
    """The band numbers TinyGS puts in names (433, 868, 915 ...) that a frequency belongs to."""
    f = f_hz / 1e6
    for lo, hi, tags in ((137, 138.5, ("137",)), (395, 410, ("400", "401")), (420, 450, ("433", "435", "436", "437")),
                         (450, 470, ("450", "465")), (860, 880, ("868",)), (900, 930, ("915",)), (2300, 2500, ("2400", "2.4"))):
        if lo <= f <= hi:
            return tags
    return ()


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": f"lorascan/{__version__}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(5 * 1024 * 1024).decode("utf-8", "replace")


class TinyGS:
    def __init__(self, cache_dir=".", get=_fetch, now=time.time):
        self.dir, self.get, self.now = cache_dir, get, now
        self.by_norad, self.by_name, self.loaded, self.error = {}, {}, False, ""
        self.names_by_norad = {}

    def load(self):
        path = os.path.join(self.dir, "tinygs-supported.txt")
        try:
            if os.path.exists(path) and self.now() - os.path.getmtime(path) < CACHE_S:
                text = open(path).read()
            else:
                text = self.get()
                try:
                    open(path + ".tmp", "w").write(text)
                    os.replace(path + ".tmp", path)
                except OSError:
                    pass
        except Exception as e:                              # noqa: BLE001
            self.error = f"{type(e).__name__}: {e}"
            return False
        for name, n in parse(text):
            self.by_norad[n] = name
            self.names_by_norad.setdefault(n, [])
            if name not in self.names_by_norad[n]:
                self.names_by_norad[n].append(name)
            self.by_name[_norm(name)] = (name, n)
        self.loaded = bool(self.by_norad)
        return self.loaded

    def pick(self, norad, f_hz=None):
        """One satellite can be listed several times, one per band it transmits in (KOSAR 1.5 433 and KOSAR 1.5 868 share
        a catalogue number).  With the heard frequency, take the entry whose name carries that band's number."""
        names = self.names_by_norad.get(int(norad)) or []
        if len(names) > 1 and f_hz:
            tags = band_tags(f_hz)
            for nm in names:
                if any(re.search(r"(?<!\d)%s(?!\d)" % t, nm) for t in tags):
                    return nm
        return self.by_norad.get(int(norad), "")

    def find(self, norad, *names, f_hz=None):
        if not self.loaded:
            return dict(listed=False, name="", how="")
        if int(norad) in self.by_norad:
            return dict(listed=True, name=self.pick(norad, f_hz), how="norad")
        for n in names:
            k = _norm(n)
            if len(k) >= 4 and k in self.by_name:
                return dict(listed=True, name=self.by_name[k][0], how="name")
        return dict(listed=False, name="", how="")
