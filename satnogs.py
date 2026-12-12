# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Upload decoded frames of positively identified satellites to the SatNOGS DB (https://db.satnogs.org).

The DB takes one frame per request:  POST /api/telemetry/  (form data, no login):

    noradID    satellite catalog number
    source     your callsign
    timestamp  UTC time of reception, ISO 8601 (2026-12-04T01:17:40.500Z)
    frame      the received bytes as hex
    locator    "longLat", with longitude and latitude as 90.00000W / 40.00000N
    version    the software name and version

What counts as positively identified (nothing else is ever offered for upload):
  * Doppler identification graded IDENTIFIED (3+ frames, fit within 50 Hz, runner-up at least 3x worse), and
  * Tianqi satellites named by byte 7 with a single candidate over two or more passes.

SatNOGS DB entries can carry a *temporary* NORAD id (norad_cat_id) with the real one in norad_follow_id until the
identity is settled, and the DB files a frame under the entry whose NORAD id was sent.  So every satellite is looked up
in the DB first (public, read-only) and the id the DB actually uses is the one sent; a satellite that has no DB entry,
has decayed, or is named differently from what was identified is held back with the reason (see resolve()).

Frames are only sent after the user has seen the preview and pressed Upload.  A ledger file next to the log records
every frame sent, so a frame is never sent twice.
"""
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from version import __version__

URL = "https://db.satnogs.org/api/telemetry/"
SATS_URL = "https://db.satnogs.org/api/satellites/"
CACHE_S = 86400.0
CALLSIGN_RE = re.compile(r"^[A-Z0-9]{1,3}[0-9][A-Z]{1,4}(/[A-Z0-9]{1,4})?$")
MAX_FAILS_IN_A_ROW = 5


def check_callsign(cs):
    cs = (cs or "").strip().upper()
    if not CALLSIGN_RE.match(cs):
        raise ValueError(f"'{cs}' does not look like a callsign (example: N0CALL/5)")
    return cs


def fmt_lonlat(lat, lon):
    return (f"{abs(lon):.5f}{'E' if lon >= 0 else 'W'}", f"{abs(lat):.5f}{'N' if lat >= 0 else 'S'}")


def fmt_time(t):
    """Epoch seconds or ISO text -> 2026-12-04T01:17:40.500Z"""
    if isinstance(t, str):
        t = datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % int((t % 1) * 1000)


def frame_key(norad, t, hexs):
    return hashlib.sha1(f"{norad}|{fmt_time(t)}|{hexs.lower()}".encode()).hexdigest()[:16]


def load_ledger(path):
    keys = set()
    if path and os.path.exists(path):
        for line in open(path):
            try:
                keys.add(json.loads(line)["key"])
            except (ValueError, KeyError):
                pass
    return keys


def _get_json(url, timeout=30, limit=30 * 1024 * 1024):
    req = urllib.request.Request(url, headers={"User-Agent": f"lorascan/{__version__}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(limit))


def _decayed(e):
    st = str(e.get("status") or "").lower()
    if "re-entered" in st or "decayed" in st:
        return True
    d = e.get("decayed")
    if d:
        try:
            return datetime.fromisoformat(str(d).replace("Z", "+00:00")) <= datetime.now(timezone.utc)
        except ValueError:
            return False
    return False


def resolve(norad, expect=None, api=SATS_URL, get=_get_json):
    """Which NORAD id does the SatNOGS DB use for this object?  Returns dict(ok, use_id, sat_id, db_name, note).

    1. an entry whose norad_cat_id is the number: use it (if the entry itself follows another id, that is the
       temporary entry of a different object; ours is the real one and the community advice is to send to it);
    2. otherwise an entry that follows the number (norad_follow_id): its norad_cat_id is a temporary id and is the
       one the DB files frames under, so that one is used and the preview says so;
    3. otherwise the DB does not know the object: not uploaded.
    `expect` (regex): the DB name must match it, or the satellite is held back (used for Tianqi)."""
    norad = int(norad)
    try:
        own = [e for e in get(f"{api}?format=json&norad_cat_id={norad}") if e.get("norad_cat_id") == norad]
        fol = [] if own else [e for e in get(f"{api}?format=json&norad_follow_id={norad}")
                              if e.get("norad_follow_id") == norad]
    except Exception as e:                                  # noqa: BLE001
        return dict(ok=False, use_id=None, sat_id="", db_name="", note=f"could not check the SatNOGS DB ({type(e).__name__})")
    ent, temp = (own[0], False) if own else ((fol[0], True) if fol else (None, False))
    if ent is None:
        return dict(ok=False, use_id=None, sat_id="", db_name="", note="not in the SatNOGS DB under this NORAD id")
    names = " ".join(str(ent.get(k) or "") for k in ("name", "names"))
    r = dict(ok=True, use_id=int(ent["norad_cat_id"]), sat_id=ent.get("sat_id") or "", db_name=ent.get("name") or "",
             note=(f"temporary id {ent['norad_cat_id']} following {norad}" if temp else ""))
    if _decayed(ent):
        return dict(r, ok=False, note="the SatNOGS DB lists it as decayed / re-entered")
    if expect and not re.search(expect, names, re.I):
        return dict(r, ok=False, note=f"SatNOGS DB names NORAD {r['use_id']} '{r['db_name']}', which is not what was identified")
    return r


def cached_resolver(path, api=SATS_URL, get=_get_json, now=time.time):
    """resolve() with a small cache file (a day) so the preview and the upload do not repeat the lookups."""
    try:
        cache = json.load(open(path)) if path and os.path.exists(path) else {}
    except (OSError, ValueError):
        cache = {}

    def fn(norad, expect=None):
        key = f"{norad}|{expect or ''}"
        hit = cache.get(key)
        if hit and now() - hit["t"] < CACHE_S:
            return hit["r"]
        r = resolve(norad, expect, api, get)
        if "could not check" not in r["note"]:
            cache[key] = dict(t=now(), r=r)
            if path:
                try:
                    json.dump(cache, open(path, "w"))
                except OSError:
                    pass
        return r
    return fn


def norm(name):
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def name_finder(db):
    """For satellites the DB does not file under our NORAD id: look them up by name in the SatNOGS DB (a `SatnogsDB`
    whose bulk download is loaded).  Returns fn(names, our_norad, expect) -> [dict(use_id, sat_id, db_name, status,
    follows)] of entries whose name or alternative names equal one of `names` (case and punctuation ignored), that have
    not decayed and are not the entry for our own number."""
    idx = {}

    def build():
        seen = set()
        for ents in db.sats.values():
            for e in ents:
                key = e.get("sat_id") or id(e)
                if key in seen:
                    continue
                seen.add(key)
                for nm in [e.get("name")] + re.split(r"[,;\n]", str(e.get("names") or "")):
                    if norm(nm):
                        idx.setdefault(norm(nm), []).append(e)

    def find(names, our, expect=None):
        if not idx:
            build()
        out = {}
        for n in names:
            for e in idx.get(norm(n), []):
                if not e.get("norad_cat_id") or int(e["norad_cat_id"]) in (int(our),) \
                        or e.get("norad_follow_id") == int(our) or _decayed(e):
                    continue
                if expect and not re.search(expect, " ".join(str(e.get(k) or "") for k in ("name", "names")), re.I):
                    continue
                out[int(e["norad_cat_id"])] = dict(use_id=int(e["norad_cat_id"]), sat_id=e.get("sat_id") or "",
                                                   db_name=e.get("name") or "", status=e.get("status") or "",
                                                   follows=e.get("norad_follow_id") or None)
        return list(out.values())
    return find


def build_batches(identify_json, tianqi, ledger_keys, resolver=None, namefind=None, alt=None, force=None):
    """Per satellite: the frames not yet sent, filed under the id the SatNOGS DB uses.
    [dict(norad, our_norad, name, how, frames=[(iso_time, hex)], skipped, sat_id, db_name, note, ok, reason,
          alts, alt_frames)]
    A satellite the DB cannot place has ok=False, a reason and no frames.  When it has no entry under our NORAD id but
    the DB has exactly one entry of that name that follows no NORAD number (a temporary id), `alts` holds it and
    `alt_frames` how many frames would go there; it is only used when `alt` ({our norad: that id}, the user's choice)
    names it."""
    sats = {}
    alt = {str(k): int(v) for k, v in (alt or {}).items()}
    force = {str(k): int(v) for k, v in (force or {}).items() if str(v).strip().isdigit()}

    def add(norad, name, how, frames, expect=None, extra=()):
        s = sats.get(int(norad))
        if s is None:
            r = resolver(int(norad), expect) if resolver else dict(ok=True, use_id=int(norad), sat_id="", db_name="", note="")
            s = sats[int(norad)] = dict(norad=r["use_id"] if r["ok"] else int(norad), our_norad=int(norad), name=name,
                                        how=how, frames={}, skipped=0, sat_id=r["sat_id"], db_name=r["db_name"],
                                        note=r["note"], ok=r["ok"], reason="" if r["ok"] else r["note"],
                                        alts=[], alt_frames={}, alt_other=0)
            if not r["ok"] and r["note"].startswith("not in the SatNOGS DB") and namefind:
                cands = namefind([name, *[x for x in extra if x]], int(norad), expect)
                free = [c for c in cands if not c["follows"]]
                s["alt_other"] = len(cands) - len(free)
                if len(free) == 1:
                    s["alts"] = free
                    c = free[0]
                    if alt.get(str(int(norad))) == c["use_id"]:
                        s.update(norad=c["use_id"], sat_id=c["sat_id"], db_name=c["db_name"], ok=True, reason="",
                                 note=f"your choice: the DB files it as id {c['use_id']} ('{c['db_name']}'), "
                                      f"with no link to NORAD {int(norad)}")
        s["n_frames"] = s.get("n_frames", 0) + len(frames)
        if not s["ok"] and resolver and str(int(norad)) in force:        # the user names the SatNOGS id to use
            use = force[str(int(norad))]
            r2 = resolver(use, None)
            if r2["ok"] and r2["use_id"] == use:
                s.update(norad=use, sat_id=r2["sat_id"], db_name=r2["db_name"], ok=True, reason="", forced=use,
                         note=f"your choice: SatNOGS id {use} ('{r2['db_name']}'), with no link to NORAD {int(norad)}")
            else:
                s["reason"] = f"you asked for SatNOGS id {use}, but " + (r2["note"] or "the DB has no entry with that id")
        for t, h in frames:
            k = frame_key(s["norad"], t, h)
            if k in ledger_keys:
                s["skipped"] += 1
            elif s["ok"]:
                s["frames"][k] = (fmt_time(t), h.lower())
            elif s["alts"]:
                ka = frame_key(s["alts"][0]["use_id"], t, h)
                if ka not in ledger_keys:
                    s["alt_frames"][ka] = (fmt_time(t), h.lower())

    if identify_json and os.path.exists(identify_json):
        for g in json.load(open(identify_json)):
            if g.get("grade") == "identified":
                add(g["norad"], g["name"], "Doppler fit", [(f["t"], f["hex"]) for f in g["frames"]],
                    extra=(g.get("tinygs"), g.get("db_name")))
    for c in (tianqi.confirmed() if tianqi else []):
        add(c["norad"], c["name"], "Tianqi byte 7", c["frames"], expect=r"tian\s*qi")
    out = []
    for s in sats.values():
        out.append(dict(s, frames=sorted(s["frames"].values()), alt_frames=len(s["alt_frames"])))
    return sorted(out, key=lambda s: (-len(s["frames"]), s["name"]))


def alt_choices(batches):
    """What the user may opt into: satellites held back only because the DB files them under another id."""
    return [dict(our_norad=b["our_norad"], name=b["name"], use_id=b["alts"][0]["use_id"], db_name=b["alts"][0]["db_name"],
                 sat_id=b["alts"][0]["sat_id"], n=b["alt_frames"])
            for b in batches if not b["ok"] and b["alts"] and b["alt_frames"]]


def held_back(batches):
    """Satellites the DB would not take, for the page's "send as id" boxes."""
    return [dict(our_norad=b["our_norad"], name=b["name"], reason=b["reason"] or b["note"], frames=b.get("n_frames", 0),
                 forced=b.get("forced"),
                 cand=(dict(use_id=b["alts"][0]["use_id"], db_name=b["alts"][0]["db_name"]) if b["alts"] else None))
            for b in batches if not b["ok"] or b.get("forced")]


def preview_text(batches, callsign, lat, lon, identify_json=None):
    ok = [b for b in batches if b["ok"] and (b["frames"] or b["skipped"])]
    held = [b for b in batches if not b["ok"]]
    n = sum(len(b["frames"]) for b in ok)
    done = sum(b["skipped"] for b in ok)
    lo, la = fmt_lonlat(lat, lon)
    L = []
    if ok:
        if n:
            L += [f"{n} new frame(s) from {sum(1 for b in ok if b['frames'])} satellite(s) are ready to send to db.satnogs.org "
                  f"as {callsign} at {la} {lo}." + (f" {done} frame(s) were uploaded earlier and are skipped." if done else "")]
        else:
            L += [f"Nothing new to send: all {done} frame(s) from {len(ok)} satellite(s) were uploaded earlier."]
        L += ["Each satellite was looked up in the SatNOGS DB first; the id shown is the one the DB files frames under.", "",
              f"  {'identified as':<22}{'SatNOGS entry':<26}{'id sent':>8}  {'to send':>7}  {'uploaded':>8}  how / note"]
        for b in ok:
            L.append(f"  {b['name'][:21]:<22}{(b['db_name'] or '?')[:25]:<26}{b['norad']:>8}  {len(b['frames']):>7}  "
                     f"{b['skipped']:>8}  {b['how']}" + (f"; {b['note']}" if b["note"] else ""))
    elif not held:
        if not (identify_json and os.path.exists(identify_json)):
            why = "no Identify result saved yet: press Identify (or Report + identify) first, its result is what gets uploaded"
        else:
            why = "the last Identify run found no CONFIRMED satellite with CRC-ok frames"
        return (f"Nothing to upload: {why}. Tianqi satellites are added once one candidate is confirmed on 2 or more "
                f"passes (the TIANQI section of the report shows which)."), 0
    if held:
        L += ["", "Held back (not uploaded):"]
        for b in held:
            L.append(f"  {b['name'][:21]:<22}NORAD {b['our_norad']}: {b['reason']}")
            if b.get("alts"):
                c = b["alts"][0]
                L.append(f"    but the DB has '{c['db_name']}' as id {c['use_id']} ({b['alt_frames']} new frame(s)); it does not "
                         f"link that to NORAD {b['our_norad']}. Put that id in its box below to upload there.")
            elif b.get("alt_other"):
                L.append(f"    the DB has {b['alt_other']} entry(ies) of that name that follow a different NORAD number: not offered.")
    if not ok:
        L.insert(0, "Nothing can be uploaded yet.")
    return "\n".join(L), n


def submit(norad, callsign, lat, lon, t_iso, hexs, url=URL, timeout=20):
    """POST one frame.  Returns (ok, message)."""
    lo, la = fmt_lonlat(lat, lon)
    body = urllib.parse.urlencode(dict(noradID=norad, source=callsign, timestamp=t_iso, frame=hexs,
                                       locator="longLat", longitude=lo, latitude=la,
                                       version=f"lorascan {__version__}")).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/x-www-form-urlencoded",
                                                          "User-Agent": f"lorascan/{__version__}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return 200 <= r.status < 300, f"HTTP {r.status}"
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read(200).decode("utf-8", "replace").strip().replace("\n", " ")
        except Exception:                                   # noqa: BLE001
            pass
        return False, f"HTTP {e.code} {detail}".strip()
    except Exception as e:                                  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"


def upload(batches, callsign, lat, lon, ledger_path, progress=None, send=submit, pause=0.3, **kw):
    """Send every frame, recording each success in the ledger.  Stops after repeated failures.
    progress(dict) is called after each frame.  Returns dict(sent, failed, stopped, errors)."""
    total = sum(len(b["frames"]) for b in batches)
    res = dict(sent=0, failed=0, stopped=False, errors=[], total=total)
    streak = 0
    for b in batches:
        for t_iso, hexs in b["frames"]:
            ok, msg = send(b["norad"], callsign, lat, lon, t_iso, hexs, **kw)
            if ok:
                res["sent"] += 1
                streak = 0
                with open(ledger_path, "a") as f:
                    f.write(json.dumps(dict(key=frame_key(b["norad"], t_iso, hexs), norad=b["norad"], t=t_iso,
                                            callsign=callsign, sent=datetime.now(timezone.utc).isoformat())) + "\n")
            else:
                res["failed"] += 1
                streak += 1
                if len(res["errors"]) < 5:
                    res["errors"].append(f"{b['name']} {t_iso}: {msg}")
            if progress:
                progress(dict(res))
            if streak >= MAX_FAILS_IN_A_ROW:
                res["stopped"] = True
                return res
            time.sleep(pause)
    return res
