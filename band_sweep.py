#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Blind band-sweep tuner: steps the SDR across any range (default plan 430-440 MHz).

No satellite knowledge is used here. The tuner just alternates between centers
so that every part of the band is watched part of the time. Identification
happens afterwards (identify.py).

    sched = SweepScheduler(centers_hz=(433.0e6, 437.2e6), dwell_s=25)
    ctl = SweepController(sched, set_freq=lambda hz: sdr.setFrequency(SOAPY_SDR_RX, 0, hz),
                          on_retune=handle_retune)
    ctl.tick()          # call about once a second from the reader thread

    def handle_retune(center_hz, t):
        # set FC for all following blocks, flush the raw IQ ring buffer, and drop
        # ~150 ms of samples while the tuner settles. Tag every block with its center.

Check how the centers cover the band:

    python3 band_sweep.py coverage --centers 433.0 437.2 --half-usable 2.7
"""
import argparse
import time

import numpy as np

# Frequencies you already skip (MHz): ISM block and the TETRA carrier.
SKIP_MHZ = [(433.050, 434.790), (438.4375, 438.4625)]


class SweepScheduler:
    """Round-robin over centers; dwell_s per center (a scalar or one value per center).

    Pick dwell_s longer than your longest packet (SF12 at BW 62.5 kHz is over a second of
    airtime, with a half-second preamble) and short enough that a pass sees several visits.
    Each retune costs a settle gap, so do not go much below 15 s.
    """

    def __init__(self, centers_hz=(433.0e6, 437.2e6), dwell_s=25.0, t0=None):
        self.centers = list(centers_hz)
        d = dwell_s if isinstance(dwell_s, (list, tuple)) else [dwell_s] * len(self.centers)
        self.dwell = list(d)
        self.cycle = sum(self.dwell)
        self.t0 = time.time() if t0 is None else t0
        self.idx = None

    def _index(self, now):
        x = (now - self.t0) % self.cycle
        for i, d in enumerate(self.dwell):
            if x < d:
                return i
            x -= d
        return len(self.dwell) - 1

    def step(self, now=None):
        now = time.time() if now is None else now
        i = self._index(now)
        changed = i != self.idx
        self.idx = i
        return self.centers[i], changed


class SweepController:
    def __init__(self, sched, set_freq, on_retune, clock=time.time):
        self.sched, self.set_freq, self.on_retune, self.clock = sched, set_freq, on_retune, clock

    def tick(self):
        now = self.clock()
        center, changed = self.sched.step(now)
        if changed:
            self.set_freq(center)
            self.on_retune(center, now)
        return center


def coverage(centers_mhz, half_usable_mhz, lo=430.0, hi=440.0, skip=SKIP_MHZ, step=0.01):
    f = np.arange(lo, hi + step / 2, step)
    n = np.zeros_like(f, dtype=int)
    for c in centers_mhz:
        n += (np.abs(f - c) <= half_usable_mhz)
    skipped = np.zeros_like(f, dtype=bool)
    for a, b in skip:
        skipped |= (f >= a) & (f <= b)
    segs, start = [], 0
    for i in range(1, len(f) + 1):
        if i == len(f) or (n[i], skipped[i]) != (n[start], skipped[start]):
            segs.append((f[start], f[i - 1], int(n[start]), bool(skipped[start])))
            start = i
    return segs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("coverage")
    c.add_argument("--centers", type=float, nargs="+", required=True, help="MHz")
    c.add_argument("--half-usable", type=float, default=2.7, help="MHz, half the flat passband")
    c.add_argument("--dwell", type=float, default=25.0)
    a = ap.parse_args()
    segs = coverage(a.centers, a.half_usable)
    print("segment (MHz)        windows  note")
    for lo, hi, n, sk in segs:
        note = "skip list" if sk else ("NOT COVERED" if n == 0 else ("overlap" if n > 1 else ""))
        print(f"  {lo:8.2f} - {hi:8.2f}   {n}        {note}")
    duty = 100.0 / len(a.centers)
    print(f"\nsingle-window duty cycle ~{duty:.0f}% (dwell {a.dwell:g} s per center); "
          f"overlap regions get more")


if __name__ == "__main__":
    main()
