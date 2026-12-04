#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Pass-driven retune scheduler for a single-SDR (Airspy Mini) LoRa scanner.

The SDR parks on a default center (436.0 MHz). When a watched object that lies
outside the usable window is above the horizon, the scheduler asks for a retune
that covers it, and returns to the default afterwards.

Library use (inside the scanner's reader loop):

    sched = Scheduler(passes, default_hz=436e6, half_usable_hz=2.7e6)
    ctl = RetuneController(sched, set_freq=lambda hz: sdr.setFrequency(SOAPY_SDR_RX, 0, hz),
                           on_retune=handle_retune)
    # once a second, from the reader thread:
    ctl.tick()

    def handle_retune(new_center_hz, t_utc):
        # 1. set the scanner's FC to new_center_hz for all blocks after this point
        # 2. flush the raw IQ ring buffer (it holds samples from the old center)
        # 3. drop ~settle_s of samples while the tuner settles
        ...

CLI use (see what the schedule would look like):

    python3 retune_scheduler.py plan --config scan.json --elements elements.json --hours 24
"""
import argparse
import csv
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from skyfield.api import EarthSatellite, load, wgs84
from sgp4 import omm
from sgp4.api import Satrec


# ----------------------------------------------------------------- data model
@dataclass
class Target:
    name: str
    norad: int
    hz: float            # nominal downlink frequency
    priority: float      # higher wins when two passes overlap and cannot share a window
    sat: EarthSatellite


@dataclass
class Pass:
    target: Target
    rise: datetime       # UTC, aware
    set: datetime


# ------------------------------------------------------------ orbital elements
def load_elements(path, ts):
    """Return {norad: EarthSatellite}. Accepts 3-line TLE text, Celestrak OMM CSV, or OMM JSON.

    Catalog numbers above 99999 (e.g. 101391) do not fit the TLE format, so use the
    OMM formats (Celestrak: gp.php?GROUP=...&FORMAT=json or csv) for those objects.
    """
    sats = {}
    low = path.lower()
    if low.endswith(".json"):
        with open(path) as f:
            rows = json.load(f)
        if isinstance(rows, dict):
            rows = [rows]
        for fields in rows:
            sat = Satrec()
            omm.initialize(sat, fields)
            sats[int(fields["NORAD_CAT_ID"])] = EarthSatellite.from_satrec(sat, ts)
            sats[int(fields["NORAD_CAT_ID"])].name = fields.get("OBJECT_NAME", "")
    elif low.endswith(".csv"):
        with open(path, newline="") as f:
            for fields in omm.parse_csv(f):
                sat = Satrec()
                omm.initialize(sat, fields)
                es = EarthSatellite.from_satrec(sat, ts)
                es.name = fields.get("OBJECT_NAME", "")
                sats[int(fields["NORAD_CAT_ID"])] = es
    else:  # 3-line TLE text
        with open(path) as f:
            lines = [ln.rstrip() for ln in f if ln.strip()]
        i = 0
        while i + 2 < len(lines):
            name, l1, l2 = lines[i], lines[i + 1], lines[i + 2]
            if l1.startswith("1 ") and l2.startswith("2 "):
                es = EarthSatellite(l1, l2, name.strip(), ts)
                sats[int(l1[2:7])] = es
                i += 3
            else:
                i += 1
    return sats


def build_targets(cfg, elements):
    targets, missing = [], []
    for t in cfg["targets"]:
        sat = elements.get(int(t["norad"]))
        if sat is None:
            missing.append(t.get("name", t["norad"]))
            continue
        targets.append(Target(t.get("name", str(t["norad"])), int(t["norad"]),
                              float(t["hz"]), float(t.get("priority", 1.0)), sat))
    return targets, missing


# ------------------------------------------------------------------ pass list
def compute_passes(targets, observer, ts, t0, hours, min_el_deg=5.0):
    t_end = t0 + timedelta(hours=hours)
    s, e = ts.from_datetime(t0), ts.from_datetime(t_end)
    out = []
    for tg in targets:
        times, events = tg.sat.find_events(observer, s, e, altitude_degrees=min_el_deg)
        rise = None
        for t, ev in zip(times, events):
            if ev == 0:
                rise = t.utc_datetime()
            elif ev == 1 and rise is None:
                rise = t0                       # already in progress at t0
            elif ev == 2:
                if rise is None:
                    rise = t0
                out.append(Pass(tg, rise, t.utc_datetime()))
                rise = None
        if rise is not None:                    # still up at the end of the window
            out.append(Pass(tg, rise, t_end))
    out.sort(key=lambda p: p.rise)
    return out


# ------------------------------------------------------------------ scheduler
class Scheduler:
    """Decides the SDR center frequency for a given time.

    half_usable_hz : half of the flat part of the passband (about 2.7e6 for the Mini at 6 MS/s;
                     measure it with your flat-passband test).
    margin_hz      : keep targets this far inside the usable edge (covers Doppler and TCXO error).
    lo_offset_hz   : when retuning for an out-of-band target, park the center this far from it,
                     toward default_hz, so the DC spike is not on top of the signal.
    lead_s/tail_s  : start retuning before rise and stay after set.
    min_dwell_s    : never retune more often than this (tuner settling, USB hiccups).
    """

    def __init__(self, passes, default_hz=436e6, half_usable_hz=2.7e6, margin_hz=100e3,
                 lo_offset_hz=1.0e6, lead_s=30, tail_s=15, min_dwell_s=45):
        self.passes = passes
        self.default_hz = default_hz
        self.half = half_usable_hz
        self.margin = margin_hz
        self.lo_offset = lo_offset_hz
        self.lead = timedelta(seconds=lead_s)
        self.tail = timedelta(seconds=tail_s)
        self.min_dwell = timedelta(seconds=min_dwell_s)
        self.current = default_hz
        self.last_change = datetime.min.replace(tzinfo=timezone.utc)

    def covers(self, center, hz):
        return abs(hz - center) <= self.half - self.margin

    def active(self, now):
        return [p for p in self.passes if p.rise - self.lead <= now <= p.set + self.tail]

    def _candidates(self, act):
        cands = [self.default_hz]
        for p in act:
            hz = p.target.hz
            if not self.covers(self.default_hz, hz):
                toward = 1.0 if self.default_hz > hz else -1.0
                cands.append(hz + toward * self.lo_offset)
        return cands

    def _score(self, center, act, now):
        cov = [p for p in act if self.covers(center, p.target.hz)]
        prio = sum(p.target.priority for p in cov)
        remaining = sum(max(0.0, (p.set - now).total_seconds()) for p in cov)
        return (prio, remaining)

    def choose(self, now):
        """Pure decision for `now` (no dwell logic)."""
        act = self.active(now)
        if not act:
            return self.default_hz
        best = self.default_hz
        best_score = self._score(best, act, now)
        for c in self._candidates(act):
            sc = self._score(c, act, now)
            if sc > best_score:
                best, best_score = c, sc
        return best

    def step(self, now):
        """Stateful decision with dwell hysteresis. Returns (center_hz, changed)."""
        want = self.choose(now)
        if want != self.current and now - self.last_change >= self.min_dwell:
            self.current, self.last_change = want, now
            return self.current, True
        return self.current, False


class RetuneController:
    """Glue between the scheduler and the SDR. Call tick() about once a second."""

    def __init__(self, sched, set_freq, on_retune, clock=None):
        self.sched, self.set_freq, self.on_retune = sched, set_freq, on_retune
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def tick(self):
        now = self.clock()
        center, changed = self.sched.step(now)
        if changed:
            self.set_freq(center)
            self.on_retune(center, now)
        return center


# ------------------------------------------------------------------------ CLI
def timeline(sched, t0, hours, step_s=5):
    """Return [(time, center_hz, [names covered])] at each change of center."""
    out, t, end = [], t0, t0 + timedelta(hours=hours)
    last = None
    while t <= end:
        c, changed = sched.step(t)
        if last is None or changed:
            names = [p.target.name for p in sched.active(t)]
            out.append((t, c, names))
            last = c
        t += timedelta(seconds=step_s)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan", help="print passes and the retune timeline")
    pl.add_argument("--config", required=True)
    pl.add_argument("--elements", required=True, help="3-line TLE text, or OMM .json/.csv")
    pl.add_argument("--hours", type=float, default=24)
    pl.add_argument("--min-el", type=float, default=5.0)
    pl.add_argument("--start", help="UTC ISO time (default: now)")
    a = ap.parse_args(argv)

    with open(a.config) as f:
        cfg = json.load(f)
    ts = load.timescale()
    elements = load_elements(a.elements, ts)
    targets, missing = build_targets(cfg, elements)
    if missing:
        print("warning: no orbital elements for:", ", ".join(map(str, missing)), file=sys.stderr)
    obs = wgs84.latlon(cfg["observer"]["lat"], cfg["observer"]["lon"], cfg["observer"].get("alt_m", 0))
    t0 = (datetime.fromisoformat(a.start).replace(tzinfo=timezone.utc) if a.start
          else datetime.now(timezone.utc))
    passes = compute_passes(targets, obs, ts, t0, a.hours, a.min_el)

    sc = cfg.get("scheduler", {})
    sched = Scheduler(passes, default_hz=cfg.get("default_center_hz", 436e6),
                      half_usable_hz=cfg.get("half_usable_hz", 2.7e6), **sc)

    print(f"{len(passes)} passes in the next {a.hours:g} h")
    for p in passes:
        print(f"  {p.target.name:<16} {p.target.hz/1e6:9.4f} MHz  "
              f"{p.rise:%m-%d %H:%M:%S} -> {p.set:%H:%M:%S} UTC")
    tl = timeline(sched, t0, a.hours)
    print(f"\nretune timeline ({len(tl)-1} retunes):")
    for t, c, names in tl:
        print(f"  {t:%m-%d %H:%M:%S} UTC  center {c/1e6:9.4f} MHz   up: {', '.join(names) or '-'}")


if __name__ == "__main__":
    main()
