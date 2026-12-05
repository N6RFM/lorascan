# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Read-only views of what the log holds, for the review page (and anything else that wants them).

Sources, all next to detections.jsonl: identify-last.json (what the last Identify run named), identify-fits.json (every
fitted pass with its best candidates), detections.jsonl, satnogs-sent.jsonl (frames already sent to SatNOGS)."""
import bisect
import json
import os
from datetime import datetime, timezone


def _pt(x):
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _jsonl(path):
    out = []
    try:
        with open(path) as f:
            for ln in f:
                try:
                    out.append(json.loads(ln))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


class Review:
    def __init__(self, folder):
        self.dir = folder
        self.ident = _json(os.path.join(folder, "identify-last.json"), [])
        self.fits = _json(os.path.join(folder, "identify-fits.json"), {})
        self.sent = {int(round(_pt(r["t"]).timestamp() * 1000)) for r in _jsonl(os.path.join(folder, "satnogs-sent.jsonl"))
                     if r.get("t")}
        self._dets = None

    def dets(self):
        if self._dets is None:
            d = _jsonl(os.path.join(self.dir, "detections.jsonl"))
            for x in d:
                x["_ts"] = _pt(x["t"]).timestamp()
            d.sort(key=lambda x: x["_ts"])
            self._dets = d
        return self._dets

    def is_sent(self, t):
        ms = int(_pt(t).timestamp() * 1000)
        return any(m in self.sent for m in (ms - 1, ms, ms + 1, ms + 2))

    def sats(self):
        by = {}
        for g in self.ident:
            by.setdefault(g["norad"], []).append(g)
        out = []
        for norad, gs in by.items():
            fr = [f for g in gs for f in g["frames"]]
            sent = sum(1 for f in fr if self.is_sent(f["t"]))
            # only passes graded "identified" are offered for upload; the others can never be sent from here
            unsent = sum(1 for g in gs if g["grade"] == "identified" for f in g["frames"] if not self.is_sent(f["t"]))
            times = [g.get("t0") or (g["frames"][0]["t"] if g["frames"] else "") for g in gs]
            ends = [g.get("t1") or (g["frames"][-1]["t"] if g["frames"] else "") for g in gs]
            g0 = gs[0]
            out.append(dict(norad=norad, name=g0["name"], db_name=g0.get("db_name", ""), tinygs=g0.get("tinygs", ""),
                            sat_id=g0.get("sat_id", ""), grades=sorted({g["grade"] for g in gs}), passes=len(gs),
                            dets=sum(g["n"] for g in gs), frames=len(fr), sent=sent, unsent=unsent, not_eligible=len(fr) - sent - unsent,
                            first=min([t for t in times if t] or [""]), last=max([t for t in ends if t] or [""]),
                            f_min=min(g["f_mhz"] for g in gs), f_max=max(g["f_mhz"] for g in gs), freqs=[g["f_mhz"] for g in gs],
                            rms=min(g["rms"] for g in gs)))
        return sorted(out, key=lambda s: s["name"].lower())

    def sat(self, norad, with_dets=False):
        gs = sorted([g for g in self.ident if int(g["norad"]) == int(norad)],
                    key=lambda g: g.get("t0") or (g["frames"][0]["t"] if g["frames"] else ""))
        passes = []
        dets = self.dets() if with_dets else []
        keys = [d["_ts"] for d in dets]
        for g in gs:
            t0 = g.get("t0") or (g["frames"][0]["t"] if g["frames"] else None)
            t1 = g.get("t1") or (g["frames"][-1]["t"] if g["frames"] else None)
            p = dict(grade=g["grade"], t0=t0, t1=t1, f_mhz=g["f_mhz"], sf=g.get("sf"), bw=g.get("bw"), n=g["n"],
                     rms=g["rms"], eligible=g["grade"] == "identified",
                     frames=[dict(t=f["t"], hex=f["hex"], sent=self.is_sent(f["t"])) for f in g["frames"]])
            if with_dets and t0:
                lo, hi = _pt(t0).timestamp(), _pt(t1).timestamp()
                i = bisect.bisect_left(keys, lo)
                p["dets"] = []
                while i < len(dets) and dets[i]["_ts"] <= hi:
                    d = dets[i]
                    if not g.get("sf") or (d["sf"], d["bw"]) == (g["sf"], g["bw"]):
                        p["dets"].append(dict(t=d["t"], mhz=d["f_hz"] / 1e6, snr=d.get("snr"), crc=bool(d.get("crc_ok"))))
                    i += 1
            passes.append(p)
        return dict(norad=int(norad), name=gs[0]["name"] if gs else "", passes=passes)

    def candidate_passes(self, norad):
        """Passes where the satellite was among the best fits but was not the named one."""
        out = []
        for v in self.fits.values():
            for rank, r in enumerate(v.get("rows", [])):
                if int(r["norad"]) == int(norad):
                    b = v["rows"][0]
                    out.append(dict(t0=v.get("t0"), t1=v.get("t1"), f_mhz=v["fmid"] / 1e6, n=v["n"], grade=v["grade"],
                                    rank=rank + 1, rms=r["rms"], best=b["name"], best_rms=b["rms"]))
                    break
        return sorted(out, key=lambda x: x["t0"] or "")

    def passes(self):
        """Every fitted pass, named or not."""
        named = {}
        for g in self.ident:
            named[(g.get("t0"), round(g["f_mhz"], 3))] = g
        out = []
        for v in self.fits.values():
            rows = v.get("rows", [])
            out.append(dict(t0=v.get("t0"), t1=v.get("t1"), f_mhz=v["fmid"] / 1e6, n=v["n"], sf=v["sf"], bw=v["bw"],
                            frames=len(v.get("frames", [])), grade=v["grade"],
                            top=[dict(name=r["name"], norad=r["norad"], rms=r["rms"]) for r in rows[:4]]))
        return sorted(out, key=lambda x: x["t0"] or "", reverse=True)

    def csv(self, norads):
        lines = ["satellite,UTC,MHz,SNR,sent,hex"]
        dets = self.dets()
        keys = [d["_ts"] for d in dets]
        for n in norads:
            s = self.sat(n)
            for p in s["passes"]:
                for f in p["frames"]:
                    ts = _pt(f["t"]).timestamp()
                    i = bisect.bisect_left(keys, ts - 0.5)
                    best = None
                    while i < len(dets) and dets[i]["_ts"] <= ts + 0.5:
                        if best is None or abs(dets[i]["_ts"] - ts) < abs(best["_ts"] - ts):
                            best = dets[i]
                        i += 1
                    mhz = best["f_hz"] / 1e6 if best else p["f_mhz"]
                    snr = "" if not best or best.get("snr") is None else "%.1f" % best["snr"]
                    lines.append(f"{s['name']},{_pt(f['t']).strftime('%Y-%m-%d %H:%M:%S')},{mhz:.4f},{snr},"
                                 f"{'yes' if f['sent'] else 'no'},{f['hex']}")
        return "\n".join(lines) + "\n"


def _object_name(n):
    return str(n or "").lower().startswith("object ")


def crosscheck(sats, freqs, db, tg, namefind=None):
    """Check every named satellite against the SatNOGS DB and the TinyGS list.
    sats: Review.sats(); freqs: {norad: [MHz of each pass]}; db: loaded SatnogsDB or None; tg: loaded TinyGS or None;
    namefind: satnogs.name_finder(db) or None.  Returns {norad: dict(code, text, listed, db_name, sat_id, alts)} where
    code is ok (SatNOGS lists LoRa there, or TinyGS tracks it), other (SatNOGS lists other modes only), alt (the DB files
    it under another id), absent, none (no transmitter listed), decayed or unknown."""
    rank = {"lora": 0, "lora-inactive": 1, "other": 2, "none": 3, "absent": 4, "unknown": 5}
    out = {}
    for s in sats:
        n = int(s["norad"])
        v = dict(code="unknown", text="SatNOGS DB not loaded", listed=s["name"], db_name="", sat_id="", alts=[], tinygs="")
        have_db = db is not None and getattr(db, "loaded", False)
        dbname = sat_id = state = ""
        best = dict(status="unknown", text="")
        if have_db:
            dbname, sat_id, state = db.name(n)
            for f in freqs.get(n) or [s["f_min"]]:
                d = db.lora_near(n, f * 1e6)
                if rank.get(d["status"], 5) < rank.get(best["status"], 5):
                    best = d
        t = dict(listed=False, name="")
        if tg is not None and getattr(tg, "loaded", False):
            fl = freqs.get(n) or [s["f_min"]]
            t = tg.find(n, s["name"], dbname, f_hz=fl[0] * 1e6)
        if not t.get("listed") and s.get("tinygs"):               # the last Identify run found it on the TinyGS list
            t = dict(listed=True, name=s["tinygs"])
        if not dbname and s.get("db_name"):
            dbname = s["db_name"]
        v.update(db_name=dbname, sat_id=sat_id, tinygs=t["name"] if t.get("listed") else "")
        v["listed"] = (t["name"] if t.get("listed") and t.get("name") else
                       dbname if dbname and not _object_name(dbname) else s["name"])
        alts = []
        if have_db and namefind and best["status"] in ("absent", "none"):
            alts = [a for a in namefind([x for x in (s["name"], dbname, v["tinygs"]) if x], n) if not a["follows"]]
        v["alts"] = alts
        part = []
        if best["status"] in ("lora", "lora-inactive"):
            part.append("SatNOGS " + best["text"])
        if t.get("listed"):
            part.append("TinyGS")
        if have_db and str(state).lower() in ("re-entered", "decayed"):
            v.update(code="decayed", text="SatNOGS lists it as decayed / re-entered")
        elif part:
            v.update(code="ok", text="listed: " + " + ".join(part))
        elif not have_db and not t.get("listed"):
            pass
        elif best["status"] == "other":
            v.update(code="other", text="SatNOGS lists other modes only: " + best["text"].replace("listed: ", ""))
        elif alts:
            v.update(code="alt", text="SatNOGS files it under another id: " +
                     ", ".join(f"{a['use_id']} '{a['db_name']}'" for a in alts[:3]))
        elif best["status"] == "none":
            v.update(code="none", text="in SatNOGS (" + (dbname or "?") + "), no transmitter listed")
        elif best["status"] == "absent":
            v.update(code="absent", text="not in the SatNOGS DB under this NORAD id")
        out[n] = v
    return out


def log_records(log_path, lo, hi, crc_only=False, limit=5000):
    """Detection records between two UTC times ('YYYY-MM-DDTHH:MM:SS'), from the log and its archives
    (detections-YYYYMMDD-HHMMSS.jsonl, made by "Reset log").  Returns (records oldest first, truncated):
    when there are more than `limit`, the newest `limit` are kept."""
    import glob
    import re
    base, ext = os.path.splitext(log_path)
    files = sorted(p for p in glob.glob(base + "-*" + ext) if re.fullmatch(re.escape(base) + r"-\d{8}-\d{6}" + re.escape(ext), p))
    files.append(log_path)
    lo = lo[:19] + ".000Z" if len(lo) >= 19 else lo
    hi = hi[:19] + ".999Z" if len(hi) >= 19 else hi
    out = []
    for p in files:
        try:
            f = open(p)
        except OSError:
            continue
        with f:
            for ln in f:
                try:
                    rec = json.loads(ln)
                    t = rec["t"]
                except (ValueError, KeyError, TypeError):
                    continue
                if lo <= t <= hi and (not crc_only or rec.get("crc_ok")):
                    out.append(rec)
    out.sort(key=lambda x: x["t"])
    return (out[-limit:], len(out) > limit)
