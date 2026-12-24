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
import socket
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

MARGIN_S = 60.0         # a pass needs the radio from this long before AOS ...
TAIL_S = 30.0           # ... to this long after LOS
PRE_S = 180.0          # the rotor is pointed at a pass's start this long before AOS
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
        self.data = dict(targets=[], decisions={}, min_el=10.0)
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

    def add(self, norad, name="", satnogs_id="", f_mhz=None, via=""):
        """via = how the person named it: "norad" or "satnogs" (shown on the chip); "" when picked from a list."""
        with self.lock:
            for t in self.data["targets"]:
                if t["norad"] == int(norad):
                    t.update({k: v for k, v in (("name", name), ("satnogs_id", satnogs_id), ("f_mhz", f_mhz), ("via", via)) if v})
                    break
            else:
                self.data["targets"].append(dict(norad=int(norad), name=name or "", satnogs_id=satnogs_id or "", f_mhz=f_mhz,
                                                 via=via or ""))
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

    def rotor_on(self, default=False):
        with self.lock:
            v = self.data.get("rotor")
            return bool(default) if v is None else bool(v)

    def set_rotor(self, on):
        with self.lock:
            self.data["rotor"] = bool(on)
            self.save()

    def park(self, default=None):
        """(az, el) to park the antenna at when idle, or None.  A saved choice wins over the --park default; a saved
        empty choice (cleared on the page) means no parking."""
        with self.lock:
            v = self.data.get("park", "unset")
        if v == "unset":
            return None if default is None else (float(default[0]), float(default[1]))
        return None if not v else (float(v["az"]), float(v["el"]))

    def set_park(self, az, el):
        """Save the park position; az, el = None clears it. Raises ValueError for a position the rotor cannot take."""
        with self.lock:
            if az is None or el is None or az == "" or el == "":
                self.data["park"] = None
            else:
                az, el = float(az), float(el)
                if not (0.0 <= az <= 360.0 and 0.0 <= el <= 90.0):
                    raise ValueError("azimuth must be 0 to 360 and elevation 0 to 90")
                self.data["park"] = dict(az=az, el=el)
            self.save()

    def min_el(self):
        with self.lock:
            return float(self.data.get("min_el", 10.0))

    def set_min_el(self, v):
        with self.lock:
            self.data["min_el"] = max(0.0, min(float(v), 80.0))
            self.save()

    def decisions(self):
        with self.lock:
            return dict(self.data["decisions"])


# ------------------------------------------------------------------------ family / heard
def family_from_elements(path, prefix):
    """[(norad, name)] of the objects in a JSON (OMM) elements file whose international designator starts with `prefix`."""
    out = []
    try:
        with open(path) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return out
    for o in data if isinstance(data, list) else []:
        try:
            if str(o.get("OBJECT_ID", "")).startswith(prefix):
                out.append((int(o["NORAD_CAT_ID"]), str(o.get("OBJECT_ID") or o.get("OBJECT_NAME") or "")))
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
    return sorted(set(out))


def _log_time(t):
    try:
        d = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def heard(log_path, passes, f_by_norad, tail_bytes=6_000_000, chan_khz=30.0):
    """{pass key: (bursts, crc_ok)}: detections logged during each pass (a minute either side), within chan_khz of the
    target's channel when it has one. Reads only the end of the log."""
    out = {p["key"]: [0, 0] for p in passes}
    if not passes:
        return {}
    try:
        with open(log_path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - tail_bytes))
            raw = f.read().decode("utf-8", "replace").splitlines()
        if size > tail_bytes:
            raw = raw[1:]
    except OSError:
        return {k: tuple(v) for k, v in out.items()}
    wins = [(p["key"], _utc(p["rise"]) - timedelta(seconds=MARGIN_S), _utc(p["set"]) + timedelta(seconds=TAIL_S), p["norad"]) for p in passes]
    for line in raw:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        t = _log_time(r.get("t"))
        if t is None:
            continue
        for key, a, b, norad in wins:
            if a <= t <= b:
                f = f_by_norad.get(norad)
                if f and abs(float(r.get("f_hz", 0)) / 1e6 - float(f)) * 1000.0 > chan_khz:
                    continue
                out[key][0] += 1
                out[key][1] += 1 if r.get("crc_ok") else 0
    return {k: tuple(v) for k, v in out.items()}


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
    return dict(norad=norad, name=(sat or {}).get("name") or "", satnogs_id=(sat or {}).get("sat_id") or "", freqs_mhz=freqs,
                kind="norad" if token.isdigit() else "satnogs")


