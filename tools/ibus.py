# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""When does a CSTP spacecraft draw a high current?  Lists every run of CRC-ok 68-byte telemetry frames whose Ibus is above a limit.

    python3 tools/ibus.py detections.jsonl                      # limit 500 mA, all channels
    python3 tools/ibus.py detections.jsonl --mhz 436.45 436.65  # only that channel range (2026-257 H sits near 436.55)
    python3 tools/ibus.py detections.jsonl --limit 800 --tz America/Chicago

A run is a group of high frames less than 30 minutes apart.  The spacecraft key is its weekly reboot slot
(receive time minus uptime, folded onto one week, to 10 minutes), so frames of one spacecraft share it.
"""
import argparse, json, os, sys, datetime as dt
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from classify import decode_cstp

WEEK = 7 * 86400


def slot(t, uptime_s):
    boot = t.timestamp() - uptime_s
    s = int(round((boot % WEEK) / 600.0)) * 600 % WEEK
    return (dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(seconds=s)).strftime("%a %H:%M")   # 1970-01-01 was a Thursday, so the weekday comes out right


def load(path, lo, hi):
    out = []
    for line in open(path):
        try:
            d = json.loads(line)
        except Exception:
            continue
        h = d.get('payload_hex') or ''
        if not d.get('crc_ok') or len(h) != 136:
            continue
        mhz = d['f_hz'] / 1e6
        if lo is not None and not lo <= mhz <= hi:
            continue
        c = decode_cstp(bytes.fromhex(h))
        if not c or c.get('layout_differs'):
            continue
        t = dt.datetime.fromisoformat(d['t'].replace('Z', '+00:00'))
        out.append((t, mhz, c))
    out.sort(key=lambda r: r[0])
    return out


def runs(rows, limit, gap=1800):
    hi = [r for r in rows if r[2]['ibus_ma'] >= limit]
    rs = []
    for r in hi:
        if rs and (r[0] - rs[-1][-1][0]).total_seconds() < gap:
            rs[-1].append(r)
        else:
            rs.append([r])
    return rs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('log')
    ap.add_argument('--limit', type=int, default=500, help='Ibus in mA that counts as high (default 500)')
    ap.add_argument('--mhz', nargs=2, type=float, metavar=('LO', 'HI'))
    ap.add_argument('--tz', default='America/Chicago')
    ap.add_argument('--hours', nargs=2, type=int, metavar=('FROM', 'TO'), help='also list, per day, every frame heard between these UTC hours (e.g. 15 18)')
    a = ap.parse_args(argv)
    tz = ZoneInfo(a.tz)
    lo, hi = a.mhz if a.mhz else (None, None)
    rows = load(a.log, lo, hi)
    rs = runs(rows, a.limit)
    print(f'{len(rows)} CRC-ok telemetry frames; {sum(len(r) for r in rs)} with Ibus >= {a.limit} mA in {len(rs)} run(s)\n')
    print('run (UTC)                    local        frames  Ibus mA (min-max)  Vbus mV (min)  reboot slot')
    for r in rs:
        ib = [x[2]['ibus_ma'] for x in r]
        vb = [x[2]['vbus_mv'] for x in r]
        print(f"{r[0][0]:%m-%d %H:%M}..{r[-1][0]:%H:%M}    {r[0][0].astimezone(tz):%a %H:%M}   {len(r):>4}   {min(ib):>5}-{max(ib):<5}     {min(vb):>6}        {slot(r[0][0], r[0][2]['uptime_s'])}")
    print('\nby UTC hour (runs): ' + '  '.join(f'{h:02d}:{n}' for h, n in sorted(Counter(r[0][0].hour for r in rs).items())))
    per = defaultdict(lambda: [0, 0, 0])
    for t, _, c in rows:
        p = per[t.date()]
        p[0] += 1
        if c['ibus_ma'] >= a.limit:
            p[1] += 1
        p[2] = max(p[2], c['ibus_ma'])
    print('\nper day:  date        frames  high  max Ibus mA')
    for day in sorted(per):
        f, h, m = per[day]
        print(f'          {day}  {f:>6}  {h:>4}  {m:>6}')

    if a.hours:
        h0, h1 = a.hours
        print(f'\nframes heard {h0:02d}:00-{h1:02d}:00 UTC, per day  (day, frames, first..last UTC, Ibus mA min-max, high?)')
        days = defaultdict(list)
        for t, _, c in rows:
            if h0 <= t.hour < h1:
                days[t.date()].append((t, c['ibus_ma']))
        for day in sorted(per):
            fr = days.get(day)
            if not fr:
                print(f'  {day}  none heard in this window')
                continue
            ib = [x[1] for x in fr]
            print(f"  {day}  {len(fr):>3}  {fr[0][0]:%H:%M}..{fr[-1][0]:%H:%M}  {min(ib):>5}-{max(ib):<5}  {'HIGH' if max(ib) >= a.limit else 'normal'}")


if __name__ == '__main__':
    main()
