#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Offline identification of logged LoRa detections from orbital elements.

Input  : detections.jsonl, one JSON object per detection, e.g.
         {"t": "2026-11-21T02:15:07Z", "f_hz": 436350312.0, "sf": 8, "bw": 62500,
          "snr": -9.5, "crc_ok": true, "payload_hex": "34..."}
         t     = UTC of packet start (ISO string or epoch seconds); keep it accurate,
                 because a 0.5 s error is about 100 Hz of Doppler near closest approach
         f_hz  = refined absolute carrier estimate (center frequency + offset, per packet,
                 taken from the same block so retunes do not confuse it)
Elements: the whole catalog you want to test: 3-line TLE text, or Celestrak OMM .json/.csv.

For each group of detections (same SF/BW, one pass), every catalog object is tested:
  1. it must be above the horizon at every detection time,
  2. Doppler curve:  f_meas(t) = A - (f / c) * range_rate(t), with one free constant A
     (A absorbs the transmitter's true frequency and your SDR's frequency error),
  3. objects are ranked by the rms of the residual.
A single short pass cannot separate close orbital neighbours, so the output reports the
margin to the runner-up and the Doppler span covered. Decoded payload text is printed too.
"""
import argparse
import json
import time
import os
import sys
from datetime import datetime, timezone

import numpy as np
from skyfield.api import load, wgs84

import beacons
import known
from retune_scheduler import load_elements   # TLE / OMM loader

C_KM_S = 299792.458


def parse_time(x):
    if isinstance(x, (int, float)):
        return datetime.fromtimestamp(x, timezone.utc)
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def load_detections(path):
    out = []
    with open(path) as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                d = json.loads(ln)
                d["_t"] = parse_time(d["t"])
                out.append(d)
    return sorted(out, key=lambda d: (d["sf"], d["bw"], d["_t"]))


def group_detections(dets, max_gap_s=900, base_hz=300.0, rate_hz_s=300.0, cap_hz=25e3):
    """Chain detections into passes: same SF/BW, small time gap, frequency step the Doppler
    rate could explain. Nearest-frequency group wins if several qualify."""
    groups = []
    for d in sorted(dets, key=lambda d: d["_t"]):
        best, best_df = None, None
        for g in groups:
            last = g[-1]
            if (last["sf"], last["bw"]) != (d["sf"], d["bw"]):
                continue
            dt = (d["_t"] - last["_t"]).total_seconds()
            if dt > max_gap_s:
                continue
            df = abs(d["f_hz"] - last["f_hz"])
            if df <= min(base_hz + rate_hz_s * dt, cap_hz) and (best is None or df < best_df):
                best, best_df = g, df
        if best is None:
            groups.append([d])
        else:
            best.append(d)
    return groups


CACHE_VERSION = 3          # 3: pinned format satellites kept in the rows; 2: robust fit


def group_key(g):
    """Identity of one pass for the fit cache: same detections, same fit."""
    import hashlib
    t = f"{CACHE_VERSION}{known_tag(sum(d['f_hz'] for d in g) / len(g), [d.get('payload_hex') for d in g if d.get('crc_ok')])}|{g[0]['sf']}|{g[0]['bw']}|{len(g)}|{g[0]['_t'].isoformat()}|{g[-1]['_t'].isoformat()}|" \
        f"{round(sum(d['f_hz'] for d in g) / len(g))}"
    return hashlib.sha1(t.encode()).hexdigest()[:16]


def _jsonable(o):
    if hasattr(o, "item"):
        return o.item()
    if hasattr(o, "tolist"):
        return o.tolist()
    return str(o)


def load_fit_cache(path):
    try:
        with open(path) as f:
            c = json.load(f)
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError):
        return {}


def save_fit_cache(path, cache):
    tmp = f"{path}.{os.getpid()}.{time.time_ns()}.tmp"
    with open(tmp, "w") as f:
        json.dump(cache, f, default=_jsonable)
    os.replace(tmp, path)


def robust_fit(f_meas, shape, min_keep=0.7, floor_hz=300.0):
    """(A, rms, kept): carrier offset and residual rms with stray detections left out.  One bad frequency estimate (a
    noise detection, or another transmitter inside the same pass) used to ruin the fit of the right satellite, for
    example a Doppler curve followed to within 100 Hz except one point 15 kHz away.  Points further than three robust
    sigmas (never less than floor_hz) from the median-offset curve are dropped, but only when at least min_keep of them
    (and 3) stay; otherwise the plain fit is used, so a wrong candidate cannot look good by discarding its misses."""
    d = f_meas - shape
    A0 = float(np.median(d))
    res = d - A0
    lim = max(3.0 * 1.4826 * float(np.median(np.abs(res))), floor_hz)
    keep = np.abs(res) <= lim
    if keep.sum() >= max(3, int(np.ceil(min_keep * len(d)))) and keep.sum() < len(d):
        A = float(np.mean(d[keep]))
        return A, float(np.sqrt(np.mean((d[keep] - A) ** 2))), int(keep.sum())
    A = float(np.mean(d))
    return A, float(np.sqrt(np.mean((d - A) ** 2))), len(d)


def fit_candidate(sat, observer, ts, tt, f_meas, dt=0.0):
    """dt: seconds added to the times before predicting (old elements put a satellite a few seconds along-track)."""
    if dt:
        tt = ts.tt_jd(tt.tt + dt / 86400.0)
    diff = (sat - observer).at(tt)
    alt = diff.altaz()[0].degrees
    pos, vel = diff.position.km, diff.velocity.km_per_s
    rr = (pos * vel).sum(axis=0) / np.linalg.norm(pos, axis=0)      # km/s, + = receding
    shape = -float(np.median(f_meas)) * rr / C_KM_S
    A, rms, kept = robust_fit(f_meas, shape)
    if not (np.isfinite(rms) and np.isfinite(A) and np.isfinite(alt).all()):
        raise ValueError("no finite position for this object at these times")   # one NaN scrambles the ranking sort
    return {
        "rms": rms,
        "A": A,
        "kept": kept,
        "min_el": float(alt.min()),
        "max_el": float(alt.max()),
        "span": float(shape.max() - shape.min()),
    }


def best_offset(sat, observer, ts, tt, f_meas, span=30.0, step=2.0):
    """The along-track time offset (s, within +-span) that fits best, with its fit.  It adds one free parameter, so a
    better rms is only meaningful when it is small (a few seconds) and the same for every pass of the satellite."""
    best = None
    for k in range(-int(round(span / step)), int(round(span / step)) + 1):
        try:
            r = fit_candidate(sat, observer, ts, tt, f_meas, dt=k * step)
        except Exception:                                    # noqa: BLE001
            continue
        if best is None or r["rms"] < best["rms"]:
            best = dict(r, dt=k * step)
    return best


def identify_group(group, elements, observer, ts, min_el=-1.0, top=5):
    tt = ts.from_datetimes([d["_t"] for d in group])
    f = np.array([d["f_hz"] for d in group], dtype=float)
    rows, rejected = [], 0
    for norad, sat in elements.items():
        try:
            r = fit_candidate(sat, observer, ts, tt, f)
        except Exception:            # decayed / propagation error for this epoch
            continue
        if r["min_el"] < min_el:
            rejected += 1
            continue
        r.update(norad=norad, name=getattr(sat, "name", "") or str(norad))
        rows.append(r)
    rows.sort(key=lambda r: r["rms"])
    out = rows[:top]
    pin = known_match(float(f.mean()), [d.get("payload_hex") for d in group if d.get("crc_ok")])
    if pin:                                                    # keep the satellites known for this channel in the list
        have = {r["norad"] for r in out}
        out = out + [r for r in rows if r["norad"] in pin[0] and r["norad"] not in have]
    return out, len(rows), rejected


def merge_overlapping(groups, min_overlap=0.5):
    """Merge groups (same SF/BW) whose time spans overlap: a hopping transmitter shows up as several
    frequency tracks that share one Doppler curve."""
    spans = [(g[0]["_t"], g[-1]["_t"]) for g in groups]
    used, merged = set(), []
    for i, g in enumerate(groups):
        if i in used:
            continue
        cur, (a0, a1) = [g], spans[i]
        used.add(i)
        changed = True
        while changed:
            changed = False
            for j, h in enumerate(groups):
                if j in used or (h[0]["sf"], h[0]["bw"]) != (g[0]["sf"], g[0]["bw"]):
                    continue
                b0, b1 = spans[j]
                ov = (min(a1, b1) - max(a0, b0)).total_seconds()
                short = min((a1 - a0).total_seconds(), (b1 - b0).total_seconds())
                if ov > 0 and ov >= min_overlap * max(short, 1.0):
                    cur.append(h)
                    used.add(j)
                    a0, a1 = min(a0, b0), max(a1, b1)
                    changed = True
        merged.append(cur)
    return merged


def identify_multi(tracks, elements, observer, ts, min_el=-1.0, top=5):
    """One orbit for several frequency tracks: each track gets its own constant."""
    dets = [d for g in tracks for d in g]
    tt = ts.from_datetimes([d["_t"] for d in dets])
    f = np.array([d["f_hz"] for d in dets], dtype=float)
    lab = np.concatenate([[k] * len(g) for k, g in enumerate(tracks)])
    rows, rejected = [], 0
    for norad, sat in elements.items():
        try:
            diff = (sat - observer).at(tt)
            alt = diff.altaz()[0].degrees
            pos, vel = diff.position.km, diff.velocity.km_per_s
            rr = (pos * vel).sum(axis=0) / np.linalg.norm(pos, axis=0)
        except Exception:
            continue
        if alt.min() < min_el:
            rejected += 1
            continue
        shape = -f * rr / C_KM_S
        if not (np.isfinite(shape).all() and np.isfinite(alt).all()):
            continue
        resid = np.empty_like(f)
        A = []
        for k in range(len(tracks)):
            m = lab == k
            ak = float(np.mean(f[m] - shape[m]))
            A.append(ak)
            resid[m] = f[m] - shape[m] - ak
        rows.append(dict(norad=norad, name=getattr(sat, "name", "") or str(norad),
                         rms=float(np.sqrt(np.mean(resid**2))), A=A,
                         min_el=float(alt.min()), max_el=float(alt.max()),
                         span=float(shape.max() - shape.min())))
    rows.sort(key=lambda r: r["rms"])
    return rows[:top], len(rows), rejected


def payload_text(d):
    h = d.get("payload_hex")
    if not h:
        return None
    b = bytes.fromhex(h)
    s = "".join(chr(c) if 32 <= c < 127 else "." for c in b)
    return s


SUMMARY_MARK = "=== SUMMARY ==="
RMS_DB_MAX = 300.0      # a candidate the SatNOGS DB may promote must fit the Doppler curve at least this well (Hz)


def is_tianqi(g):
    """Tianqi's carrier jumps by tens of kHz between frames, so a Doppler fit means nothing there."""
    f = sum(d["f_hz"] for d in g) / len(g)
    return g[0]["sf"] == 10 and g[0]["bw"] == 125000 and 400.15e6 <= f <= 400.40e6


