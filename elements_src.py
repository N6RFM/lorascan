# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Where the orbital elements come from: a list of sources, a minimum wait per source, and a merged result.

The sources live in elements-sources.json next to the detection log (edit them on the Passes page).  Each has a name, a URL,
the minimum number of hours between downloads (CelesTrak allows each file once every 2 hours and answers 403 to more) and an
enabled flag.  Every source is read as CelesTrak JSON or CSV (OMM), TLE text (two or three lines per object) or the SatNOGS DB
TLE list (JSON with tle1/tle2).  All of them are turned into OMM so objects numbered above 99999 survive, then merged by NORAD
number; where two sources have the same object the one with the newer epoch wins.

CelesTrak's Active list is fetched through shared_elements.py (a folder shared with groundtrack), so two programs never double the requests.
A download that is too soon, or fails, falls back to the last copy of that source kept in elements-cache/, so one source being
refused never loses the others.  State (when each source was fetched) is in elements-sources-state.json.

CelesTrak's rules (celestrak.org/NORAD/documentation/gp-data-formats.php and its usage policy) are built in and cannot be
set looser from the page:
  * its data changes once every 2 hours, so a file is never downloaded again before 2 h 5 min after the last good download;
  * one CelesTrak request at most every 10 minutes, and no more than 60 MB a day (it firewalls IP addresses above 100 MB a day);
  * an HTTP 301, 403 or 404 will not change when repeated (50 of them in 2 hours puts the IP in the firewall), so after one the
    source is left alone for 6 hours and no further CelesTrak request is made in that run; other errors wait 30 minutes;
  * the Active list already contains its subsets (Starlink, amateur, cubesats ...), so those cannot be enabled beside it.
