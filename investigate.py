# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Investigations: pick satellites by NORAD or SatNOGS ID, see their passes, and, if N6RFM/groundtrack runs on the same radio,
decide per pass who gets the radio.

    Store      the list of satellites you are investigating and your per-pass decisions (investigations.json)
    lookup()   NORAD number or SatNOGS ID -> NORAD, name and the frequencies the SatNOGS DB lists
    Groundtrack  reads groundtrack's approved passes (schedule.yaml per station) and whether run_passes.py is running
    find_conflicts()  which of your passes overlap a groundtrack pass
    Executor   at pass time: the scanner sits on the target's channel, or lets go of the radio for groundtrack

groundtrack is optional and read-only here: lorascan never edits its schedule (run_passes.py reads schedule.yaml once, at start).
"""
import errno
import json
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone

MARGIN_S = 60.0         # a pass needs the radio from this long before AOS ...
TAIL_S = 30.0           # ... to this long after LOS
LEASE_S = 30.0          # radio lease asked of the scanner, renewed every tick while a window is open


def _utc(x):
    if isinstance(x, datetime):
        return x if x.tzinfo else x.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(x).replace("Z", "+00:00")).astimezone(timezone.utc)


def pass_key(norad, rise):
    return "%d@%s" % (int(norad), _utc(rise).strftime("%Y-%m-%dT%H:%M:%SZ"))


# ------------------------------------------------------------------------- store
class Store:
    """investigations.json: {"targets": [{norad, name, satnogs_id, f_mhz}], "decisions": {key: who}, "yield": bool}.
    who is "scanner" (the scanner investigates this pass) or "groundtrack" (the scanner keeps off the radio)."""

    def __init__(self, path):
        self.path, self.lock = path, threading.RLock()
        self.data = dict(targets=[], decisions={}, yield_groundtrack=True)
        try:
            with open(path) as f:
                d = json.load(f)
            self.data.update({k: d[k] for k in self.data if k in d})
        except (OSError, ValueError):
            pass

    def save(self):
        with self.lock:
            tmp = self.path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.data, f, indent=1)
            os.replace(tmp, self.path)

    def targets(self):
        with self.lock:
            return [dict(t) for t in self.data["targets"]]

    def add(self, norad, name="", satnogs_id="", f_mhz=None):
        with self.lock:
            for t in self.data["targets"]:
                if t["norad"] == int(norad):
                    t.update({k: v for k, v in (("name", name), ("satnogs_id", satnogs_id), ("f_mhz", f_mhz)) if v})
                    break
            else:
                self.data["targets"].append(dict(norad=int(norad), name=name or "", satnogs_id=satnogs_id or "", f_mhz=f_mhz))
            self.save()

    def set_freq(self, norad, f_mhz):
        with self.lock:
            for t in self.data["targets"]:
                if t["norad"] == int(norad):
                    t["f_mhz"] = float(f_mhz) if f_mhz not in (None, "") else None
            self.save()

    def remove(self, norad):
        with self.lock:
            self.data["targets"] = [t for t in self.data["targets"] if t["norad"] != int(norad)]
            self.data["decisions"] = {k: v for k, v in self.data["decisions"].items() if not k.startswith("%d@" % int(norad))}
            self.save()

    def decide(self, key, who):
        with self.lock:
            if who in ("scanner", "groundtrack"):
                self.data["decisions"][key] = who
            else:
                self.data["decisions"].pop(key, None)
            self.save()

    def decisions(self):
        with self.lock:
            return dict(self.data["decisions"])

    @property
    def yield_groundtrack(self):
        return bool(self.data.get("yield_groundtrack", True))

    def set_yield(self, on):
        with self.lock:
            self.data["yield_groundtrack"] = bool(on)
            self.save()


# ------------------------------------------------------------------------ lookup
def lookup(token, cache_dir, db=None):
    """NORAD number or SatNOGS ID -> dict(norad, name, satnogs_id, freqs_mhz) or dict(error=...).

    A SatNOGS ID looks like EVPS-3932-6760-8444-4986. A new object can sit under a temporary NORAD (norad_follow_id): the real
    number is used when the DB gives one. freqs_mhz are the downlinks the DB lists (informational: you confirm the channel)."""
    token = str(token or "").strip()
    if not token:
        return dict(error="enter a NORAD number or a SatNOGS ID")
    if db is None:
        import satnogs_db
        db = satnogs_db.SatnogsDB(cache_dir)
        try:
            db.load()
        except Exception:                                   # noqa: BLE001
            pass
    sat = None
    if token.isdigit():
        norad = int(token)
        hit = db.sats.get(norad)
        sat = hit[0] if hit else None
    else:
        want = token.upper()
        for lst in db.sats.values():
            for s in lst:
                if str(s.get("sat_id") or "").upper() == want:
                    sat = s
                    break
            if sat:
                break
        if sat is None:
            return dict(error="SatNOGS ID %s not found%s" % (token, "" if db.loaded else " (the SatNOGS DB could not be loaded: " + (db.error or "no cache") + ")"))
        norad = int(sat.get("norad_cat_id") or sat.get("norad_follow_id") or 0)
        if not norad:
            return dict(error="%s has no NORAD number yet in the SatNOGS DB" % token)
    freqs = sorted({round(float(t["downlink_low"]) / 1e6, 4) for t in db.tx.get(norad, []) if t.get("downlink_low")})
    return dict(norad=norad, name=(sat or {}).get("name") or "", satnogs_id=(sat or {}).get("sat_id") or "", freqs_mhz=freqs)


# ------------------------------------------------------------------- groundtrack
def _pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError as e:
        return e.errno == errno.EPERM


def _station_dirs(root):
    """{station name: folder}: radios.yaml's stations, or the folder itself for the classic single-station layout."""
    import yaml
    rp = os.path.join(root, "radios.yaml")
    if os.path.exists(rp):
        try:
            with open(rp) as f:
                st = (yaml.safe_load(f) or {}).get("stations") or {}
            return {n: os.path.join(root, str((v or {}).get("dir") or n)) for n, v in st.items()}
        except (OSError, yaml.YAMLError):
            return {}
    return {os.path.basename(os.path.abspath(root)) or "groundtrack": root}