def grade(g, rows):
    """identified / probable / ambiguous / single / tianqi / nofit for one group and its ranked candidates."""
    if is_tianqi(g):
        return "tianqi"
    if len(g) < 2:
        return "single"
    if not rows:
        return "nofit"
    best = rows[0]["rms"]
    run = rows[1]["rms"] if len(rows) > 1 else 1e9
    ratio = run / max(best, 1.0)
    if rows[0]["span"] < 100:
        return "ambiguous"
    if len(g) >= 3 and best <= 50 and ratio >= 3:
        return "identified"
    if best <= 150 and ratio >= 2:
        return "probable"
    return "ambiguous"


def lora_ok(row):
    """Known to transmit LoRa/FSK: the SatNOGS DB lists LoRa near this frequency, or TinyGS tracks the satellite."""
    return row.get("db", {}).get("status") == "lora" or row.get("tg", {}).get("listed", False)


# Frame layouts known for a satellite family: the start of every frame.  A Doppler or frequency match is not
# enough when the frames themselves look different (the Grifon satellites all send 143 bytes starting 8E FF FF FF FF 0A 06 01).
FORMATS = {"grifon": ("8effffffff0a0601", "Grifon")}

# Satellites known for a channel and/or frame layout: known-sats.json (see known.py).  A pass that fits an entry keeps those
# satellites among its candidates, and is named when one of them fits within RMS_PIN_MAX (or "one of A / B" when several do).
# These names are provisional: never offered for SatNOGS upload.
RMS_PIN_MAX = 300.0
KNOWN_FILE, KNOWN = known.KNOWN_FILE, known.KNOWN
load_known, known_match = known.load, known.match