# ------------------------------------------------------------------- groundtrack
FROM_ELEV_EARLY_S = 600.0    # groundtrack's record_from_elev_deg starts a flowgraph when the satellite rises through that elevation:
                             # up to about this long before the scheduled AOS (keep off the radio for that long)


def early_start_s(sat):
    """Seconds before its scheduled AOS that groundtrack starts this satellite's flowgraph, from its satellites.yaml entry:
    record_lead_min (0 to 30 minutes) or, when record_from_elev_deg is set (a number from 0 up to min_elev_deg), up to
    FROM_ELEV_EARLY_S; the larger of the two. 0 when neither is set or the values make no sense (groundtrack ignores those too)."""
    def num(v):
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    early = 0.0
    lead = num(sat.get("record_lead_min")) if sat else None
    if lead is not None and 0 < lead <= 30:
        early = lead * 60.0
    frm, top = (num(sat.get("record_from_elev_deg")), num(sat.get("min_elev_deg"))) if sat else (None, None)
    if frm is not None and frm >= 0 and (top is None or frm < top):
        early = max(early, FROM_ELEV_EARLY_S)
    return early
def _pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError as e:
        return e.errno == errno.EPERM


_YCACHE = {}


def _yload(path):
    """yaml.safe_load of `path`, parsed again only when the file changes (PyYAML is slow, and these files are read every second)."""
    import yaml
    st = os.stat(path)
    key = (st.st_mtime_ns, st.st_size)
    hit = _YCACHE.get(path)
    if hit and hit[0] == key:
        return hit[1]
    with open(path) as f:
        data = yaml.load(f, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}
    _YCACHE[path] = (key, data)
    return data


def _station_dirs(root):
    """{station name: folder}: radios.yaml's stations, or the folder itself for the classic single-station layout."""
    import yaml
    rp = os.path.join(root, "radios.yaml")
    if os.path.exists(rp):
        try:
            st = _yload(rp).get("stations") or {}
            return {n: os.path.join(root, str((v or {}).get("dir") or n)) for n, v in st.items()}
        except (OSError, yaml.YAMLError):
            return {}
    return {os.path.basename(os.path.abspath(root)) or "groundtrack": root}


_SCACHE = {}


def _serials(path):
    """Radio serials a flowgraph (.grc) names (cached until the file changes)."""
    try:
        st = os.stat(path)
        hit = _SCACHE.get(path)
        if hit and hit[0] == (st.st_mtime_ns, st.st_size):
            return hit[1]
        v = _serials_read(path)
        _SCACHE[path] = ((st.st_mtime_ns, st.st_size), v)
        return v
    except OSError:
        return set()


def _serials_read(path):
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

    def passes(self, now=None, hours=72.0, include_other=False):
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
                sats = {}                       # several entries can share a NORAD (ASRTU-1 has three): the first enabled one wins
                for s in _yload(os.path.join(folder, "satellites.yaml")).get("satellites") or []:
                    if "norad" in s and (int(s["norad"]) not in sats or (sats[int(s["norad"])].get("enabled") is False and s.get("enabled") is not False)):
                        sats[int(s["norad"])] = s
                sched = _yload(os.path.join(folder, "schedule.yaml")).get("passes") or []
            except (OSError, yaml.YAMLError, ValueError, TypeError):
                continue
            for p in sched:
                try:
                    if not p.get("approved"):
                        continue
                    aos, los, norad = _utc(p["aos"]), _utc(p["los"]), int(p["norad"])
                except (KeyError, ValueError, TypeError):
                    continue
                sat = sats.get(norad, {})
                early = early_start_s(sat)
                scheduled_aos, aos = aos, aos - timedelta(seconds=early)     # the radio is needed from when the flowgraph starts
                if los < now or aos > now + timedelta(hours=hours):
                    continue
                other = not self._uses_radio(folder, sat.get("script"))     # another radio on the same antenna
                if other and not include_other:
                    continue
                out.append(dict(station=name, running=running[name], name=sat.get("name") or p.get("name") or str(norad),
                                norad=norad, aos=aos, los=los, other=other, scheduled_aos=scheduled_aos, early_s=early))
        out.sort(key=lambda r: r["aos"])
        return out