def _serials(path):
    """Radio serials a flowgraph (.grc) names."""
    try:
        with open(path) as f:
            return {m.lower() for m in re.findall(r"serial=([0-9A-Fa-f]+)", f.read())}
    except OSError:
        return set()


class Groundtrack:
    """Read-only view of a groundtrack checkout. `serial` is the scanner's radio (None when unknown, e.g. behind a spyserver):
    then every approved pass counts as using it, unless `stations` limits it. A satellite whose flowgraph names a different
    radio serial than the scanner's is left out."""

    def __init__(self, root, serial=None, stations=None):
        self.root = os.path.expanduser(root) if root else None
        self.serial = serial.lower() if serial else None
        self.only = {s.upper() for s in stations} if stations else None

    def configured(self):
        return bool(self.root) and os.path.isdir(self.root)

    def _uses_radio(self, folder, sat_script):
        if not self.serial:
            return True
        grc = os.path.join(folder, str(sat_script)[:-3] + ".grc") if sat_script and str(sat_script).endswith(".py") else None
        ser = _serials(grc) if grc else set()
        return not ser or self.serial in ser

    def status(self):
        """[{station, running, pid}] for the stations that could use the scanner's radio."""
        out = []
        if not self.configured():
            return out
        for name, folder in _station_dirs(self.root).items():
            if self.only and name.upper() not in self.only:
                continue
            pid = None
            try:
                with open(os.path.join(folder, "run_passes.lock")) as f:
                    pid = int(f.read().strip())
            except (OSError, ValueError):
                pass
            out.append(dict(station=name, running=bool(pid and _pid_alive(pid)), pid=pid))
        return out

    def passes(self, now=None, hours=72.0):
        """Approved groundtrack passes ending after `now` and starting within `hours`, on the scanner's radio:
        [dict(station, name, norad, aos, los)]. Stations whose run_passes.py is not running are included (marked running=False)
        so the page can say 'scheduled, but groundtrack is not running'."""
        import yaml
        now = now or datetime.now(timezone.utc)
        out = []
        if not self.configured():
            return out
        running = {s["station"]: s["running"] for s in self.status()}
        for name, folder in _station_dirs(self.root).items():
            if name not in running:
                continue
            try:
                with open(os.path.join(folder, "satellites.yaml")) as f:
                    sats = {int(s["norad"]): s for s in (yaml.safe_load(f) or {}).get("satellites") or [] if "norad" in s}
                with open(os.path.join(folder, "schedule.yaml")) as f:
                    sched = (yaml.safe_load(f) or {}).get("passes") or []
            except (OSError, yaml.YAMLError, ValueError, TypeError):
                continue
            for p in sched:
                try:
                    if not p.get("approved"):
                        continue
                    aos, los, norad = _utc(p["aos"]), _utc(p["los"]), int(p["norad"])
                except (KeyError, ValueError, TypeError):
                    continue
                if los < now or aos > now + timedelta(hours=hours):
                    continue
                sat = sats.get(norad, {})
                if not self._uses_radio(folder, sat.get("script")):
                    continue
                out.append(dict(station=name, running=running[name], name=sat.get("name") or p.get("name") or str(norad),
                                norad=norad, aos=aos, los=los))
        out.sort(key=lambda r: r["aos"])
        return out


