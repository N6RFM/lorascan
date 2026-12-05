# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Upload decoded frames of positively identified satellites to the SatNOGS DB (https://db.satnogs.org).

The DB takes one frame per request:  POST /api/telemetry/  (form data, no login):

    noradID    satellite catalog number
    source     your callsign
    timestamp  UTC time of reception, ISO 8601 (2026-12-04T01:17:40.500Z)
    frame      the received bytes as hex
    locator    "longLat", with longitude and latitude as 97.13000W / 32.94000N
    version    the software name and version

What counts as positively identified (nothing else is ever offered for upload):
  * Doppler identification graded IDENTIFIED (3+ frames, fit within 50 Hz, runner-up at least 3x worse), and
  * Tianqi satellites named by byte 7 with a single candidate over two or more passes.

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
CALLSIGN_RE = re.compile(r"^[A-Z0-9]{1,3}[0-9][A-Z]{1,4}(/[A-Z0-9]{1,4})?$")
MAX_FAILS_IN_A_ROW = 5


def check_callsign(cs):
    cs = (cs or "").strip().upper()
    if not CALLSIGN_RE.match(cs):
        raise ValueError(f"'{cs}' does not look like a callsign (example: N6RFM/5)")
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


def build_batches(identify_json, tianqi, ledger_keys):
    """Per satellite: the frames not yet sent.  [dict(norad, name, how, frames=[(iso_time, hex)], skipped)]"""
    sats = {}

    def add(norad, name, how, frames):
        s = sats.setdefault(int(norad), dict(norad=int(norad), name=name, how=how, frames={}, skipped=0))
        for t, h in frames:
            k = frame_key(norad, t, h)
            if k in ledger_keys:
                s["skipped"] += 1
            else:
                s["frames"][k] = (fmt_time(t), h.lower())

    if identify_json and os.path.exists(identify_json):
        for g in json.load(open(identify_json)):
            if g.get("grade") == "identified":
                add(g["norad"], g["name"], "Doppler fit", [(f["t"], f["hex"]) for f in g["frames"]])
    for c in (tianqi.confirmed() if tianqi else []):
        add(c["norad"], c["name"], "Tianqi byte 7", c["frames"])
    out = []
    for s in sats.values():
        fr = sorted(s["frames"].values())
        out.append(dict(norad=s["norad"], name=s["name"], how=s["how"], frames=fr, skipped=s["skipped"]))
    return sorted(out, key=lambda s: -len(s["frames"]))


def preview_text(batches, callsign, lat, lon):
    n = sum(len(b["frames"]) for b in batches)
    lo, la = fmt_lonlat(lat, lon)
    if not batches:
        return "Nothing to upload: no positively identified satellites yet (run identification, or wait for Tianqi frames).", 0
    L = [f"Ready to send {n} frame(s) from {len(batches)} satellite(s) to db.satnogs.org as {callsign} at {la} {lo}.",
         "Only positively identified satellites are listed. Frames already sent are skipped.", "",
         f"  {'satellite':<24}{'NORAD':>7}  {'new frames':>10}  {'already sent':>12}  how identified"]
    for b in batches:
        L.append(f"  {b['name'][:23]:<24}{b['norad']:>7}  {len(b['frames']):>10}  {b['skipped']:>12}  {b['how']}")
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