def known_tag(f_hz, hexes=()):
    return known.tag(f_hz, hexes)


def format_check(names, frames):
    """('match' | 'mismatch' | '', why) for a candidate's name(s) and the group's CRC-ok frames; '' = no known layout
    for that name, or no frames."""
    low = " ".join(n for n in names if n).lower()
    for key, (hdr, label) in FORMATS.items():
        if key in low:
            hexes = [f["hex"].lower() for f in frames if f.get("hex")]
            if not hexes:
                return "", ""
            ok = sum(h.startswith(hdr) for h in hexes)
            if ok * 2 > len(hexes):
                return "match", f"frames carry the {label} header"
            return "mismatch", f"frames do not start with the {label} header {hdr.upper()} (they start {hexes[0][:16].upper()})"
    return "", ""


def modem_check(row, sf, bw):
    """Text when the SatNOGS transmitter near this frequency states a spreading factor or bandwidth the group does not use."""
    d = row.get("db", {})
    if d.get("status") not in ("lora", "lora-inactive"):
        return ""
    bad = []
    if d.get("sf") and int(d["sf"]) != int(sf):
        bad.append(f"SF{sf} heard, SatNOGS lists SF{d['sf']}")
    if d.get("bw") and abs(float(d["bw"]) - float(bw)) > 1:
        bad.append(f"BW {bw / 1e3:g}k heard, SatNOGS lists {d['bw'] / 1e3:g}k")
    return "; ".join(bad)


