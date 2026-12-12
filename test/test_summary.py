# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""The report's SUMMARY: unnamed 130-byte transmitters, CSTP beacon spacecraft told apart by boot time, dates on multi-day logs."""
import os
os.environ.setdefault("LORASCAN_LAUNCHES", os.path.join(os.path.dirname(os.path.abspath(__file__)), "launches-test.json"))   # a fixed list, not your own
os.environ.setdefault("LORASCAN_KNOWN", os.path.join(os.path.dirname(os.path.abspath(__file__)), "known-sats-test.json"))
import struct
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import classify  # noqa: E402
import summary  # noqa: E402


def utc(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def iso(sec):
    return datetime.fromtimestamp(sec, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def frame130(b0, seq, tag):
    p = bytearray(130)
    p[0], p[1], p[2] = b0, seq, 0x82
    p[3:8] = bytes.fromhex("0cffff0000")
    p[13:16] = tag.encode()
    return bytes(p)


def beacon(unix, frame, uptime, total=None):
    p = bytearray(68)
    p[:5] = classify.CSTP_HEADER
    struct.pack_into("<I", p, 6, int(unix))
    struct.pack_into("<H", p, 10, frame)
    p[12] = 2
    struct.pack_into("<I", p, 20, int(uptime if total is None else total))
    struct.pack_into("<I", p, 24, int(uptime))
    struct.pack_into("<H", p, 28, 8300)
    struct.pack_into("<H", p, 30, 150)
    p[43] = 15
    struct.pack_into("<H", p, 61, 8300)
    struct.pack_into("<H", p, 65, 4100)
    p[67] = 99
    return bytes(p)


def row(sec, mhz, payload, ok=True):
    return dict(t=iso(sec), f_hz=mhz * 1e6, sf=8, bw=62500, snr=-8.0, crc_ok=ok, state="decoded" if ok else "crc_bad",
                payload_hex=payload.hex() if payload else None, ratio=9.0)


rows = []
# two transmitters of the 130-byte family, on two days
for i in range(3):
    rows.append(row(utc("2026-12-08 04:00:00") + 60 * i, 436.35, frame130(0x4D, i, "Q50")))
for i in range(2):
    rows.append(row(utc("2026-12-09 14:30:00") + 60 * i, 435.41, frame130(0x4A, i, "Q50")))
# three beacon spacecraft: A and B booted 5 minutes apart on Dec 6 (A clock right, B three hours behind), C on Dec 4 (clock never set)
bootA, bootB, bootC = utc("2026-12-06 20:50:00"), utc("2026-12-06 20:55:00"), utc("2026-12-04 23:35:00")
for i in range(3):
    t = utc("2026-12-09 22:14:10") + 51 * i
    rows.append(row(t, 436.34 - 0.002 * i, beacon(t - 2, 1487 + i, t - bootA)))
for i in range(2):
    t = utc("2026-12-09 22:15:30") + 51 * i
    rows.append(row(t, 435.90, beacon(t - 10800, 1268 + i, t - bootB)))
for i in range(2):
    t = utc("2026-12-08 17:19:00") + 50 * i
    rows.append(row(t, 436.55, beacon(1706059200 + 50 * i, 976 + i, t - bootC)))
rows.append(row(utc("2026-12-09 01:00:00"), 436.0, None, ok=False))
rows.sort(key=lambda r: r["t"])

tr = summary.beacon_tracks(rows)
assert len(tr) == 3, [t["fr"] for t in tr]
assert [t["fr"] for t in tr] == [(976, 977), (1487, 1489), (1268, 1269)], [t["fr"] for t in tr]
sats0 = summary.join_weekly(tr)
assert len(sats0) == 3 and summary.boot_groups(sats0) == [[2, 3]], summary.boot_groups(sats0)
assert summary.clock_text(tr[1]["off"], tr[1]["reads"]).startswith("clock right")
assert summary.clock_text(tr[2]["off"], tr[2]["reads"]) == "clock 3 h behind UTC"
assert summary.clock_text(tr[0]["off"], tr[0]["reads"]).startswith("clock not set (reads 2024")

f = summary.family130([r for r in rows if r["crc_ok"]])
assert sorted(f) == [(0x4A, "Q50"), (0x4D, "Q50")] and len(f[(0x4D, "Q50")]) == 3

rep = classify.build_report(rows)
for need in ("SUMMARY", "NO CONFIRMED NAME, A", "NO CONFIRMED NAME, B", "NO CONFIRMED NAME, C", "first booted within 15 minutes of each other: #2, #3",
             "4d  Q50", "4a  Q50", "3 spacecraft, told apart by boot time", "] 12-09 22:14"):
    assert need in rep, need
assert rep.index("SUMMARY") < rep.index("CLUSTERS")
# a log of one day prints no dates in front of the times
one = [r for r in rows if r["t"][:10] == "2026-12-09"]
assert not summary.multi_day(one)
assert "] 12-09 22:14" not in classify.build_report(one).split("CRC-OK FRAMES")[1]
# frame numbers going backwards at one boot time are flagged, and a lone beacon frame is listed, not dropped
t0 = utc("2026-12-10 02:00:00")
extra = [row(t0 + 60 * i, 435.42, beacon(t0 + 60 * i - 2, n, t0 + 60 * i - utc("2026-12-06 21:00:00"))) for i, n in enumerate((1902, 1903, 1732))]
extra.append(row(t0 + 9000, 436.9, beacon(t0 + 9000 - 2, 77, t0 + 9000 - utc("2026-11-30 01:00:00"))))
sg = []
trk = summary.beacon_tracks(extra, sg)
assert len(trk) == 1 and trk[0]["back"] and trk[0]["n"] == 3 and len(sg) == 1 and sg[0]["fr"] == 77, (trk, sg)
ex = classify.build_report(extra)
assert "!" in ex and "goes backwards" in ex and "seen only once, so not placed (1): #77" in ex, ex
# a satellite that reboots a week later is one satellite; two that overlap in time are two; launch comes from the power-on time
wk = 7 * 86400
on257 = utc("2026-11-14 02:13:40")
on313 = utc("2025-12-28 16:05:00")
wlog = []
for k, (b, on, mhz) in enumerate(((utc("2026-11-29 20:41:00"), on257, 436.72), (utc("2026-12-06 20:42:00"), on257, 436.72),
                                  (utc("2026-12-06 21:07:00"), on313, 435.41))):
    for i in range(2):
        tt = b + 4 * 86400 + 60 * i
        wlog.append(row(tt, mhz, beacon(tt - 1, 1000 + 100 * k + i, tt - b, tt - on)))
wsats = summary.join_weekly(summary.beacon_tracks(wlog))
assert len(wsats) == 2 and len(wsats[0]["tracks"]) == 2 and len(wsats[1]["tracks"]) == 1, [len(s["tracks"]) for s in wsats]
assert summary.launch_label(wsats[0]["on"]) == "2026-257" and summary.launch_label(wsats[1]["on"]) == "2025-313"
assert summary.launch_label(utc("2026-01-01 00:00:00")) == ""
wrep = classify.build_report(wlog)
assert "2 spacecraft" in wrep and "2026-257" in wrep and "2025-313" in wrep, wrep[:1500]
# an empty log still gives a report
assert "LORASCAN REPORT" in classify.build_report([])
print(rep[:3500])
print("OK")
