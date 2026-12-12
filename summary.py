# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""The plain-language SUMMARY at the top of the report, with the satellites that are not named yet.

Three kinds of unnamed transmitter are listed:
  * the 130-byte family (frames that start with a satellite number and carry a three-letter tag): one row per first byte;
  * CSTP telemetry beacons, told apart by frame counter and boot time (see beacons.py): one row per spacecraft;
  * other frame formats nobody has named yet.
Everything that is already named (PROVES, Tianqi, KOSAR) gets one line.  Names from known-sats.json are provisional.
"""
import json
import os
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone

import beacons
import classify
import known

BOOT_TOGETHER_S = 900.0                     # satellites whose boot times are this close were probably switched on together
FAMILY_130 = bytes.fromhex("0cffff0000")    # bytes 3..7 of every 130-byte frame
MAX_OTHER = 12


def multi_day(rows):
    ts = [r["t"] for r in rows if r.get("t")]
    return bool(ts) and min(ts)[:10] != max(ts)[:10]


def ts(t, multi, end=19):
    """'HH:MM:SS' of an ISO time, with 'MM-DD ' in front when the log spans more than one UTC day."""
    return (t[5:10] + " " + t[11:end]) if multi else t[11:end]


def _epoch(t):
    return datetime.fromisoformat(str(t).replace("Z", "+00:00")).timestamp()


def _stamp(sec, multi=True):
    d = datetime.fromtimestamp(sec, timezone.utc)
    return d.strftime("%m-%d %H:%M" if multi else "%H:%M")


def _is_tianqi(r):
    return r.get("sf") == 10 and 400.15e6 <= (r.get("f_hz") or 0) <= 400.40e6


def named_line(rows, ok):
    """One line: what is already named."""
    parts = []
    try:
        pp = classify.proves_passes(rows)
        names = sorted({p["verdict"] for p in pp if p.get("verdict") and not p["verdict"].startswith("several")})
        if names:
            parts.append("PROVES " + ", ".join(names) + f" ({len(pp)} pass{'es' if len(pp) != 1 else ''})")
    except Exception:                                      # noqa: BLE001  (a summary must never break the report)
        pass
    try:
        conf = [s for s in classify._tianqi.summary() if len(s["cand"]) == 1 and s["passes"] >= 2]
        if conf:
            parts.append(f"Tianqi ({len(conf)} satellites confirmed)")
    except Exception:                                      # noqa: BLE001
        pass
    nk = sum(1 for r in ok if classify.family(classify._pb(r)) == "kosar")
    if nk:
        parts.append(f"KOSAR 1.5 ({nk} frames)")
    return parts


def family130(ok):
    """{(first byte, tag): [rows]} for the 130-byte family."""
    d = defaultdict(list)
    for r in ok:
        p = classify._pb(r)
        if p and len(p) >= 16 and p[3:8] == FAMILY_130:
            tag = p[13:16]
            if all(65 <= c <= 90 or 48 <= c <= 57 for c in tag):
                d[(p[0], tag.decode())].append(r)
    return d


def _mhz_range(rows):
    f = sorted(r["f_hz"] / 1e6 for r in rows)
    return f"{f[0]:.3f}-{f[-1]:.3f}" if f[-1] - f[0] > 0.0005 else f"{f[0]:.3f}"


def beacon_tracks(rows, singles=None):
    """Spacecraft told apart by boot time and frame counter.  [dict] sorted by first reception.
    A beacon frame that matches no other frame is not a track; it is appended to `singles` (a list) when one is given."""
    frames, seen = [], set()
    for r in rows:
        if not r.get("crc_ok") or not r.get("payload_hex") or not r.get("t"):
            continue
        key = (r["t"], round(r.get("f_hz") or 0), r["payload_hex"])
        if key in seen:
            continue
        seen.add(key)
        p = classify._pb(r)
        if not p or classify.family(p) != "cstp-tlm":
            continue
        d = classify.decode_cstp(p)
        if not d or d.get("layout_differs") or d.get("uptime_s") is None:
            continue
        t = _epoch(r["t"])
        tot = int.from_bytes(p[20:24], "little")                  # total uptime since power-on (bytes 20-23)
        tot = tot if int(d["uptime_s"]) <= tot <= 4000 * 86400 else None
        frames.append((t, r["f_hz"] / 1e6, int(d["uptime_s"]), int(d.get("resets", 0)), int(d.get("frame", 0)),
                       d["unix"] - t, bool(d.get("clock_ok")), d.get("utc", "?"), None if tot is None else t - tot))
    out = []
    for tr in beacons.group(frames):
        if len(tr) < 2:
            if singles is not None:
                singles.append(dict(t=tr[0][1][0], mhz=tr[0][1][1], fr=tr[0][1][4], boot=tr[0][0]))
            continue
        its = [it for _, it in tr]
        boots = [b for b, _ in tr]
        offs = [it[5] for it in its if it[6]]
        nums = [i[4] for i in sorted(its, key=lambda i: i[0])]
        ons = [i[8] for i in its if i[8] is not None]
        out.append(dict(on=statistics.median(ons) if ons else None, back=any(b < a for a, b in zip(nums, nums[1:])), n=len(its), mhz=(min(i[1] for i in its), max(i[1] for i in its)),
                        fr=(min(i[4] for i in its), max(i[4] for i in its)), t0=min(i[0] for i in its),
                        t1=max(i[0] for i in its), boot=statistics.mean(boots), resets=its[-1][3],
                        off=statistics.median(offs) if offs else None, reads=its[0][7]))
    out.sort(key=lambda x: x["t0"])
    return out


WEEK_S = 7 * 86400.0
WEEK_SLACK_S = 180.0
LAUNCHES_FILE = os.environ.get("LORASCAN_LAUNCHES") or next(
    (p for p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), n) for n in ("launches.json", "launches.example.json")) if os.path.exists(p)), "")


def load_launches(path=None):
    """((name, power-on epoch seconds, tolerance seconds), ...) from launches.json (your own list; launches.example.json shows the
    format).  A missing or damaged file means no labels."""
    out = []
    try:
        with open(path or LAUNCHES_FILE) as f:
            raw = json.load(f)
        for e in raw.get("launches", []) if isinstance(raw, dict) else raw:
            t = datetime.fromisoformat(str(e["poweron"]).replace("Z", "+00:00"))
            out.append((str(e["name"]), t.timestamp(), float(e.get("tol_hours", 4)) * 3600.0))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        out = []
    return tuple(out)


LAUNCHES = load_launches()


def launch_label(on):
    """The launch name from launches.json when the power-on time falls where that launch deployed its satellites, else ''."""
    if on is None:
        return ""
    for name, t0, tol in LAUNCHES:
        if abs(on - t0) <= tol:
            return name
    return ""


def join_weekly(tracks):
    """One row per satellite.  A track continues an earlier one on the same channel when its boot time is a whole number of
    weeks (1 to 4) later, within WEEK_SLACK_S, and it starts after the earlier one ended: the satellite rebooted.  Two tracks
    that overlap in time are never joined (two spacecraft that share a boot time).  [dict] with `tracks` (the pieces)."""
    sats = []
    for t in sorted(tracks, key=lambda x: x["t0"]):
        mid = sum(t["mhz"]) / 2
        best = None
        for s in sats:
            last = s["tracks"][-1]
            if s["closed"] or last["t1"] >= t["t0"] or abs(sum(last["mhz"]) / 2 - mid) > 0.06:
                continue
            d = t["boot"] - last["boot"]
            k = round(d / WEEK_S)
            if 1 <= k <= 4 and abs(d - k * WEEK_S) <= WEEK_SLACK_S and (best is None or abs(d - k * WEEK_S) < best[0]):
                best = (abs(d - k * WEEK_S), s)
        if best:
            best[1]["tracks"].append(t)
        else:
            sats.append(dict(tracks=[t], closed=False))
    out = []
    for s in sats:
        ts_ = s["tracks"]
        ons = [t["on"] for t in ts_ if t["on"] is not None]
        out.append(dict(tracks=ts_, n=sum(t["n"] for t in ts_), mhz=(min(t["mhz"][0] for t in ts_), max(t["mhz"][1] for t in ts_)),
                        fr=(min(t["fr"][0] for t in ts_), max(t["fr"][1] for t in ts_)), t0=ts_[0]["t0"], t1=max(t["t1"] for t in ts_),
                        boots=[t["boot"] for t in ts_], back=any(t["back"] for t in ts_), off=ts_[-1]["off"], reads=ts_[-1]["reads"],
                        on=statistics.median(ons) if ons else None))
    out.sort(key=lambda x: x["t0"])
    return out


def clock_text(off, reads):
    if off is None or abs(off) > 30 * 86400:                # a clock years off was never set
        return f"clock not set (reads {reads[:10]})"
    if abs(off) < 120:
        return f"clock right ({off:+.0f} s)"
    h = off / 3600.0
    if abs(h) < 24 and abs(h - round(h)) * 60 < 5:
        return f"clock {abs(round(h))} h {'ahead of' if h > 0 else 'behind'} UTC"
    return f"clock wrong ({off / 86400:+.1f} days)"


def boot_groups(sats):
    """Lists of satellite numbers (1-based, in table order) whose first boot lies within BOOT_TOGETHER_S of the earliest one
    in the list.  The window is anchored on that first boot and never chained, so a long run of boots does not become one batch."""
    order = sorted(range(len(sats)), key=lambda i: sats[i]["boots"][0])
    groups, cur = [], []
    for i in order:
        if cur and sats[i]["boots"][0] - sats[cur[0]]["boots"][0] > BOOT_TOGETHER_S:
            groups.append(cur)
            cur = []
        cur.append(i)
    if cur:
        groups.append(cur)
    return [[i + 1 for i in g] for g in groups if len(g) >= 2]


def other_formats(rows, ok):
    """Rows of formats that are neither named nor one of the two families above: [(family, cluster rows)]."""
    d = defaultdict(list)
    for r in ok:
        p = classify._pb(r)
        fam = classify.family(p)
        if fam in ("kosar", "cstp-tlm") or fam.startswith("tag-") or fam.startswith("PROVES-") or _is_tianqi(r):
            continue
        d[fam].append(r)
    out = []
    for fam, rs in sorted(d.items()):
        for c in classify.cluster(rs):
            out.append((fam, c))
    out.sort(key=lambda x: -len(x[1]))
    return out


def summary_lines(rows, status=None):
    known.ensure()
    ok = [r for r in rows if r.get("crc_ok")]
    if not rows:
        return []
    multi = multi_day(rows)
    ts_all = sorted(r["t"] for r in rows if r.get("t"))
    days = (_epoch(ts_all[-1]) - _epoch(ts_all[0])) / 86400.0
    bad = [r for r in rows if r.get("state") in ("crc_bad", "no_decode", "truncated")]
    L = ["", "SUMMARY  (plain language; the detail follows)",
         f"  Watched {ts_all[0][:16].replace('T', ' ')} to {ts_all[-1][:16].replace('T', ' ')} UTC ({days:.1f} days): "
         f"{len(rows)} detections, {len(ok)} decoded cleanly ({100 * len(ok) // max(1, len(rows))} %), "
         f"{len(bad)} not decoded."]
    named = named_line(rows, ok)
    L.append("  Already named: " + ("; ".join(named) if named else "none") + ". Everything below has no confirmed name; a name in a table is a provisional guess.")
    f130 = family130(ok)
    singles = []
    tracks = beacon_tracks(rows, singles)
    oth = other_formats(rows, ok)
    n130 = sum(len(v) for v in f130.values())
    L.append("")
    L.append(f"  A. 130-byte family: {n130} frames from {len(f130)} different first bytes. The first byte is a satellite "
             f"number, so each row is one transmitter; the tag (three letters) is the frame type.")
    sats = join_weekly(tracks)
    bg = boot_groups(sats)
    byl = Counter(launch_label(s["on"]) or "other" for s in sats)
    L.append(f"  B. CSTP beacons: {len(sats)} spacecraft, told apart by boot time (a reboot a whole number of weeks later is "
             f"the same spacecraft). Launch from the power-on time: "
             + ", ".join(f"{n} {k}" for k, n in sorted(byl.items(), key=lambda kv: (kv[0] == 'other', kv[0]))) + ".")
    L.append(f"  C. Other formats nobody has named: {sum(len(c) for _, c in oth)} frames on {len(oth)} channels.")
    L.append("  Names below are provisional (first byte seen on a pass); no orbit fit has confirmed them. "
             "See docs/example.md.")

    L += ["", "NO CONFIRMED NAME, A: 130-byte family  (first byte, tag, frames, channel MHz, days seen, provisional name; - = no guess at all)"]
    if f130:
        for (b0, tag), rs in sorted(f130.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            name = known.layout_name(rs[0].get("payload_hex")) or "-"
            L.append(f"  {b0:02x}  {tag}  {len(rs):4d} frames  {_mhz_range(rs):<15} {len({r['t'][:10] for r in rs})} day(s)  {name}")
    else:
        L.append("  (none)")

    L += ["", "NO CONFIRMED NAME, B: CSTP beacon spacecraft  (one row per spacecraft; boot = time received minus uptime since boot; "
              "power-on = time received minus total uptime, which names the launch)",
          f"  {'#':>2} {'channel MHz':<15} {'frames':>6} {'frame numbers':<15} {'seen (UTC)':<24} {'power-on (UTC) / launch':<30} boots (UTC); clock"]
    for i, s in enumerate(sats, 1):
        on = "-" if s["on"] is None else (datetime.fromtimestamp(s["on"], timezone.utc).strftime("%Y-%m-%d %H:%M")
                                          + (f" {launch_label(s['on'])}" if launch_label(s["on"]) else ""))
        bt = ", ".join(_stamp(b, True) for b in s["boots"][:3]) + (" ..." if len(s["boots"]) > 3 else "")
        L.append(f"  {i:>2} {_mhz_range([dict(f_hz=s['mhz'][0] * 1e6), dict(f_hz=s['mhz'][1] * 1e6)]):<15} {s['n']:>6} "
                 f"#{s['fr'][0]}-#{s['fr'][1]}{'!' if s['back'] else '':<8} {_stamp(s['t0'], True)}..{_stamp(s['t1'], True):<14} "
                 f"{on:<30} {bt}; {clock_text(s['off'], s['reads'])}")
    if not sats:
        L.append("  (none with two or more frames)")
    if any(s["back"] for s in sats):
        L.append("  ! the frame number goes backwards while the uptime goes forwards: two spacecraft that share one boot time, "
                 "or a counter that restarts. Not settled; see docs/example.md.")
    if singles:
        L.append(f"  seen only once, so not placed ({len(singles)}): " + "; ".join(
            f"#{s['fr']} {_stamp(s['t'], True)} {s['mhz']:.3f} MHz, boot {_stamp(s['boot'], True)}"
            for s in sorted(singles, key=lambda s: s["t"])[:6]) + (" ..." if len(singles) > 6 else ""))
    for g in bg[:8]:
        L.append(f"  first booted within {BOOT_TOGETHER_S / 60:.0f} minutes of each other: " + ", ".join(f"#{i}" for i in g))
    if len(bg) > 8:
        L.append(f"  ... and {len(bg) - 8} more such batches")

    L += ["", "NO CONFIRMED NAME, C: other formats  (family, frames, channel MHz, hint)"]
    for fam, c in oth[:MAX_OTHER]:
        mid = (min(r["f_hz"] for r in c) + max(r["f_hz"] for r in c)) / 2
        hints = classify.channel_hints(mid, c[0]["bw"])
        h = "; ".join(f"{n} {nom:.3f}" for n, nom, _ in hints[:2]) or "no hint"
        L.append(f"  {fam:<10} {len(c):4d} frames  {_mhz_range(c):<15} {h}")
    if len(oth) > MAX_OTHER:
        L.append(f"  ... and {len(oth) - MAX_OTHER} smaller channels")
    if not oth:
        L.append("  (none)")
    return L