def annotate(results, db, tg=None):
    """Check every candidate against the SatNOGS DB (name, LoRa transmitter near the frequency) and the list of
    satellites TinyGS tracks.  This can confirm a Doppler winner, rescue a group the Doppler fit could not separate
    (exactly one candidate that is known to transmit LoRa and fits within 300 Hz), or flag a winner that neither
    source knows as a LoRa transmitter."""
    have = bool(db is not None and db.loaded) or bool(tg is not None and tg.loaded)
    for r in results:
        r["best"] = 0
        for row in r["rows"]:
            f = row["A"][0] if isinstance(row["A"], list) else row["A"]
            if db is not None and db.loaded:
                row["db"] = db.lora_near(row["norad"], f)
                row["dbname"], row["sat_id"], _ = db.name(row["norad"])
            else:
                row["db"], row["dbname"], row["sat_id"] = dict(status="unknown", text=""), "", ""
            row["tg"] = tg.find(row["norad"], row["name"], row["dbname"], f_hz=f) if tg is not None and tg.loaded \
                else dict(listed=False, name="", how="")
        if not have or r["grade"] in ("single", "tianqi", "nofit") or not r["rows"]:
            continue
        lora = [i for i, row in enumerate(r["rows"]) if lora_ok(row) and row["rms"] <= RMS_DB_MAX]
        best = r["rows"][0]
        r["fmt"] = ""
        if r["grade"] == "probable" and lora_ok(best):
            r["was"], r["grade"] = "probable", "identified"      # a listed LoRa satellite on a good fit counts as verified
        if r["grade"] == "identified":
            if not lora_ok(best):
                r["was"], r["grade"] = "identified", "unlisted"
        elif len(lora) == 1:
            r["grade"], r["best"] = "dbresolved", lora[0]
        elif r["grade"] == "probable" and not lora_ok(best):
            r["was"], r["grade"] = "probable", "unlisted"
        pin = known_match(r["fmid"], [f.get("hex") for f in r.get("frames", [])])
        pins = [i for i, row in enumerate(r["rows"]) if pin and row["norad"] in pin[0] and row["rms"] <= RMS_PIN_MAX]
        if pins and r["grade"] == "ambiguous":   # only what the normal checks left open
            pins.sort(key=lambda i: r["rows"][i]["rms"])
            r["was"], r["grade"], r["best"] = r["grade"], "dbresolved", pins[0]   # the channel list names it, the Doppler allows it
            names = " / ".join(r["rows"][i]["name"] for i in pins)
            r["why"] = (f"known for this channel: {pin[1]}" if pin[1] else "known for this channel") \
                + (f" (one of {names})" if len(pins) > 1 else "")
            r["alts"] = [r["rows"][i]["norad"] for i in pins]
            lora = pins[:1]
        # frames in a layout only one satellite sends (KOSAR's "TINYGS" text) beat a Doppler winner that is a constellation
        # which cannot transmit LoRa: the fit to it is a coincidence, and the satellite's own elements are a little off
        ent = known.entry(r["fmid"], [f.get("hex") for f in r.get("frames", [])])
        if ent and len(ent["prefix"]) >= 6 and r["grade"] in ("unlisted", "probable", "ambiguous") and r["rows"] \
                and not_lora_name(r["rows"][0]["name"]):
            idx = [i for i, row in enumerate(r["rows"]) if row["norad"] in ent["norad"]]
            if idx:
                r["was"], r["grade"], r["best"] = r["grade"], "dbresolved", idx[0]
                r["why"] = (f"frames carry the {ent['note']} layout, which no {r['rows'][0]['name']} sends: "
                            f"the Doppler fit to it ({r['rows'][0]['rms']:.0f} Hz) is a coincidence")
                r["alts"] = [r["rows"][i]["norad"] for i in idx]
        if r["grade"] in ("identified", "dbresolved"):
            # a name from the lists is only believed when the frames and the modem settings fit it as well
            b = r["rows"][r["best"]]
            r["fmt"], fwhy = format_check((b["name"], b.get("dbname", ""), b.get("tg", {}).get("name", "")),
                                          r.get("frames", []))
            why = fwhy if r["fmt"] == "mismatch" else modem_check(b, r["sf"], r["bw"])
            if why:
                r["was"], r["grade"], r["why"] = r["grade"], "mismatch", why
    return results


NOT_LORA = ("STARLINK", "KUIPER", "ONEWEB", "IRIDIUM", "GLOBALSTAR", "ORBCOMM", "MERIDIAN", "COSMOS", "GPS ", "NAVSTAR",
            "GALILEO", "BEIDOU", "GLONASS", "NOAA", "METEOR", "GOES", "INTELSAT", "SES-", "O3B", "YAOGAN")


def not_lora_name(name):
    n = (name or "").upper()
    return any(n.startswith(p) for p in NOT_LORA)


def best_row(r):
    return r["rows"][r["best"]]


def listed_as(b):
    """The name people know the satellite by: the TinyGS name, else the SatNOGS name (unless that is just the
    object letter, 'Object AG'), else the catalogue designation."""
    tg = b.get("tg", {})
    if tg.get("listed") and tg.get("name"):
        return tg["name"]
    d = b.get("dbname", "") or ""
    if d and not d.lower().startswith("object "):
        return d
    return b["name"]


NAMED_GRADES = ("identified", "probable", "dbresolved")


