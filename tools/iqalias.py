#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Retry saved detection snippets at the same-slope alias settings (offline version of the live alias retry).

    .venv/bin/python tools/iqalias.py iq/det_0021_*.npy [more.npy ...]
    .venv/bin/python tools/iqalias.py iq/                # every snippet in the folder

The detector cannot tell SF8/62.5k from SF10/125k or SF8/125k from SF10/250k (same chirp slope bw^2/2^sf).  A snippet is
only 2*bw wide, so the alias must have the same or a narrower bandwidth: the snippet is cropped in frequency to 2*bw2 and
decoded at SF2/bw2, with the carrier at the first guess, the first guess +/- bw2/2 (the detector's guess is only known
modulo half a bandwidth).  Prints one line per attempt that decodes anything; a snippet that already decodes with a good CRC at its own
settings is skipped.
"""
import contextlib
import functools
import glob
import io
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lora_decode  # noqa: E402

print = functools.partial(print, flush=True)       # show progress even when redirected to a file


def alias_settings(sf, bw):
    """Same-slope (sf2, bw2) pairs reachable from a 2*bw-wide snippet: bw2 <= bw, plus the original."""
    out = [(sf, int(bw))]
    for sf2, bw2 in lora_decode.alias_pairs(sf, bw):
        if bw2 <= bw:
            out.append((sf2, bw2))
    return out


def retarget(y, fs, off_hz, bw2):
    """Snippet -> baseband at 2*bw2 centred off_hz from the snippet centre (crop in frequency)."""
    return lora_decode.extract_channel(y, fs, 0.0, off_hz, 2 * bw2)


def try_one(path):
    meta = json.load(open(path[:-4] + ".json"))
    y = np.load(path).astype(np.complex64)
    fs, bw, sf, f0 = float(meta["fs"]), int(meta["bw"]), int(meta["sf"]), float(meta["f_est_hz"])
    print(f"{os.path.basename(path)}  first guess {f0/1e6:.5f} MHz  detected SF{sf}/{bw/1e3:g}k")
    hits = 0
    for n, (sf2, bw2) in enumerate(alias_settings(sf, bw)):
        for off in (0.0, -bw2 / 2, bw2 / 2):
            if abs(off) + bw2 / 2 > fs / 2:
                continue
            try:
                z = retarget(y, fs, off, bw2)
            except Exception:                              # noqa: BLE001
                continue
            tried = []
            algs = lora_decode.attempts({}) if n == 0 else lora_decode.ALIAS_ATTEMPTS   # as the live decoder does
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                best, _ = lora_decode._try(z, sf2, bw2, f0 + off, {}, algs, tried, None)
            if best:
                pk = best[0]
                pay = bytes(np.asarray(pk.payload_bytes, dtype=np.uint8))
                hits += 1
                print(f"  SF{sf2}/{bw2/1e3:g}k offset {off/1e3:+6.1f} kHz: CRC {'OK' if pk.crc_valid else 'bad'}, "
                      f"{len(pay)} bytes, head {pay[:12].hex()}")
                if n == 0 and pk.crc_valid:                # decodes at its own settings: no alias needed
                    print("  decodes at the detected settings, no alias needed")
                    return
    if not hits:
        print("  nothing decodes at the same-slope settings")


def main():
    if len(sys.argv) < 2:
        print(__doc__); return
    if not lora_decode.HAVE_SOFTLORA:
        print("softlora not importable: run with .venv/bin/python"); return
    files = []
    for a in sys.argv[1:]:
        files += sorted(glob.glob(os.path.join(a, "*.npy"))) if os.path.isdir(a) else [a]
    for p in files:
        try:
            try_one(p)
        except Exception as e:                             # noqa: BLE001
            print(f"{p}: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
