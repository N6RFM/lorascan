# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Which CSTP telemetry beacon frames come from the same physical satellite?

The beacon carries no satellite number, but every frame has the uptime since the last boot.  Time received minus uptime (the
boot time) stays the same for one satellite, so frames are grouped by it.  The boot estimate wanders by a few tens of seconds,
so three tests are used together: boot time within `tol` seconds of the track's mean, a frame number that never goes backwards
in time, and a channel within `mhz_tol` MHz (a satellite stays on its channel; satellites rebooted together in one batch sit on
different channels).  Used by tools/boots.py and by the BOOT-TIME CHECK section of the Identify summary.
"""
from datetime import datetime, timezone

import classify


def group(fr, tol=90.0, mhz_tol=0.05):
    """Tracks of frames: [[(boot, frame tuple)]].  A frame is (t, mhz, uptime_s, resets, frame#, ...); extra items are carried."""
    tracks = []
    for item in sorted(fr, key=lambda x: x[:5]):
        t, mhz, up, rs, n = item[:5]
        boot = t - up
        best = None
        for tr in tracks:
            mean = sum(b for b, _ in tr) / len(tr)
            mmean = sum(f[1] for _, f in tr) / len(tr)
            if abs(boot - mean) <= tol and abs(mhz - mmean) <= mhz_tol and n >= tr[-1][1][4] and (best is None or abs(boot - mean) < best[0]):
                best = (abs(boot - mean), tr)
        if best:
            best[1].append((boot, item))
        else:
            tracks.append([(boot, item)])
    return tracks


def _epoch(x):
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


def frames_from_results(results):
    """[(t, mhz, uptime_s, resets, frame#, result index)] for every CSTP beacon frame in the groups an Identify run fitted."""
    out = []
    for i, r in enumerate(results):
        for f in r.get("frames") or []:
            try:
                pb = bytes.fromhex(f["hex"])
                if classify.family(pb) != "cstp-tlm":
                    continue
                d = classify.decode_cstp(pb)
                if d and d.get("uptime_s") is not None:
                    out.append((_epoch(f["t"]), r["fmid"] / 1e6, int(d["uptime_s"]), int(d.get("resets", 0)), int(d.get("frame", 0)), i))
            except (KeyError, ValueError, TypeError):
                continue
    return out


def stamp(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%M")