def boot_check(results, max_lines=14):
    """Lines for the BOOT-TIME CHECK section: the CSTP telemetry beacon has no satellite number, but time received minus uptime
    (the boot time) tells frames of one physical satellite from another (beacons.py).  Reports (1) one name given to passes that
    are different satellites, (2) one boot group whose named passes disagree, (3) unnamed passes in a group that Identify named
    elsewhere.  Provisional: no grade changes and nothing here is offered for upload."""
    frames = beacons.frames_from_results(results)
    if not frames:
        return []
    tracks = [tr for tr in beacons.group(frames) if len(tr) >= 2]
    named = {}
    for i, r in enumerate(results):
        if r["grade"] in NAMED_GRADES and r.get("rows") and r.get("best") is not None:
            b = best_row(r)
            named[i] = (listed_as(b), b["norad"], r["grade"])
    info = []
    for tr in tracks:
        idx = sorted({f[5] for _, f in tr})
        names = {named[i][:2] for i in idx if i in named}
        t0, t1 = min(f[0] for _, f in tr), max(f[0] for _, f in tr)
        mhz = sum(f[1] for _, f in tr) / len(tr)
        nums = [f[4] for _, f in tr]
        info.append(dict(boot=sum(b for b, _ in tr) / len(tr), idx=idx, names=names, t0=t0, t1=t1, mhz=mhz, n=len(tr),
                         lo=min(nums), hi=max(nums)))
    out = []
    byname = {}
    for t in info:
        for nm in t["names"]:
            byname.setdefault(nm, []).append(t)
    for nm, ts_ in sorted(byname.items(), key=lambda kv: kv[0][0]):
        near = [t for t in ts_ if abs(t["mhz"] - ts_[0]["mhz"]) < 0.1]
        if len(near) >= 2:
            out.append(f"  {nm[0]} is named on {len(near)} different satellites at {near[0]['mhz']:.2f} MHz (boot "
                       + "; boot ".join(f"{beacons.stamp(t['boot'])}, frame# {t['lo']}..{t['hi']}" for t in near[:4])
                       + "): at most one is right")
    for t in info:
        if len(t["names"]) > 1:
            out.append(f"  one satellite (boot {beacons.stamp(t['boot'])}, {t['mhz']:.2f} MHz) is named "
                       + " and ".join(sorted(n[0] for n in t["names"])) + ": the names cannot both be right")
    for t in info:
        if len(t["names"]) == 1:
            nm = next(iter(t["names"]))
            loose = [i for i in t["idx"] if i not in named and results[i]["grade"] not in ("tianqi",)]
            if loose:
                when = ", ".join(f"{results[i]['t0']:%m-%d %H:%M}" for i in loose[:4])
                out.append(f"  {nm[0]}: the beacon heard {when} ({results[loose[0]]['fmid'] / 1e6:.3f} MHz) has the boot time of a pass "
                           f"named {nm[0]} (boot {beacons.stamp(t['boot'])}): probably the same satellite")
    if not out:
        return []
    return ["BOOT-TIME CHECK  (CSTP beacons: frames of one satellite share a boot time and a frame number that only grows; provisional)"] \
        + out[:max_lines] + [""]


