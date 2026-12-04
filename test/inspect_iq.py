#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Look inside saved snippets (scan.py --save-iq DIR): is there a real LoRa packet in there?

    python3 test/inspect_iq.py iq/det_*.npy

For every file it dechirps symbol by symbol at the best timing and prints the symbol values.
A real packet shows ~8 identical preamble symbols, 2 sync symbols, then data symbols that vary.
A repetitive or constant stream after the preamble is NOT a data packet, whatever the decoder says.
"""
import json
import sys

import numpy as np


def analyse(path):
    y = np.load(path)
    meta = json.load(open(path[:-4] + ".json"))
    sf, bw, fs = meta["sf"], meta["bw"], meta["fs"]
    M = 1 << sf
    n = int(round(M * fs / bw))
    k = n // M                                     # oversampling (2)
    t = np.arange(n) / fs
    T = M / bw
    up = np.exp(1j * 2 * np.pi * (-bw / 2 * t + bw / (2 * T) * t * t))
    ref = np.conj(up)

    def spec(seg):
        X = np.abs(np.fft.fft(seg * ref))
        return X.reshape(k, M).sum(axis=0) if k > 1 else X       # fold the oversampled spectrum

    best = None
    for off in range(0, n, max(1, n // 32)):
        nw = (len(y) - off) // n
        if nw < 6:
            continue
        S = np.array([spec(y[off + i * n: off + (i + 1) * n]) for i in range(nw)])
        score = S.max(axis=1).sum()
        if best is None or score > best[0]:
            best = (score, off, S)
    if best is None:
        print(path, ": too short")
        return
    _, off, S = best
    pk = S.argmax(axis=1)
    ratio = S.max(axis=1) / (S.mean(axis=1) + 1e-30)
    print(f"\n{path}\n  SF{sf} BW{int(bw)}  windows={len(pk)}  timing offset={off} samples")
    print("  symbol bins :", " ".join(f"{b}" for b in pk))
    print("  peak/mean   :", " ".join(f"{r:.0f}" for r in ratio))
    # longest run of (nearly) identical bins, and variety of the rest
    runs, cur, best_run = 1, 1, (1, 0)
    for i in range(1, len(pk)):
        d = min((pk[i] - pk[i - 1]) % M, (pk[i - 1] - pk[i]) % M)
        cur = cur + 1 if d <= 1 else 1
        if cur > best_run[0]:
            best_run = (cur, i - cur + 1)
    tail = pk[best_run[1] + best_run[0]:]
    uniq = len(set(tail.tolist()))
    print(f"  longest constant run: {best_run[0]} windows starting at #{best_run[1]};  "
          f"{uniq} distinct values in the {len(tail)} windows after it")
    if best_run[0] >= 14:
        print("  -> long constant run: a repeating chirp / sweep, not a data packet")
    elif len(tail) >= 8 and uniq <= max(2, len(tail) // 4):
        print("  -> after the preamble the symbols barely vary: not random payload data")
    else:
        print("  -> looks like preamble + varying data symbols")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        analyse(p)