def find_conflicts(rise, set_, gt_passes, margin_s=MARGIN_S, tail_s=TAIL_S):
    """The groundtrack passes whose time overlaps [rise - margin, set + tail]."""
    a, b = _utc(rise) - timedelta(seconds=margin_s), _utc(set_) + timedelta(seconds=tail_s)
    return [g for g in gt_passes if g["aos"] - timedelta(seconds=margin_s) < b and g["los"] + timedelta(seconds=tail_s) > a]


def gt_rows(gtp, clash=()):
    """Every groundtrack pass as the Investigations page lists it; `clash` holds (station, name, aos) of the ones that overlap a pass of yours."""
    return [dict(station=g["station"], name=g["name"], norad=g["norad"], running=g["running"], aos=g["aos"].isoformat(),
                 los=g["los"].isoformat(), other=bool(g.get("other")), clash=(g["station"], g["name"], g["aos"]) in clash) for g in gtp]


def owner(decision, conflicts):
    """Who gets a pass: what you chose, else groundtrack when it has a running pass in the way, else the scanner."""
    if decision in ("scanner", "groundtrack"):
        return decision
    return "groundtrack" if any(c.get("running", True) for c in conflicts) else "scanner"


# ------------------------------------------------------------------------ rotor
class GroundtrackRotor:
    """Drives the antenna rotor with groundtrack's own code, so it moves exactly as groundtrack would: its Rotctld client, its
    lead-ahead search, its drift thresholds and minimum interval (rot_host/rot_port/rot_threshold_* in the station's
    satellites.yaml, read through its rotor_settings.py), and its pre-positioning. Imported from the groundtrack checkout, so
    a change there changes this too."""

    def __init__(self, root, stations=None):
        import importlib
        import sys
        import yaml
        root = os.path.abspath(os.path.expanduser(root))
        if root not in sys.path:
            sys.path.insert(0, root)
        self.rp = importlib.import_module("run_passes")
        self.settings = importlib.import_module("rotor_settings")
        only = {x.upper() for x in stations} if stations else None
        for name, folder in _station_dirs(root).items():
            if only and name.upper() not in only:
                continue
            try:
                with open(os.path.join(folder, "satellites.yaml")) as f:
                    cfg = yaml.safe_load(f) or {}
            except (OSError, yaml.YAMLError):
                continue
            if "rot_host" in cfg and "rot_port" in cfg:
                self.station, self.cfg = name, cfg
                self.rot = self.rp.Rotctld(cfg["rot_host"], cfg["rot_port"])
                self.limits = self.settings.effective(cfg)
                return
        raise RuntimeError("no station in %s has rot_host/rot_port in its satellites.yaml" % root)

    def preposition(self, sat, observer, ts, aos_dt):
        """Point where the satellite will rise (once), as groundtrack does between passes."""
        el, az = self.rp.elevation_deg(sat, observer, ts.from_datetime(aos_dt))
        self.rot.point(az, max(el, 0.0))

    def track(self, sat, observer, ts, now, los_dt):
        """One tracking decision, as groundtrack's pass loop makes it each second."""
        el, az = self.rp.elevation_deg(sat, observer, ts.from_datetime(now))
        L = self.limits
        self.rp.maybe_update_rotor(self.rot, sat, observer, ts, now, az, el, los_dt, threshold_deg=L["az"],
                                   threshold_az_deg=L["az"], threshold_el_deg=L["el"], min_interval_s=L["interval"])


# ---------------------------------------------------------------------- executor
def _rotor_log(msg):
    """One timestamped line in scan.err for each rotor move, so what happened overnight can be read back."""
    print(time.strftime("%H:%M:%S"), "rotor:", msg, file=sys.stderr, flush=True)


