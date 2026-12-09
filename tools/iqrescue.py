#!/usr/bin/env python3
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Try to rescue CRC-bad snippets: retry the decode with small timing and frequency corrections.

    .venv/bin/python tools/iqrescue.py iq/*SF10*.npy            # chosen snippets
    .venv/bin/python tools/iqrescue.py iq/ --mhz 400.2 400.32     # every snippet in a folder, by carrier
    .venv/bin/python tools/iqrescue.py iq/ --quick --out rescued.jsonl
    .venv/bin/python tools/iqrescue.py iq/ --mhz 436.3 436.4 --drift   # also try removing a steady Doppler rate

Long LoRa packets (SF10 and up) are sensitive to a transmitter whose crystal is a little off: its symbol clock drifts
against ours during the packet and the last symbols come out wrong (a CRC-bad frame whose first bytes look right, and
which fails even at good SNR).  This tool stretches the snippet in time by a small ppm grid, optionally shifts it by a
fraction of an FFT bin, and decodes again.  A candidate counts only when the CRC is valid.

At the end it lists the timing that worked for each rescued snippet (a transmitter has one clock error, so the values
should agree) and, with three or more rescued frames, the byte-by-byte consensus of their payloads.
"""
import argparse
import concurrent.futures
import contextlib
import functools
import glob
import io
import json
import os
import sys
import re
import time
from collections import Counter
from datetime import datetime, timezone

import numpy as np
from scipy.interpolate import CubicSpline

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lora_decode  # noqa: E402

print = functools.partial(print, flush=True)

ALGS = [("xhonneux", 8, "hard")]
ALGS_BOTH = ALGS + [("gr-lora-sdr", 8, "hard")]
PPM_QUICK = [0, 10, -10, 20, -20, 40, -40, 80, -80, 120, -120]
BINS = [0.0, 0.5, -0.5, 1.0, -1.0, 2.0, -2.0]


def retime(y, ppm):
    """Resample the snippet so its time axis is stretched by ppm parts per million."""
    if not ppm:
        return y
    n = np.arange(len(y))
    t = np.clip(n * (1.0 + ppm * 1e-6), 0, n[-1])
    return CubicSpline(n, y)(t).astype(np.complex64)


def shift(y, hz, fs):
    if not hz:
        return y
    return (y * np.exp(2j * np.pi * hz * np.arange(len(y)) / fs)).astype(np.complex64)


DRIFT_HZ_S = [0, 50, -50, 100, -100, 150, -150, 200, -200, 300, -300]


def deramp(y, rate, fs):
    """Remove a steady carrier drift of `rate` Hz per second (the Doppler rate of a satellite near overhead, up to about
    150 Hz/s at 436 MHz): multiply by exp(-j pi rate t^2).  The constant frequency offset it leaves is found by the decoder."""
    if not rate:
        return y
    t = np.arange(len(y)) / fs
    return (y * np.exp(-1j * np.pi * rate * t * t)).astype(np.complex64)


def decode_once(z, sf, bw, f0, algs, ldro=False):
    tried = []
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        if ldro:
            return lora_decode.try_ldro(z, sf, bw, f0, tried)
        best, _ = lora_decode._try(z, sf, bw, f0, {}, algs, tried, None)
    return best


def header_info(pk):
    """What the packet header says, and the CRC it carried against the CRC of the payload we decoded."""
    out = {}
    try:
        hi = getattr(pk, "header_info", None) or {}
        out = dict(len=hi.get("payload_len"), has_crc=hi.get("has_crc"), cr=hi.get("cr"), mode=hi.get("mode"))
        rx = getattr(pk, "crc_bytes", None)
        pay = np.asarray(pk.payload_bytes, dtype=np.uint8)
        if rx is not None and len(rx) == 2:
            from softlora.coding import calc_lora_crc16
            out["crc_rx"] = bytes(np.asarray(rx, dtype=np.uint8)).hex()
            out["crc_expected"] = bytes(np.asarray(calc_lora_crc16(pay), dtype=np.uint8)).hex()
    except Exception as e:                                 # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def file_time(path):
    """UTC of the detection from the snippet name det_0016_20261204T230134_SF10_BW125000 (whole seconds; +0.5 s)."""
    m = re.search(r"(\d{8})T(\d{6})", os.path.basename(path))
    if not m:
        return None
    t = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    return t.timestamp() + 0.5


def rescue(path, quick, algs, verbose=False, ldro=False, drift=False):
    meta = json.load(open(path[:-4] + ".json"))
    y = np.load(path).astype(np.complex64)
    fs, bw, sf, f0 = float(meta["fs"]), int(meta["bw"]), int(meta["sf"]), float(meta["f_est_hz"])
    binhz = bw / 2 ** sf
    plan = [(p, 0.0, 0.0) for p in PPM_QUICK]
    if not quick:
        plan += [(p, b * binhz, 0.0) for b in BINS[1:] for p in (0, 20, -20, 40, -40)]
    if drift:                                             # a steady Doppler rate, alone and with a small clock error
        plan += [(p, 0.0, d) for d in DRIFT_HZ_S[1:] for p in (0, 20, -20)]
    nbad, info = 0, None
    for ppm, off, dr in plan:
        z = shift(deramp(retime(y, ppm), dr, fs), off, fs)
        best = decode_once(z, sf, bw, f0, algs, ldro)
        if verbose:
            print(f"    {os.path.basename(path)} {ppm:+d} ppm {off:+.0f} Hz {dr:+.0f} Hz/s: {'CRC bad' if best else 'nothing'}")
        if best is None:
            continue
        pk = best[0]
        if info is None:
            info = header_info(pk)
        no_crc = False          # a header that claims "no CRC" is far more often a misread header than a real one
        if pk.crc_valid:
            fo = getattr(pk, "freq_offset_hz", None)
            f_hz = f0 + fo if fo is not None and abs(fo) < bw / 2 else f0
            return dict(file=os.path.basename(path), f_hz=f_hz, t=file_time(path), sf=sf, bw=bw, ppm=ppm, off_hz=off, drift_hz_s=dr,
                        snr=None if getattr(pk, "snr_est", None) is None else float(pk.snr_est), crc_ok=True,
                        state="decoded", note="LDRO on" if ldro else None,
                        payload_hex=bytes(np.asarray(pk.payload_bytes, dtype=np.uint8)).hex(),
                        alg="%s/%s" % (best[1], best[3]), no_crc=bool(no_crc and not pk.crc_valid), header=info)
        nbad += 1
    return dict(file=os.path.basename(path), f_hz=f0, sf=sf, bw=bw, ppm=None, tried=len(plan), crc_bad_candidates=nbad, header=info)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="snippet .npy files or folders of them")
    ap.add_argument("--mhz", type=float, nargs=2, metavar=("LO", "HI"), help="only snippets whose carrier is in this range")
    ap.add_argument("--quick", action="store_true", help="timing grid only (11 tries per snippet); default also tries fractions of a bin")
    ap.add_argument("--both", action="store_true", help="try a second sync algorithm too (twice as slow)")
    ap.add_argument("--jobs", type=int, default=3, help="snippets decoded in parallel (default 3)")
    ap.add_argument("--verbose", action="store_true", help="print every attempt")
    ap.add_argument("--chase", action="store_true", help="also try soft (chase) decoding: slower, finds weaker frames")
    ap.add_argument("--ldro", action="store_true", help="decode with low data rate optimisation forced on (Tianqi SF10/125k)")
    ap.add_argument("--drift", action="store_true", help="also try removing a steady Doppler rate (+-50 to +-300 Hz/s): a satellite near overhead drifts during the frame")
    ap.add_argument("--limit", type=int, help="only the first N snippets (a quick look)")
    ap.add_argument("--out", help="write the rescued frames to this .jsonl file")
    a = ap.parse_args()
    if not lora_decode.HAVE_SOFTLORA:
        sys.exit("softlora not importable: run with .venv/bin/python")
    algs = (ALGS_BOTH if a.both else ALGS) + ([("xhonneux", 8, "chase")] if a.chase else [])
    files = []
    for p in a.paths:
        files += sorted(glob.glob(os.path.join(p, "*.npy"))) if os.path.isdir(p) else [p]
    keep = []
    for p in files:
        try:
            f0 = float(json.load(open(p[:-4] + ".json"))["f_est_hz"])
        except Exception:                                  # noqa: BLE001
            continue
        if a.mhz and not (a.mhz[0] * 1e6 <= f0 <= a.mhz[1] * 1e6):
            continue
        keep.append(p)
    if a.limit:
        keep = keep[:a.limit]
    print(f"{len(keep)} snippets; {'timing grid only' if a.quick else 'timing grid + fractions of a bin'}"
          f"{' + chase' if a.chase else ''}")
    t0, got, ppms = time.time(), [], []
    with concurrent.futures.ProcessPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        futs = {ex.submit(rescue, p, a.quick, algs, a.verbose, a.ldro, a.drift): p for p in keep}
        for i, fu in enumerate(concurrent.futures.as_completed(futs), 1):
            r = fu.result()
            if r["ppm"] is None:
                h = r.get("header") or {}
                hs = (f"; header says {h.get('len')} bytes, CRC flag {h.get('has_crc')}, CR 4/{(h.get('cr') or 0) + 4}"
                      + (f", CRC sent {h['crc_rx']} / computed {h['crc_expected']}" if "crc_rx" in h else "")) if h else ""
                print(f"[{i}/{len(keep)}] {r['file']}: not rescued ({r['tried']} tries, {r['crc_bad_candidates']} decoded with bad CRC){hs}")
                continue
            got.append(r); ppms.append(r["ppm"])
            print(f"[{i}/{len(keep)}] {r['file']}: {'CRC OK'}{' (LDRO)' if a.ldro else ''} at {r['ppm']:+d} ppm, {r['off_hz']:+.0f} Hz, "
                  f"{len(r['payload_hex'])//2} bytes  {r['payload_hex'][:40]}"
                  + (f"  [drift {r['drift_hz_s']:+.0f} Hz/s]" if r.get("drift_hz_s") else ""))
    print(f"\nrescued {len(got)} of {len(keep)} in {time.time()-t0:.0f} s")
    if got:
        c = Counter(ppms)
        print("timing that worked (ppm: count):", ", ".join(f"{k:+d}: {v}" for k, v in sorted(c.items())))
    if len(got) >= 3:
        pays = [bytes.fromhex(g["payload_hex"]) for g in got]
        n = min(len(x) for x in pays)
        cons, agree = bytearray(), []
        for i in range(n):
            m, k = Counter(x[i] for x in pays).most_common(1)[0]
            cons.append(m); agree.append(k)
        print(f"consensus of {len(pays)} payloads, first {min(n, 64)} bytes (count agreeing in brackets where < all):")
        print("  " + cons[:64].hex())
        var = [f"{i}[{agree[i]}]" for i in range(min(n, 64)) if agree[i] < len(pays)]
        print("  varying bytes:", " ".join(var) if var else "none")
    if a.out and got:
        with open(a.out, "w") as f:
            for g in sorted(got, key=lambda g: g.get("t") or 0):
                rec = dict(g)
                if rec.get("t") is not None:           # identify.py reads "t" as epoch seconds or an ISO string
                    rec["iso"] = datetime.fromtimestamp(rec["t"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
                f.write(json.dumps(rec, default=lambda o: o.item() if hasattr(o, "item") else str(o)) + "\n")
        print("wrote", a.out)


if __name__ == "__main__":
    main()
