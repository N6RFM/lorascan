# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Name the Tianqi satellite behind a decoded frame (400.265 MHz, LoRa SF10/125k, LDRO).

A Tianqi frame is 100 bytes with only the first nine used:  eb  cc cc  10  kk kk kk  NN  g0  00 ...
byte 7 (NN) is a satellite number, but it is not always the CelesTrak TIANQI-n number.  So the number is used as a
group key instead: for every frame carrying the same NN, the satellites that were above the horizon at every one of
those frames are the candidates.  One frame leaves several, a few frames on different passes usually leave one or two
(neighbours in the same orbit cannot be told apart this way).  See docs/how-it-works.md (Tianqi frames).

    t = Tianqi(elements_path, lat, lon, alt)      # elements optional: without them only "sat #NN" is shown
    t.label(payload_bytes, epoch_seconds)         # "TIANQI-18", "TIANQI-27|35", "TIANQI-17?" (one pass only)
"""
import re
import threading
from datetime import datetime, timezone

MIN_EL = -2.0          # degrees; slack for refraction and ageing elements
PASS_GAP_S = 600.0     # frames more than this apart count as separate passes


def parse(pb):
    """Return dict(sid, grp, clock) for a Tianqi frame, or None.  The zero padding after byte 8 is the strong check:
    a frame that passed its CRC by luck does not have it."""
    if not pb or len(pb) < 9 or pb[0] != 0xEB or pb[3] != 0x10:
        return None
    if pb[8] & 0x0F or not 1 <= pb[7] <= 63 or any(pb[9:]):
        return None
    return dict(sid=pb[7], grp=pb[8], clock=int.from_bytes(pb[4:7], "big"))


class Tianqi:
    def __init__(self, elements=None, lat=None, lon=None, alt=0.0):
        self.elements, self.lat, self.lon, self.alt = elements, lat, lon, alt
        self._lock = threading.Lock()
        self._tq = None                 # {n: [EarthSatellite]} (loaded on first use)
        self._nor = {}                  # {n: [NORAD numbers]}
        self.state = {}                 # sid -> dict(cand=set|None, frames=int, passes=int, last=float)
        self.seen = set()
        self.suspect = 0

    def reload(self):
        """Forget the loaded catalog (after the elements file was replaced); frames learnt so far are kept."""
        with self._lock:
            self._tq = None

    # ---- orbital part ----
    def _load(self):
        if self._tq is not None:
            return self._tq
        self._tq, self._nor = {}, {}
        if self.elements and self.lat is not None:
            try:
                from skyfield.api import load, wgs84
                from retune_scheduler import load_elements
                self._ts = load.timescale()
                self._obs = wgs84.latlon(self.lat, self.lon, self.alt or 0.0)
                for norad, sat in load_elements(self.elements, self._ts).items():
                    m = re.search(r"TIANQI[\s_-]*0*(\d+)", getattr(sat, "name", "") or "", re.I)
                    if m:
                        self._tq.setdefault(int(m.group(1)), []).append(sat)
                        self._nor.setdefault(int(m.group(1)), []).append(int(norad))
            except Exception:                                   # noqa: BLE001
                self._tq = {}
        return self._tq

    def above(self, t):
        """Set of TIANQI numbers above the horizon at epoch time t (None if there are no elements)."""
        tq = self._load()
        if not tq:
            return None
        tt = self._ts.from_datetime(datetime.fromtimestamp(t, timezone.utc))
        return {n for n, sats in tq.items()
                if max(float((s - self._obs).at(tt).altaz()[0].degrees) for s in sats) >= MIN_EL}

    # ---- frames ----
    def add(self, pb, t):
        """Record one CRC-valid frame (once per frame).  Returns the parse, or None if it is not a Tianqi frame."""
        p = parse(pb)
        key = (round(t, 1), bytes(pb[:9]).hex()) if pb else None
        with self._lock:
            if p is None:
                if key not in self.seen:
                    self.seen.add(key)
                    self.suspect += 1
                return None
            if key in self.seen:
                return p
            self.seen.add(key)
            ab = self.above(t)
            s = self.state.setdefault(p["sid"], dict(cand=None, frames=0, passes=0, last=None, conflict=0, hex=[]))
            s["frames"] += 1
            s["hex"].append((t, bytes(pb).hex()))
            if s["last"] is None or t - s["last"] > PASS_GAP_S:
                s["passes"] += 1
            s["last"] = t
            if ab is not None:
                new = ab if s["cand"] is None else s["cand"] & ab
                if new:
                    s["cand"] = new
                else:
                    s["conflict"] += 1      # nothing was above the horizon for all frames: old elements, or not Tianqi
        return p

    def seed(self, rows):
        """Feed the frames already in the log (oldest first), so a restart keeps what was learnt."""
        # only the Tianqi channel (SF10 near 400.25 MHz, as in classify.quick_label): any other CRC-ok frame in the log would
        # otherwise count as "an odd Tianqi layout" and fill the report with a false warning
        for r in sorted((r for r in rows if r.get("crc_ok") and r.get("payload_hex") and r.get("sf") == 10
                         and 400.15e6 <= (r.get("f_hz") or 0) <= 400.40e6), key=lambda r: r["t"]):
            try:
                t = datetime.fromisoformat(r["t"].replace("Z", "+00:00")).timestamp()
                self.add(bytes.fromhex(r["payload_hex"]), t)
            except (ValueError, KeyError):
                continue

    def confirmed(self):
        """Satellites named beyond doubt: one candidate, seen on two or more passes.  [dict(n, norad, name, frames)]
        with frames as (epoch, hex).  Needs the elements (for the NORAD number)."""
        self._load()
        out = []
        for sid, s in sorted(self.state.items()):
            c = self.candidates(sid)
            if len(c) == 1 and s["passes"] >= 2 and self._nor.get(c[0]):
                out.append(dict(n=c[0], norad=self._nor[c[0]][0], name=f"TIANQI-{c[0]}", frames=list(s["hex"])))
        return out

    def candidates(self, sid):
        s = self.state.get(sid)
        return sorted(s["cand"]) if s and s["cand"] else []

    def name(self, sid):
        """'TIANQI-18' (confirmed: one candidate over two or more passes), 'TIANQI-17?' (one candidate, one pass),
        'TIANQI-27|35' (neighbours), or 'Tianqi byte 7=18 (unnamed)' when it cannot be said (18 is the byte value, not a satellite number)."""
        s = self.state.get(sid)
        c = self.candidates(sid)
        if not c:
            return f"Tianqi byte 7={sid} (unnamed)"
        if len(c) == 1:
            return f"TIANQI-{c[0]}" + ("" if s["passes"] >= 2 else "?")
        if len(c) <= 3:
            return "TIANQI-" + "|".join(str(n) for n in c) + ("" if s["passes"] >= 2 else "?")
        return f"Tianqi byte 7={sid} (unnamed)"

    def label(self, pb, t):
        """Short label for the live table.  Records the frame as a side effect (once)."""
        p = self.add(pb, t)
        if p is None:
            return "Tianqi? odd layout (CRC may be false)"
        return self.name(p["sid"])

    def summary(self):
        out = []
        for sid in sorted(self.state):
            s = self.state[sid]
            out.append(dict(sid=sid, frames=s["frames"], passes=s["passes"], cand=self.candidates(sid),
                            conflict=s["conflict"], name=self.name(sid)))
        return out

    def report_lines(self):
        if not self.state and not self.suspect:
            return []
        L = ["", "TIANQI  (byte 7 of the frame names the satellite; candidates are the TIANQI satellites above the "
                 "horizon at every frame with that byte)"]
        for s in self.summary():
            c = " or ".join(f"TIANQI-{n}" for n in s["cand"]) or "no elements"
            how = "confirmed" if len(s["cand"]) == 1 and s["passes"] >= 2 else \
                ("one pass only" if s["passes"] < 2 else "neighbours, not separable")
            L.append(f"  byte 7 = {s['sid']:2d}  {s['frames']:3d} frames, {s['passes']} pass(es)  {c}  [{how}]"
                     + (f"  ({s['conflict']} frame(s) conflicted)" if s["conflict"] else ""))
        if self.suspect:
            L.append(f"  {self.suspect} CRC-ok frame(s) in the Tianqi layout check failed (likely false CRC passes)")
        return L