def find_conflicts(rise, set_, gt_passes, margin_s=MARGIN_S, tail_s=TAIL_S):
    """The groundtrack passes whose time overlaps [rise - margin, set + tail]."""
    a, b = _utc(rise) - timedelta(seconds=margin_s), _utc(set_) + timedelta(seconds=tail_s)
    return [g for g in gt_passes if g["aos"] - timedelta(seconds=margin_s) < b and g["los"] + timedelta(seconds=tail_s) > a]


# ---------------------------------------------------------------------- executor
class Executor:
    """Every few seconds: does anything need the radio right now?

    - a pass you gave to "scanner" (and whose target has a channel): lock the scanner's slice that covers it
    - a groundtrack pass on the shared radio: keep the scanner off the radio (when `yield` is on, or you gave it to groundtrack),
      unless a pass you gave to the scanner overlaps it
    - otherwise: if the scanner was locked by this executor, sweep again

    `plan()` returns the current list of investigation passes (dict with norad, rise, set, key); `gt()` the groundtrack passes."""

    def __init__(self, engine, store, plan, gt, now=lambda: datetime.now(timezone.utc)):
        self.e, self.store, self.plan, self.gt, self.now = engine, store, plan, gt, now
        self.locked = False
        self.state = dict(action="idle", why="")
        self.stop = threading.Event()

    def _slice_for(self, f_hz):
        usable = getattr(self.e.cfg, "usable_hz", 2.0e6)
        best = None
        for i, c in enumerate(self.e.centers):
            d = abs(c - f_hz)
            if d <= usable / 2 and (best is None or d < best[0]):
                best = (d, i)
        return None if best is None else best[1]

    def desired(self):
        """-> (action, detail): ("scan", idx), ("yield", text), or ("sweep", "")."""
        now = self.now()
        decisions = self.store.decisions()
        freq = {t["norad"]: t.get("f_mhz") for t in self.store.targets()}
        mine = []
        for p in self.plan():
            if decisions.get(p["key"]) == "scanner" and _utc(p["rise"]) - timedelta(seconds=MARGIN_S) <= now <= _utc(p["set"]) + timedelta(seconds=TAIL_S):
                mine.append(p)
        for p in mine:
            f = freq.get(p["norad"])
            idx = self._slice_for(float(f) * 1e6) if f else None
            if idx is not None:
                return "scan", dict(idx=idx, norad=p["norad"], text="investigating %s" % p["key"])
        for g in self.gt():
            if not g.get("running", True):                  # scheduled, but nothing is running it: the radio stays ours
                continue
            if g["aos"] - timedelta(seconds=MARGIN_S) <= now <= g["los"] + timedelta(seconds=TAIL_S):
                overlap = any(g in find_conflicts(p["rise"], p["set"], [g]) for p in mine)
                gave = any(decisions.get(p["key"]) == "groundtrack" and g in find_conflicts(p["rise"], p["set"], [g]) for p in self.plan())
                if (self.store.yield_groundtrack or gave) and not overlap:
                    return "yield", "groundtrack %s %s" % (g["station"], g["name"])
        return "sweep", ""

    def tick(self):
        action, detail = self.desired()
        if action == "yield":
            self.e.hold(LEASE_S, "investigations")
            self.state = dict(action="yield", why=detail)
            self.locked = False
        elif action == "scan":
            if self.e.hold_wanted():
                self.e.release()
            if self.e.mode != "lock" or self.e.idx != detail["idx"]:
                self.e.set_mode("lock", detail["idx"])
            self.locked = True
            self.state = dict(action="scan", why=detail["text"])
        else:
            if self.e.hold_wanted() and self.state["action"] == "yield":
                self.e.release()
            if self.locked:
                self.e.set_mode("sweep")
                self.locked = False
            self.state = dict(action="idle", why="")
        return self.state

    def run(self, every=5.0):
        while not self.stop.wait(every):
            try:
                self.tick()
            except Exception as e:                          # noqa: BLE001
                self.state = dict(action="error", why="%s: %s" % (type(e).__name__, e))

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="investigate").start()