class Executor:
    """Every few seconds: does anything need the radio right now?

    - a target pass that is the scanner's (the default, unless groundtrack has a running pass in the way and you did not
      choose otherwise) and whose target has a channel: lock the scanner's slice that covers it
    - a running groundtrack pass on the shared radio: keep the scanner off the radio, unless a pass of the scanner's overlaps it
    - otherwise: if the scanner was locked by this executor, sweep again

    `plan()` returns the current list of investigation passes (dict with norad, rise, set, key); `gt()` the groundtrack passes."""

    def __init__(self, engine, store, plan, gt, now=lambda: datetime.now(timezone.utc), rotor=None, sat_of=None, rotor_default=False, park_default=None):
        self.park_default, self._need_park, self._trk_key = park_default, False, None
        self.e, self.store, self.plan, self.gt, self.now = engine, store, plan, gt, now
        self.rotor, self.sat_of, self.rotor_text, self._pre_key, self.rotor_default = rotor, sat_of, "", None, rotor_default
        self.locked = False
        self.state = dict(action="idle", why="")
        self.stop = threading.Event()
        self.rotor_lock = threading.Lock()                  # held while the page's rotor test moves the rotor

    def _slice_for(self, f_hz):
        usable = getattr(self.e.cfg, "usable_hz", 2.0e6)
        best = None
        for i, c in enumerate(self.e.centers):
            d = abs(c - f_hz)
            if d <= usable / 2 and (best is None or d < best[0]):
                best = (d, i)
        return None if best is None else best[1]

    def desired(self, gtp=None):
        """-> (action, detail): ("scan", idx), ("yield", text), or ("sweep", "")."""
        now = self.now()
        decisions = self.store.decisions()
        freq = {t["norad"]: t.get("f_mhz") for t in self.store.targets()}
        gtp = self.gt() if gtp is None else gtp
        mine = []
        for p in self.plan():
            if _utc(p["rise"]) - timedelta(seconds=MARGIN_S) <= now <= _utc(p["set"]) + timedelta(seconds=TAIL_S):
                if owner(decisions.get(p["key"]), find_conflicts(p["rise"], p["set"], gtp)) == "scanner":
                    mine.append(p)
        for p in mine:
            f = freq.get(p["norad"])
            idx = self._slice_for(float(f) * 1e6) if f else (0 if len(self.e.centers) == 1 else None)
            if idx is not None:
                return "scan", dict(idx=idx, norad=p["norad"], text="investigating %s" % p["key"])
        for g in gtp:
            if not g.get("running", True):                  # scheduled, but nothing is running it: the radio stays ours
                continue
            if g.get("other"):                              # the other radio has the beam: ours stays on (blind, but nothing to release)
                continue
            if g["aos"] - timedelta(seconds=MARGIN_S) <= now <= g["los"] + timedelta(seconds=TAIL_S):
                if not any(g in find_conflicts(p["rise"], p["set"], [g]) for p in mine):
                    return "yield", "groundtrack %s %s" % (g["station"], g["name"])
        return "sweep", ""

    def tick(self):
        gtp = self.gt()                                     # read once per tick, shared by both steps
        action, detail = self.desired(gtp)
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
        try:
            self._steer(gtp)
        except Exception as e:                              # noqa: BLE001
            self.rotor_text = "rotor error: %s" % e
        try:
            self._park(gtp)
        except Exception as e:                              # noqa: BLE001
            self.rotor_text = "park error: %s" % e
        self.state["rotor"] = self.rotor_text
        return self.state

    def _park(self, gtp=None):
        """When a pass has ended and nothing else is due, send the antenna to the park position, once.  Nothing moves
        at startup, during or just before any pass (the scanner's or a running groundtrack one), or while a test runs."""
        if not self.rotor or self.rotor_lock.locked():
            return
        now = self.now()
        gtp = self.gt() if gtp is None else gtp
        lead = timedelta(seconds=PRE_S)
        decisions = self.store.decisions()
        busy = any(g.get("running", True) and g["aos"] - lead <= now <= g["los"] + timedelta(seconds=TAIL_S) for g in gtp)
        if not busy:
            busy = any(_utc(p["rise"]) - lead <= now <= _utc(p["set"]) + timedelta(seconds=TAIL_S)
                       and owner(decisions.get(p["key"]), find_conflicts(p["rise"], p["set"], gtp)) == "scanner"
                       for p in self.plan())
        if busy:
            self._need_park = True
            return
        pos = self.store.park(self.park_default)
        if self._need_park and pos:
            self.rotor.rot.point(pos[0], pos[1])
            _rotor_log("parked at az %.0f el %.0f (a pass has ended, nothing else is due)" % pos)
            self.rotor_text = "rotor parked at az %.0f el %.0f" % pos
            self._need_park = False
        elif self._need_park:
            self._need_park = False

    def park_now(self):
        """Send the antenna to the park position now (the page's button)."""
        r = self.rotor
        if r is None:
            return dict(ok=False, error="no rotor is configured")
        pos = self.store.park(self.park_default)
        if not pos:
            return dict(ok=False, error="no park position is set")
        if self.rotor_text.startswith("rotor tracking") or self.rotor_text.startswith("rotor pointed"):
            return dict(ok=False, error="the rotor is busy with a pass")
        with self.rotor_lock:
            for _ in range(3):
                r.rot.point(pos[0], pos[1])
                if r.rot.last == pos:
                    break
                time.sleep(0.5)
        _rotor_log("parked at az %.0f el %.0f (Park now)" % pos)
        self.rotor_text = "rotor parked at az %.0f el %.0f" % pos
        return dict(ok=True, msg="Sent the rotor to az %.0f el %.0f." % pos)

    def _steer(self, gtp=None):
        """Point the rotor at the pass the scanner owns, with groundtrack's own strategy: point at the rise position once
        shortly before AOS, then track from AOS on. Never while a running groundtrack pass has the rotor."""
        if not (self.rotor and self.sat_of) or self.rotor_lock.locked():
            return
        if not self.store.rotor_on(self.rotor_default):
            self.rotor_text, self._pre_key = "", None
            return
        now = self.now()
        gtp = self.gt() if gtp is None else gtp
        if any(g.get("running", True) and g["aos"] - timedelta(seconds=MARGIN_S) <= now <= g["los"] + timedelta(seconds=TAIL_S) for g in gtp):
            self.rotor_text = ""
            return
        decisions = self.store.decisions()
        cand = [p for p in self.plan()
                if _utc(p["rise"]) - timedelta(seconds=PRE_S) <= now <= _utc(p["set"]) + timedelta(seconds=TAIL_S)
                and owner(decisions.get(p["key"]), find_conflicts(p["rise"], p["set"], gtp)) == "scanner"]
        if not cand:
            self.rotor_text, self._pre_key = "", None
            return
        active = [p for p in cand if _utc(p["rise"]) <= now]
        p = max(active, key=lambda q: q["max_el"]) if active else min(cand, key=lambda q: q["rise"])
        info = self.sat_of(p["norad"])
        if info is None:
            return
        sat, observer, ts = info
        name = p.get("name") or p["norad"]
        if now < _utc(p["rise"]):
            if self._pre_key != p["key"]:
                self.rotor.preposition(sat, observer, ts, _utc(p["rise"]))
                self._pre_key = p["key"]
                _rotor_log("pointed at the rise of %s" % name)
            self.rotor_text = "rotor pointed at %s's rise" % name
        else:
            if self._trk_key != p["key"]:
                self._trk_key = p["key"]
                _rotor_log("tracking %s" % name)
            self.rotor.track(sat, observer, ts, now, _utc(p["set"]))
            self.rotor_text = "rotor tracking %s" % name

    def rotor_test(self, step=5.0, wait_s=30.0):
        """Nudge the rotor `step` degrees in azimuth through the same code a pass uses, check it moved, send it back."""
        r = self.rotor
        if r is None:
            return dict(ok=False, error="no rotor is configured (the station needs rot_host/rot_port in groundtrack's satellites.yaml)")
        if self.rotor_text.startswith("rotor tracking") or self.rotor_text.startswith("rotor pointed"):
            return dict(ok=False, error="the rotor is busy with a pass")
        with self.rotor_lock:
            pos = r.rot.get_pos()
            if pos is None:
                return dict(ok=False, error="rotctld at %s:%s did not answer" % (r.rot.host, r.rot.port))
            az0, el0 = pos
            target = az0 + (step if az0 + step < 355 else -step)
            r.rot.point(target, el0)
            got, end = None, time.time() + wait_s
            while time.time() < end:
                time.sleep(1.0)
                p = r.rot.get_pos()
                if p and abs(p[0] - target) <= 1.5:
                    got = p
                    break
            for _ in range(3):                              # groundtrack's client drops a command if its connection had gone stale
                r.rot.point(az0, el0)
                if r.rot.last == (az0, el0):
                    break
                time.sleep(0.5)
            if got:
                return dict(ok=True, msg="The rotor moved from az %.0f to az %.0f when told to, and was sent back." % (az0, got[0]))
            last = p[0] if p else None
            return dict(ok=False, error="told the rotor to go from az %.0f to az %.0f but it %s; sent it back." % (az0, target, "stayed at az %.0f" % last if last is not None else "stopped answering"))

    def run(self, every=1.0):
        while not self.stop.wait(every):
            try:
                self.tick()
            except Exception as e:                          # noqa: BLE001
                self.state = dict(action="error", why="%s: %s" % (type(e).__name__, e))

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="investigate").start()