def summarize(results, n_det, n_obj, checked=()):
    """The ID list: which satellites were heard, named the way TinyGS / SatNOGS name them, sorted by how sure we are."""
    db_loaded = bool(checked)
    L = [f"IDENTIFY SUMMARY  ({n_det} detections in {len(results)} groups, {n_obj} catalog objects; "
         + (" and ".join(checked) + " checked)" if checked else "SatNOGS DB and TinyGS NOT checked, so non-LoRa objects "
            "are not filtered out)"), ""]
    by = {}
    for r in results:
        k = r["grade"]
        if k == "unlisted":
            k = "unlisted_" + r.get("was", "probable")
        by.setdefault(k, []).append(r)

    def objtable(title, note, items, why=None):
        L.append(f"{title}  ({note})")
        if not items:
            L.extend(["  none", ""])
            return
        agg = {}
        for r in items:
            b = best_row(r)
            a = agg.setdefault(b["norad"], dict(b=b, f=[], passes=0, dets=0, rms=[], t1=r["t1"], beat=[], was=r.get("was", ""),
                                                  fmt=r.get("fmt", ""), why=r.get("why", "")))
            a["f"].append(b["A"] / 1e6 if not isinstance(b["A"], list) else b["A"][0] / 1e6)
            a["passes"] += 1
            a["dets"] += r["n"]
            a["rms"].append(b["rms"])
            a["t1"] = max(a["t1"], r["t1"])
            a["beat"] += [x["name"] for x in r["rows"] if x is not b and x["rms"] <= RMS_DB_MAX][:2]
        L.append(f"  {'listed as':<22}{'heard as':<16}{'NORAD':>7}  {'MHz':>8}  {'passes':>6}  {'frames':>6}  {'fit Hz':>6}  "
                 f"{'last heard':<11}  notes")
        for norad, a in sorted(agg.items(), key=lambda kv: -kv[1]["dets"]):
            b = a["b"]
            f = sum(a["f"]) / len(a["f"])
            note = why(b, a) if why else ""
            L.append(f"  {listed_as(b)[:21]:<22}{b['name'][:15]:<16}{norad:>7}  {f:>8.3f}  {a['passes']:>6}  {a['dets']:>6}  "
                     f"{max(a['rms']):>6.0f}  {a['t1']:%m-%d %H:%M}  {note}")
        L.append("")

    def sources(b):
        tg = b.get("tg", {})
        has_db = b.get("db", {}).get("status") == "lora"
        s = [x for x in ("TinyGS" if tg.get("listed") else "", "SatNOGS LoRa" if has_db else "") if x]
        out = "listed by " + " + ".join(s) if s else ""
        d = b.get("db", {})
        if d.get("status") == "other":          # SatNOGS knows its transmitters, none here: a new or unlisted downlink
            out += "; SatNOGS has " + d.get("text", "").replace("listed: ", "").replace(" (no LoRa here)", "") + " only"
        return out

    def why_unlisted(b, a):
        if not_lora_name(b["name"]) or not_lora_name(b.get("dbname", "")):
            return "not a LoRa satellite"
        d = b.get("db", {})
        if d.get("status") == "other":
            return "SatNOGS lists other modes only: " + d.get("text", "")
        if b.get("dbname") and b["dbname"].lower().startswith("object "):
            return "unnamed object in SatNOGS"
        return "in neither list as LoRa"

    if db_loaded:
        objtable("CONFIRMED", "tight Doppler fit with a clear winner, and TinyGS tracks it or SatNOGS lists LoRa there; "
                 "or a good fit (150 Hz) on a satellite they list; offered for the SatNOGS upload", by.get("identified", []),
                 lambda b, a: sources(b) + ("; looser fit, verified by the list" if a["was"] == "probable" else "")
                 + ("; frame layout matches" if a["fmt"] == "match" else ""))
        objtable("LISTED, BUT THE FRAMES DO NOT FIT", "the name comes from the lists, but the frame layout or the modem settings "
                 "(SF, bandwidth) differ from what is known for that satellite; treat as unidentified. Not offered for upload",
                 by.get("mismatch", []), lambda b, a: a["why"])
        objtable("FIT IS GOOD BUT NOT LISTED", "same quality of fit, but neither list has it as LoRa: a satellite they do not "
                 "know yet, or the wrong object in the same orbit", by.get("unlisted_identified", []), why_unlisted)
        objtable("PROBABLE, NOT LISTED", "treat as a false match or an unknown object", by.get("unlisted_probable", []),
                 why_unlisted)
        objtable("RESOLVED FROM CLOSE CALLS", "Doppler could not separate the candidates; only one is known as LoRa here. "
                 "Not offered for upload", by.get("dbresolved", []),
                 lambda b, a: sources(b) + ("; " + a["why"] if "coincidence" in a.get("why", "")
                                            else (("; beat " + ", ".join(sorted(set(a["beat"]))[:2])) if a["beat"] else "")))
    else:
        objtable("IDENTIFIED", "3+ frames, tight Doppler fit with a clear winner", by.get("identified", []))
        objtable("PROBABLE", "good fit, but few frames or a looser fit", by.get("probable", []))
    amb = [r for r in by.get("ambiguous", []) if r["n"] >= 3]
    L.append("WORTH A LOOK  (3+ frames but several objects fit equally well; the Doppler curve cannot separate them)")
    if amb:
        for r in amb:
            def tag(row):
                return f"{row['name'][:20]} ({row['rms']:.0f} Hz" + (", LoRa listed" if lora_ok(row) else "") + ")"
            L.append(f"  {r['fmid'] / 1e6:9.3f} MHz  SF{r['sf']}/{r['bw'] / 1e3:g}k  {r['n']:>2} frames  "
                     f"{r['t0']:%m-%d %H:%M}  " + tag(r["rows"][0])
                     + (f" vs {tag(r['rows'][1])}" if len(r["rows"]) > 1 else ""))
    else:
        L.append("  none")
    L.append("")
    try:
        L.extend(boot_check(results))
    except Exception as e:                                          # noqa: BLE001  a check must never break the summary
        L.append(f"(boot-time check skipped: {type(e).__name__}: {e})")
        L.append("")
    nt = by.get("tianqi", [])
    L.append("NOT USABLE")
    L.append(f"  {len(by.get('single', []))} groups with a single frame (one point cannot define a Doppler curve)")
    if nt:
        L.append(f"  {len(nt)} Tianqi groups at 400.2 MHz (the carrier jumps by tens of kHz between frames; the "
                 f"satellite is named from byte 7, see the TIANQI section of the report)")
    n2 = len([r for r in by.get("ambiguous", []) if r["n"] < 3]) + len(by.get("nofit", []))
    L.append(f"  {n2} other groups with 2 frames and no clear winner")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--detections", required=True)
    ap.add_argument("--elements", required=True)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--alt", type=float, default=0.0, help="metres")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--min-el", type=float, default=-1.0, help="reject if below this at any detection")
    ap.add_argument("--crc-only", action="store_true", help="use only detections with crc_ok true")
    ap.add_argument("--json", metavar="FILE", help="also write the identified/probable groups with their CRC-ok frames "
                    "to FILE (used by the SatNOGS upload)")
    ap.add_argument("--no-satnogs", action="store_true", help="do not check candidates against the SatNOGS DB")
    ap.add_argument("--no-tinygs", action="store_true", help="do not check candidates against the TinyGS satellite list")
    ap.add_argument("--cache-dir", help="where the SatNOGS DB download is cached (default: next to the detection file)")
    ap.add_argument("--reuse", metavar="FILE",
                    help="keep every fitted pass in FILE and do not fit a pass again whose detections are unchanged "
                         "(a stopped run resumes where it stopped)")
    ap.add_argument("--known", metavar="FILE", default=KNOWN_FILE,
                    help="satellites known for a channel or frame layout (default: known-sats.json next to identify.py)")
    ap.add_argument("--refit", action="store_true", help="with --reuse: ignore the saved fits and fit everything again")
    ap.add_argument("--merge", action="store_true",
                    help="also fit overlapping frequency tracks together (frequency-hopping transmitters)")
    a = ap.parse_args(argv)
    nk = load_known(a.known)
    print(f"known satellites list: {nk} entr{'y' if nk == 1 else 'ies'} from {a.known}" if nk else
          f"known satellites list: none ({a.known} missing or empty)")

    ts = load.timescale()
    obs = wgs84.latlon(a.lat, a.lon, a.alt)
    dets = load_detections(a.detections)
    if a.crc_only:
        dets = [d for d in dets if d.get("crc_ok")]
    elements = load_elements(a.elements, ts)
    print(f"{len(dets)} detections, {len(elements)} catalog objects", file=sys.stderr)
    try:
        import elemage
        _ts = [d["_t"].timestamp() for d in dets]
        _r = elemage.assess(a.elements, ref_times=_ts or None)
        if _r["level"] != "ok":
            print("WARNING: " + _r["text"], file=sys.stderr)
    except Exception as e:                        # noqa: BLE001
        print(f"(could not check element age: {e})", file=sys.stderr)

    db = None
    if not a.no_satnogs:
        import satnogs_db
        print("loading the SatNOGS DB (cached for a day)...", file=sys.stderr)
        db = satnogs_db.SatnogsDB(a.cache_dir or os.path.dirname(os.path.abspath(a.detections)))
        if not db.load():
            print(f"WARNING: SatNOGS DB not available ({db.error or 'empty'}); candidates are not cross-checked.", file=sys.stderr)
    tg = None
    if not a.no_tinygs:
        import tinygs_list
        tg = tinygs_list.TinyGS(a.cache_dir or os.path.dirname(os.path.abspath(a.detections)))
        if not tg.load():
            print(f"WARNING: TinyGS list not available ({tg.error or 'empty'}); candidates are not cross-checked with it.",
                  file=sys.stderr)
    groups = group_detections(dets)
    results = []
    fits = {} if (a.refit or not a.reuse) else load_fit_cache(a.reuse)
    saved = dict(fits)                       # entries of passes not reached yet survive a stopped run
    n_reused = 0
    seen = set()
    print(f"{len(groups)} groups to fit", file=sys.stderr)
    for gi, g in enumerate(groups, 1):
        t0, t1 = g[0]["_t"], g[-1]["_t"]
        fs = np.array([d["f_hz"] for d in g])
        key = group_key(g)
        seen.add(key)
        old = fits.get(key)
        if old is not None:
            n_reused += 1
            print(f"\n=== group {gi}/{len(groups)}: {len(g)} detections  SF{g[0]['sf']} BW{g[0]['bw']/1e3:g}k  "
                  f"{t0:%Y-%m-%d %H:%M:%S}..{t1:%H:%M:%S} UTC  "
                  f"{fs.min()/1e6:.4f}-{fs.max()/1e6:.4f} MHz")
            top1 = old["rows"][0]["name"] if old["rows"] else "no candidate"
            print(f"    fitted in an earlier run, not fitted again (best: {top1})")
            results.append(dict(json.loads(json.dumps(old)), t0=t0, t1=t1))
            continue
        print(f"\n=== group {gi}/{len(groups)}: {len(g)} detections  SF{g[0]['sf']} BW{g[0]['bw']/1e3:g}k  "
              f"{t0:%Y-%m-%d %H:%M:%S}..{t1:%H:%M:%S} UTC  "
              f"{fs.min()/1e6:.4f}-{fs.max()/1e6:.4f} MHz")
        for d in g:
            p = payload_text(d)
            if p and d.get("crc_ok"):
                print(f"    decoded @ {d['_t']:%H:%M:%S}: {p}")
        rows, n_ok, n_rej = identify_group(g, elements, obs, ts, a.min_el, max(a.top, 8))
        res = dict(rows=rows, n=len(g), sf=g[0]["sf"], bw=g[0]["bw"],
                   fmid=float(fs.mean()), grade=grade(g, rows),
                   frames=[dict(t=d["_t"].isoformat(), hex=d["payload_hex"]) for d in g
                           if d.get("crc_ok") and d.get("payload_hex")])
        if a.reuse:                                    # the raw fit, before the database checks change the rows
            saved[key] = json.loads(json.dumps(dict(res, t0=t0.isoformat(), t1=t1.isoformat()), default=_jsonable))
            try:
                save_fit_cache(a.reuse, saved)
            except OSError as e:
                print(f"(could not save the fit cache: {e})", file=sys.stderr)
        results.append(dict(res, t0=t0, t1=t1))
        if not rows:
            print("    no candidate above the horizon fits")
            continue
        print(f"    {n_ok} objects were up at every detection time ({n_rej} ruled out by visibility)")
        print(f"    {'object':<22}{'NORAD':>8}{'rms Hz':>9}{'tx f0 MHz':>12}{'el range':>12}")
        for r in rows[:a.top]:
            print(f"    {r['name'][:21]:<22}{r['norad']:>8}{r['rms']:>9.1f}"
                  f"{r['A']/1e6:>12.4f}{r['min_el']:>6.0f}-{r['max_el']:.0f} deg")
        span = rows[0]["span"]
        notes = []
        if len(g) < 3:
            notes.append(f"only {len(g)} detection(s): ranking is weak")
        if span < 500:
            notes.append(f"Doppler span only {span:.0f} Hz")
        if len(rows) > 1 and rows[1]["rms"] < 1.5 * max(rows[0]["rms"], 1.0):
            notes.append("runner-up is within 1.5x of the best: not separable")
        if notes:
            print("    caution: " + "; ".join(notes))

    if a.merge:
        allg = group_detections(dets)
        for mi, tracks in enumerate(merge_overlapping(allg), 1):
            if len(tracks) < 2:
                continue
            n = sum(len(g) for g in tracks)
            d0 = min(g[0]["_t"] for g in tracks)
            d1 = max(g[-1]["_t"] for g in tracks)
            print(f"\n=== merged pass {mi}: {len(tracks)} frequency tracks, {n} detections  "
                  f"{d0:%H:%M:%S}..{d1:%H:%M:%S} UTC  (one orbit, one constant per track)")
            rows, n_ok, n_rej = identify_multi(tracks, elements, obs, ts, a.min_el, a.top)
            if not rows:
                print("    no candidate above the horizon fits")
                continue
            print(f"    {n_ok} objects up at every detection time ({n_rej} ruled out)")
            print(f"    {'object':<22}{'NORAD':>8}{'rms Hz':>9}{'el range':>12}   track constants (MHz)")
            for r in rows:
                print(f"    {r['name'][:21]:<22}{r['norad']:>8}{r['rms']:>9.1f}"
                      f"{r['min_el']:>6.0f}-{r['max_el']:.0f} deg   "
                      + " ".join(f"{x/1e6:.4f}" for x in r["A"]))
            if len(rows) > 1 and rows[1]["rms"] < 1.5 * max(rows[0]["rms"], 1.0):
                print("    caution: runner-up within 1.5x of the best: not separable")


    if a.reuse:                                   # finished: drop fits of passes that no longer exist
        try:
            save_fit_cache(a.reuse, {k: v for k, v in saved.items() if k in seen})
        except OSError:
            pass
    if n_reused:
        print(f"\n{n_reused} of {len(groups)} groups were fitted in an earlier run and not fitted again "
              f"(database checks are always redone).")
    annotate(results, db, tg)
    if a.json:
        keep = []
        for r in results:
            if r["grade"] in ("identified", "probable", "dbresolved"):
                b = r["rows"][r["best"]]
                keep.append(dict(grade=r["grade"], norad=b["norad"], name=b["name"], rms=b["rms"], n=r["n"],
                                 t0=r["t0"].isoformat(), t1=r["t1"].isoformat(), sf=r["sf"], bw=r["bw"],
                                 f_mhz=r["fmid"] / 1e6, db_name=b.get("dbname", ""), sat_id=b.get("sat_id", ""),
                                 tinygs=b.get("tg", {}).get("name", ""),
                                 frames=r["frames"]))
        with open(a.json, "w") as f:
            json.dump(keep, f)
    print("\n" + SUMMARY_MARK)
    print(summarize(results, len(dets), len(elements),
                    [n for n, x in (("SatNOGS DB", db), ("TinyGS", tg)) if x is not None and x.loaded]))


if __name__ == "__main__":
    main()
