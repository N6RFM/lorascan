# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""List every CRC-ok 130-byte frame with one first byte: when it was heard, on which pass, how long after the Friday 23:40 UTC reboot window, and per-day counts of 48 to 4d.

    python3 tools/byteframes.py detections.jsonl 49
"""
import json, sys, datetime as dt
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo
log, byte = sys.argv[1], sys.argv[2].lower()
ctx = ['48', '49', '4a', '4b', '4c', '4d']
tz = ZoneInfo('America/Chicago')
rows, perday = [], defaultdict(Counter)
for line in open(log):
    try: d = json.loads(line)
    except Exception: continue
    h = d.get('payload_hex') or ''
    if not d.get('crc_ok') or len(h) != 260 or h[:2] not in ctx: continue
    t = dt.datetime.fromisoformat(d['t'].replace('Z', '+00:00'))
    perday[t.date()][h[:2]] += 1
    if h[:2] == byte: rows.append((t, d['f_hz'] / 1e6, d.get('snr'), h[2:4]))
rows.sort()
print(f'{len(rows)} CRC-ok frames with first byte {byte}\n')
print('UTC time            Texas time          day  MHz      SNR   seq  h since Fri 23:40 UTC')
for t, f, s, q in rows:
    fri = t.replace(hour=23, minute=40, second=0, microsecond=0) - dt.timedelta(days=(t.weekday() - 4) % 7)
    if fri > t: fri -= dt.timedelta(days=7)
    print(f"{t:%Y-%m-%d %H:%M:%S}  {t.astimezone(tz):%m-%d %H:%M:%S %Z}  {t:%a}  {f:.4f}  {s if s is None else round(s, 1):>5}  {q}   {(t - fri).total_seconds() / 3600:6.1f}")
print('\npasses (gap over 20 min starts a new pass)')
ps = []
for r in rows:
    if ps and (r[0] - ps[-1][-1][0]).total_seconds() < 1200: ps[-1].append(r)
    else: ps.append([r])
for p in ps:
    print(f"  {p[0][0]:%m-%d %H:%M}..{p[-1][0]:%H:%M} UTC  {p[0][0].astimezone(tz):%a %H:%M} local  {len(p)} frames  {min(x[1] for x in p):.3f}-{max(x[1] for x in p):.3f} MHz")
print('\nby UTC hour:  ' + '  '.join(f'{h:02d}:{n}' for h, n in sorted(Counter(r[0].hour for r in rows).items())))
print('by weekday:   ' + '  '.join(f'{k}:{n}' for k, n in sorted(Counter(r[0].strftime('%a') for r in rows).items())))
print('\nCRC-ok 130-byte frames per day (first byte)')
print('date        ' + '  '.join(ctx))
for day in sorted(perday):
    print(f'{day} ' + '  '.join(f'{perday[day][c]:>2}' for c in ctx))