Nothing downloads by itself: a download happens only when Update elements is pressed.
"""
import calendar
import csv
import io
import json
import os
import re
import time
import urllib.error
import urllib.request

import shared_elements

SOURCES_FILE = "elements-sources.json"
STATE_FILE = "elements-sources-state.json"
CACHE_DIR = "elements-cache"
ARCHIVE_DIR = "elements-archive"      # dated copies of the merged elements, for fitting a pass with the set nearest in time
ARCHIVE_KEEP = 60
MAX_BYTES = 64 * 1024 * 1024

CELESTRAK = "https://celestrak.org/NORAD/elements/gp.php?GROUP=%s&FORMAT=json"
HOST_RULES = {"celestrak.org": dict(min_h=2.0 + 5 / 60.0, gap_s=600.0, daily_mb=60.0, block_h=6.0)}
STOP_CODES = (301, 403, 404, 429)           # repeating these does not change the answer; they count toward CelesTrak's firewall limit
RETRY_AFTER_ERROR_S = 1800.0
USER_AGENT = "lorascan/%s (+https://github.com/N6RFM/lorascan)"
DEFAULT_SOURCES = [
    dict(name="CelesTrak active", url=CELESTRAK % "active", min_hours=2.0, enabled=True),
]
PRESETS = [
    dict(name="SatNOGS DB (includes temporary 98xxx numbers)", url="https://db.satnogs.org/api/tle/?format=json", min_hours=1.0, enabled=True),
    dict(name="TinyGS supported satellites", url="https://api.tinygs.com/v1/tinygs_supported.txt", min_hours=1.0, enabled=True),
]


def _host(url):
    m = re.match(r"^https?://([^/:?#]+)", url, re.I)
    h = m.group(1).lower() if m else ""
    return h[4:] if h.startswith("www.") else h


def rule_for(url):
    return HOST_RULES.get(_host(url))


def _celestrak_group(url):
    m = re.search(r"[?&]GROUP=([^&]+)", url, re.I)
    return m.group(1).lower() if m and _host(url) == "celestrak.org" else None


def _slug(name):
    return re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").lower() or "source"


def _read_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def clean_sources(rows):
    """Validated copy of a list of sources (what the page sends); raises ValueError with a readable reason."""
    out, names = [], set()
    if not isinstance(rows, list):
        raise ValueError("sources must be a list")
    for r in rows:
        name = str(r.get("name", "")).strip()
        url = str(r.get("url", "")).strip()
        if not name or not url:
            raise ValueError("every source needs a name and a URL")
        if not re.match(r"^https?://", url, re.I):
            raise ValueError(f"{name}: the URL must start with http:// or https://")
        if name in names:
            raise ValueError(f"two sources are called {name!r}")
        names.add(name)
        try:
            mh = max(0.0, float(r.get("min_hours", 2.0)))
        except (TypeError, ValueError):
            raise ValueError(f"{name}: minimum hours must be a number")
        rule = rule_for(url)
        if rule:
            mh = max(mh, rule["min_h"])                              # CelesTrak: never sooner than its own update cycle
        out.append(dict(name=name, url=url, min_hours=round(mh, 3), enabled=bool(r.get("enabled", True))))
    groups = [(r["name"], _celestrak_group(r["url"])) for r in out if r["enabled"] and _celestrak_group(r["url"])]
    if any(g == "active" for _, g in groups) and len(groups) > 1:
        other = next(n for n, g in groups if g != "active")
        raise ValueError(f"{other}: CelesTrak's Active list already contains it. Downloading both is the overuse CelesTrak "
                         f"warns about; turn one off.")
    return out


def load_sources(folder):
    rows = _read_json(os.path.join(folder, SOURCES_FILE), None)
    try:
        return clean_sources(rows) if rows else [dict(s) for s in DEFAULT_SOURCES]
    except ValueError:
        return [dict(s) for s in DEFAULT_SOURCES]


def save_sources(folder, rows):
    rows = clean_sources(rows)
    _write_json(os.path.join(folder, SOURCES_FILE), rows)
    return rows


def load_state(folder):
    return _read_json(os.path.join(folder, STATE_FILE), {})


# ------------------------------------------------------------------ parsing
def to_omm(data):
    """List of OMM dicts from CelesTrak JSON/CSV, TLE text or the SatNOGS DB TLE JSON.  Raises ValueError when nothing usable."""
    if isinstance(data, bytes):
        data = data.decode("utf-8", "replace")
    head = data.lstrip()[:400]
    if head[:1] in "[{":
        rows = json.loads(data)
        if isinstance(rows, dict):
            rows = [rows]
        if rows and isinstance(rows[0], dict) and "NORAD_CAT_ID" in rows[0]:
            return [r for r in rows if "MEAN_MOTION" in r and "EPOCH" in r]
        text = []                                                 # SatNOGS DB: tle0/tle1/tle2 per satellite
        for r in rows:
            if isinstance(r, dict) and r.get("tle1") and r.get("tle2"):
                text += [str(r.get("tle0") or r.get("name") or "").strip() or "OBJECT", r["tle1"], r["tle2"]]
        if not text:
            raise ValueError("JSON that is neither OMM (NORAD_CAT_ID) nor SatNOGS DB TLE data (tle1/tle2)")
        return _tle(text)
    if "OBJECT_NAME" in head and "," in head:
        from sgp4 import omm
        return [r for r in omm.parse_csv(io.StringIO(data))]
    return _tle([ln.rstrip() for ln in data.splitlines() if ln.strip()])


def _tle(lines):
    from sgp4.api import Satrec
    from sgp4.exporter import export_omm
    out, i = [], 0
    while i + 1 < len(lines):
        if lines[i].startswith("1 ") and lines[i + 1].startswith("2 "):
            name, l1, l2, step = (lines[i - 1] if i and not lines[i - 1].startswith(("1 ", "2 ")) else ""), lines[i], lines[i + 1], 2
        elif i + 2 < len(lines) and lines[i + 1].startswith("1 ") and lines[i + 2].startswith("2 "):
            name, l1, l2, step = lines[i], lines[i + 1], lines[i + 2], 3
        else:
            i += 1
            continue
        i += step
        try:
            sat = Satrec.twoline2rv(l1, l2)
            d = export_omm(sat, re.sub(r"^0 ", "", name).strip() or "OBJECT")
            out.append(d)
        except Exception:                                         # noqa: BLE001  (a bad line pair is skipped)
            continue
    if not out:
        raise ValueError("no TLE line pairs found")
    return out


def merge(lists):
    """One OMM list: per NORAD number the entry with the newest epoch."""
    best = {}
    for rows in lists:
        for r in rows:
            try:
                n = int(r["NORAD_CAT_ID"])
            except (KeyError, TypeError, ValueError):
                continue
            if n not in best or str(r.get("EPOCH", "")) > str(best[n].get("EPOCH", "")):
                best[n] = r
    return [best[n] for n in sorted(best)]


# ------------------------------------------------------------------ fetching
def fetch(url, timeout=60):
    try:
        from version import __version__
    except ImportError:
        __version__ = "?"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT % __version__})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("download larger than 64 MB")
    return data


def _is_active(url):
    return _host(url) == "celestrak.org" and "GROUP=active" in url


def _shared_fetcher(now, notes):
    """The default downloader: CelesTrak's Active list goes through the folder shared with groundtrack (shared_elements.py), so
    two programs never double the requests; every other source is fetched directly.  notes[url] keeps what the shared step did."""
    def get(url):
        if _is_active(url):
            r = shared_elements.get_active(url, fetch, "lorascan", HOST_RULES["celestrak.org"]["min_h"], now=now)
            notes[url] = r
            return r["data"]
        return fetch(url)
    return get


def _why(e):
    if isinstance(e, urllib.error.HTTPError):
        if e.code in STOP_CODES:
            return f"refused (HTTP {e.code}); repeating it would not help, so it is left alone for a while"
        return f"HTTP {e.code}"
    return f"{type(e).__name__}: {e}"


def _age(sec):
    return f"{sec / 60:.0f} min" if sec < 5400 else f"{sec / 3600:.1f} h"


def _clock(t):
    return time.strftime("%H:%M", time.localtime(t))


def _due(s, e, hs, now, rule):
    """(due, why not).  e is the source's state, hs the host's (daily bytes, last request, stopped-this-run)."""
    if e.get("blocked_until", 0) > now:
        return False, f"refused earlier; not asking again before {_clock(e['blocked_until'])}"
    if e.get("failed") and now - e.get("try", 0) < RETRY_AFTER_ERROR_S:
        return False, f"the last attempt failed {_age(now - e['try'])} ago; waiting {_age(RETRY_AFTER_ERROR_S)} before another"
    if e.get("t") and now - e["t"] < s["min_hours"] * 3600:
        return False, f"downloaded {_age(now - e['t'])} ago, not again before {s['min_hours']:g} h"
    if rule:
        if hs["stopped"]:
            return False, "skipped: an earlier request to this site was refused in this run"
        if hs["bytes"] >= rule["daily_mb"] * 1e6:
            return False, f"skipped: {hs['bytes'] / 1e6:.0f} MB already downloaded from this site in 24 h (limit {rule['daily_mb']:g} MB)"
        if hs["last"] and now - hs["last"] < rule["gap_s"]:
            return False, f"skipped: another request to this site was made {_age(now - hs['last'])} ago (one per {_age(rule['gap_s'])})"
    return True, ""


def refresh(folder, existing_file=None, fetcher=None, now=None, pause=2.0):
    """Download what is due, fall back to cached copies, and merge.

    existing_file: the elements file now in use; if a CelesTrak-active source has never been fetched here and this file is younger
    than its minimum wait it is taken as that source's copy (so a download made by hand a few minutes ago is not repeated).
    Returns dict(ok, objects (merged OMM list), rows=[per-source dict(name, ok, msg, n)], text).
    """
    now = time.time() if now is None else now
    notes = {}
    fetcher = fetcher or _shared_fetcher(now, notes)
    srcs, st = load_sources(folder), load_state(folder)
    hosts = st.setdefault("_hosts", {})
    cdir = os.path.join(folder, CACHE_DIR)
    os.makedirs(cdir, exist_ok=True)
    lists, rows, requested = [], [], False
    for s in srcs:
        if not s["enabled"]:
            continue
        cache = os.path.join(cdir, _slug(s["name"]) + ".dat")
        e = st.setdefault(s["name"], {})
        rule, host = rule_for(s["url"]), _host(s["url"])
        h = hosts.setdefault(host, dict(bytes_log=[], last=0.0))
        h["bytes_log"] = [x for x in h["bytes_log"] if now - x[0] < 86400]
        hs = dict(bytes=sum(x[1] for x in h["bytes_log"]), last=h["last"], stopped=h.get("stopped_run", False))
        if (not e.get("t") and existing_file and "celestrak.org" in s["url"] and "GROUP=active" in s["url"] and os.path.exists(existing_file)
                and now - os.path.getmtime(existing_file) < s["min_hours"] * 3600 and not os.path.exists(cache)):
            with open(existing_file, "rb") as f, open(cache, "wb") as g:
                g.write(f.read())
            e.update(t=os.path.getmtime(existing_file), n=None, failed=False)
        due, why = _due(s, e, hs, now, rule)
        msg, used, new_data = why, None, False
        if due:
            if requested and pause and rule:
                time.sleep(pause)
            requested = True
            e["try"] = now
            prev_last = h["last"]
            if rule:
                h["last"] = now
            try:
                data = fetcher(s["url"])
                objs = to_omm(data)
                with open(cache, "wb") as f:
                    f.write(data)
                e.update(t=now, n=len(objs), failed=False)
                e.pop("blocked_until", None)
                nt = notes.get(s["url"])
                if nt and nt["how"] == "shared":                   # another program fetched it: no request of ours
                    h["last"] = prev_last
                    msg = f"{len(objs)} objects from the {nt['msg']}"
                else:
                    if rule:
                        h["bytes_log"].append([now, len(data)])
                    msg = f"downloaded {len(objs)} objects" + (" (also kept in the shared folder)" if nt else "")
                used = objs
                new_data = True
            except Exception as ex:                                # noqa: BLE001
                e["failed"] = True
                msg = "download failed, " + _why(ex)
                if isinstance(ex, urllib.error.HTTPError) and ex.code in STOP_CODES and rule:
                    e["blocked_until"] = now + rule["block_h"] * 3600
                    h["stopped_run"] = True                        # no more requests to this site in this run
        if used is None and os.path.exists(cache):
            try:
                with open(cache, "rb") as f:
                    used = to_omm(f.read())
                age = (f"{_age(now - e['t'])} old" if e.get("t") else "age unknown")
                msg += f"; using the kept copy ({len(used)} objects, {age})"
            except (OSError, ValueError):
                used = None
        if used is None:
            rows.append(dict(name=s["name"], ok=False, msg=msg + "; nothing kept for it", n=0))
            continue
        lists.append(used)
        rows.append(dict(name=s["name"], ok=True, msg=msg, n=len(used), new=new_data))
    for h in hosts.values():
        h.pop("stopped_run", None)
    _write_json(os.path.join(folder, STATE_FILE), st)
    objs = merge(lists)
    text = "; ".join(f"{r['name']}: {r['msg']}" for r in rows) or "no source is enabled"
    return dict(ok=bool(objs), objects=objs, rows=rows, text=text)


def status(folder, now=None):
    """Sources with their last-fetch state for the page, and when the next download is allowed."""
    now = time.time() if now is None else now
    st = load_state(folder)
    out = []
    for s in load_sources(folder):
        e = st.get(s["name"], {})
        wait = 0.0
        if e.get("t"):
            wait = max(wait, s["min_hours"] * 3600 - (now - e["t"]))
        if e.get("blocked_until"):
            wait = max(wait, e["blocked_until"] - now)
        if e.get("failed") and e.get("try"):
            wait = max(wait, RETRY_AFTER_ERROR_S - (now - e["try"]))
        out.append(dict(s, fetched=(_age(now - e["t"]) + " ago") if e.get("t") else "never", n=e.get("n"),
                        next_in=max(0.0, wait), blocked=bool(e.get("blocked_until", 0) > now), failed=bool(e.get("failed")),
                        rule=bool(rule_for(s["url"]))))
    return out


# ------------------------------------------------------------------ dated archive (nearest-epoch fitting)
def _stamp_name(when):
    return time.strftime("%Y%m%d-%H%M%SZ", time.gmtime(when)) + ".json.gz"


def archive_objects(folder, objs, now=None, keep=ARCHIVE_KEEP, dest=None):
    """Keep a dated, gzipped copy of an OMM list in folder/elements-archive/ (the newest `keep` are kept).  Returns its path.

    Old elements cannot tell the satellites of one launch apart at about 500 km, so a pass is best fitted with the set nearest in
    time (tools/passfit.py --elements-dir).  The name is the time the set was fetched, in UTC."""
    import gzip
    now = time.time() if now is None else now
    d = dest or os.path.join(folder, ARCHIVE_DIR)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, _stamp_name(now))
    tmp = path + ".part"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(objs, f)
    os.replace(tmp, path)
    old = sorted(x for x in os.listdir(d) if x.endswith(".json.gz"))
    for x in old[:max(0, len(old) - keep)]:
        os.remove(os.path.join(d, x))
    return path


def list_archive(d):
    """[(unix time, path)] of the archived sets in folder d, oldest first (a name that is not a stamp is ignored)."""
    out = []
    try:
        names = os.listdir(d)
    except OSError:
        return out
    for x in names:
        m = re.match(r"^(\d{8}-\d{6})Z\.json(\.gz)?$", x)
        if m:
            t = calendar.timegm(time.strptime(m.group(1), "%Y%m%d-%H%M%S"))
            out.append((t, os.path.join(d, x)))
    return sorted(out)


def nearest_archive(d, when):
    """(unix time, path) of the archived set closest in time to `when` (unix time), before or after; None when there is none."""
    rows = list_archive(d)
    return min(rows, key=lambda r: abs(r[0] - when)) if rows else None


def plain_json(path, tmpdir):
    """A plain .json path for an archived file (a .gz is unpacked into tmpdir once; a plain file is returned as it is)."""
    if not path.endswith(".gz"):
        return path
    import gzip
    out = os.path.join(tmpdir, os.path.basename(path)[:-3])
    if not os.path.exists(out):
        with gzip.open(path, "rt", encoding="utf-8") as f, open(out, "w", encoding="utf-8") as g:
            g.write(f.read())
    return out
