# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""The plain-language SUMMARY at the top of the report, with the satellites that are not named yet.

Three kinds of unnamed transmitter are listed:
  * the 130-byte family (frames that start with a satellite number and carry a three-letter tag): one row per first byte;
  * CSTP telemetry beacons, told apart by frame counter and boot time (see beacons.py): one row per spacecraft;
  * other frame formats nobody has named yet.
Everything that is already named (PROVES, Tianqi, KOSAR) gets one line.  Names from known-sats.json are provisional.
"""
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
        frames.append((t, r["f_hz"] / 1e6, int(d["uptime_s"]), int(d.get("resets", 0)), int(d.get("frame", 0)),
                       d["unix"] - t, bool(d.get("clock_ok")), d.get("utc", "?")))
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
        out.append(dict(back=any(b < a for a, b in zip(nums, nums[1:])), n=len(its), mhz=(min(i[1] for i in its), max(i[1] for i in its)),
                        fr=(min(i[4] for i in its), max(i[4] for i in its)), t0=min(i[0] for i in its),
                        t1=max(i[0] for i in its), boot=statistics.mean(boots), resets=its[-1][3],
                        off=statistics.median(offs) if offs else None, reads=its[0][7]))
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


def boot_groups(tracks):
    """Lists of track numbers (1-based, in table order) whose boot times lie within BOOT_TOGETHER_S of the next one."""
    order = sorted(range(len(tracks)), key=lambda i: tracks[i]["boot"])
    groups, cur = [], []
    for i in order:
        if cur and tracks[i]["boot"] - tracks[cur[-1]]["boot"] > BOOT_TOGETHER_S:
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
    nb = len(tracks)
    bg = boot_groups(tracks)
    L.append(f"  B. CSTP beacons: {nb} spacecraft told apart by frame counter and boot time"
             + (f"; {sum(len(g) for g in bg)} of them booted within {BOOT_TOGETHER_S / 60:.0f} minutes of another one "
                f"(switched on together, a sign of one batch)." if bg else "."))
    L.append(f"  C. Other formats nobody has named: {sum(len(c) for _, c in oth)} frames on {len(oth)} channels.")
    L.append("  Names below are provisional (first byte seen on a pass); no orbit fit has confirmed them. "
             "See docs/open-questions.md.")

    L += ["", "NO CONFIRMED NAME, A: 130-byte family  (first byte, tag, frames, channel MHz, days seen, provisional name; - = no guess at all)"]
    if f130:
        for (b0, tag), rs in sorted(f130.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            name = known.layout_name(rs[0].get("payload_hex")) or "-"
            L.append(f"  {b0:02x}  {tag}  {len(rs):4d} frames  {_mhz_range(rs):<15} {len({r['t'][:10] for r in rs})} day(s)  {name}")
    else:
        L.append("  (none)")

    L += ["", "NO CONFIRMED NAME, B: CSTP beacon spacecraft  (told apart by boot time = time received minus uptime; "
              "boot times within minutes of each other mean switched on together)",
          f"  {'#':>2} {'channel MHz':<15} {'frames':>6} {'frame numbers':<14} {'seen (UTC)':<26} {'booted (UTC)':<12} clock"]
    for i, t in enumerate(tracks, 1):
        L.append(f"  {i:>2} {_mhz_range([dict(f_hz=t['mhz'][0] * 1e6), dict(f_hz=t['mhz'][1] * 1e6)]):<15} {t['n']:>6} "
                 f"#{t['fr'][0]}-#{t['fr'][1]}{'!' if t['back'] else ' ':<9} {_stamp(t['t0'], True)}..{_stamp(t['t1'], True):<11} "
                 f"{_stamp(t['boot'], True):<12} {clock_text(t['off'], t['reads'])}")
    if not tracks:
        L.append("  (none with two or more frames)")
    if any(t["back"] for t in tracks):
        L.append("  ! the frame number goes backwards while the uptime goes forwards: two spacecraft that share one boot time, "
                 "or a counter that restarts. Not settled; see docs/open-questions.md.")
    if singles:
        L.append(f"  seen only once, so not placed ({len(singles)}): " + "; ".join(
            f"#{s['fr']} {_stamp(s['t'], True)} {s['mhz']:.3f} MHz, boot {_stamp(s['boot'], True)}"
            for s in sorted(singles, key=lambda s: s["t"])[:6]) + (" ..." if len(singles) > 6 else ""))
    for g in bg:
        L.append("  booted together: " + ", ".join(f"#{i}" for i in g))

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
