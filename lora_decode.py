# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Decode one detected packet with softlora (https://pypi.org/project/softlora/, by LibreCube and
Hamza Hassan, MIT licence). All LoRa decoding here is done by that library; this module only cuts
out the channel and drives it.

The detector hands over a snippet of the slice IQ plus its SF/BW and a carrier estimate
(good to about one FFT bin). Here the snippet is cut down to the one channel at 2x oversampling,
centred on that estimate, and given to softlora's LoRaDecoder, which does its own 3-stage
synchronization (CFO/STO from the preamble), demodulation, Hamming/CRC decoding and, for weak
packets, Chase soft decoding.
"""
import math
import time

import numpy as np
from scipy.fft import fft, ifft

try:
    from softlora import LoRaDecoder
    from softlora.decoder import DecoderSettings
    HAVE_SOFTLORA = True
    SOFTLORA_ERR = ""
except Exception as e:                      # pragma: no cover
    HAVE_SOFTLORA = False
    SOFTLORA_ERR = f"{type(e).__name__}: {e}"


def payload_syms(length, sf, cr=4, crc=True, implicit=False, ldro=False):
    """Number of payload symbols (Semtech formula)."""
    de = 1 if ldro else 0
    num = 8 * length - 4 * sf + 28 + (16 if crc else 0) - (0 if implicit else 20)
    return 8 + max(math.ceil(num / (4 * (sf - 2 * de))) * (cr + 4), 0)


def window_symbols(sf, bw, max_len, implicit=False, preamble=8):
    ldro = (1 << sf) / bw > 0.016
    return preamble + 4.25 + payload_syms(max_len, sf, 4, True, implicit, ldro) + 4


def extract_channel(iq, fs, slice_center, f_hz, out_fs):
    """Spectral slice of `iq` (rate fs, centred slice_center) -> baseband at out_fs centred f_hz."""
    q = int(round(fs / out_fs))
    if q == 1:
        # no decimation (an RTL-SDR at 250 kS/s for a 125 kHz channel): the spectral window is the whole spectrum, so any
        # offset from the slice centre looked "outside the slice".  Mix the channel to baseband instead.  The channel itself
        # is out_fs / 2 wide, so it fits as long as its edges stay inside +-fs / 2.
        off = f_hz - slice_center
        if abs(off) + out_fs / 4.0 > fs / 2.0:
            raise ValueError("channel outside the slice")
        n = np.arange(len(iq), dtype=np.float64)
        return (iq * np.exp(-2j * np.pi * (off / fs) * n)).astype(np.complex64)
    L = len(iq) // q * q
    X = np.fft.fftshift(fft(iq[:L]))
    m = L // q
    c = L // 2 + int(round((f_hz - slice_center) * L / fs))
    if c - m // 2 < 0 or c + m // 2 > L:
        raise ValueError("channel outside the slice")
    y = ifft(np.fft.ifftshift(X[c - m // 2:c + m // 2])) * (m / L)
    return y.astype(np.complex64)


def attempts(opts):
    algs = [("xhonneux", 8, "hard"), ("gr-lora-sdr", 8, "hard"), ("gr-lora-sdr", 6, "hard"),
            ("xhonneux", 6, "hard")]
    if opts.get("chase", True):
        algs.append(("xhonneux", 8, "chase"))
    return algs


ALIAS_ATTEMPTS = [("xhonneux", 8, "hard"), ("gr-lora-sdr", 8, "hard")]


def alias_pairs(sf, bw):
    """(sf, bw) pairs with the same chirp slope as the detected one (bw^2 / 2^sf), nearest first."""
    out = []
    for k in (-2, 2, -4, 4):
        sf2, bw2 = sf + k, bw * (2.0 ** (k / 2))
        if 5 <= sf2 <= 12 and 31250 <= bw2 <= 500000:
            out.append((sf2, int(bw2)))
    return out


def try_ldro(y, sf, bw, f_est, tried, algorithm="xhonneux"):
    """Retry with low data rate optimisation forced on (Tianqi sends SF10/125k that way). Same return as _try."""
    try:
        import lora_ldro
        dec = lora_ldro.make_decoder(sf, bw, 2 * bw, f_est, algorithm)
        pkts = dec.decode_iq(y)
    except Exception as e:                      # noqa: BLE001
        tried.append(f"LDRO {algorithm}: {type(e).__name__}")
        return None
    ok = [p for p in pkts if getattr(p, "ok", False)]
    tried.append(f"LDRO {algorithm}: {len(ok)} pkt")
    best = None
    for p in ok:
        if best is None or (p.crc_valid and not best[0].crc_valid):
            best = (p, algorithm, 8, "hard", sf, bw)
    return best


def _try(y, sf, bw, f_est, opts, algs, tried, label):
    best = None
    for alg, pre, mode in algs:
        pfx = ("%s " % label) if label else ""
        try:
            settings = DecoderSettings(sync_algorithm=alg, decode_mode=mode)
            dec = LoRaDecoder(sf=sf, bw=bw, fs=2 * bw, fc=f_est, preamble_len=pre,
                              implicit_header=bool(opts.get("implicit")),
                              crc_enabled=True, code_rate=int(opts.get("code_rate", 1)),
                              payload_len=opts.get("payload_len"), settings=settings)
            pkts = dec.decode_iq(y)
        except Exception as e:
            tried.append(f"{pfx}{alg}/{pre}/{mode}: {type(e).__name__}")
            continue
        ok = [p for p in pkts if getattr(p, "ok", False)]
        tried.append(f"{pfx}{alg}/{pre}/{mode}: {len(ok)} pkt")
        for p in ok:
            if best is None or (p.crc_valid and not best[0].crc_valid):
                best = (p, alg, pre, mode, sf, bw)
        if best and best[0].crc_valid:
            break
    return best, ((best[4], best[5]) if best else None)


PPM_GRID = (-10, 10, -20, 20, -40, 40, -80, 80)


def retime(y, ppm):
    """Stretch the snippet's time axis by `ppm` parts per million (a transmitter whose symbol clock is a little off)."""
    if not ppm:
        return y
    from scipy.interpolate import CubicSpline
    n = np.arange(len(y))
    return CubicSpline(n, y)(np.clip(n * (1.0 + ppm * 1e-6), 0, n[-1])).astype(np.complex64)


DRIFT_GRID = (-50, 50, -100, 100, -150, 150, -200, 200)      # Hz per second: Doppler rate of a satellite near overhead


def deramp(y, rate, fs):
    """Remove a steady carrier drift of `rate` Hz/s from the snippet (multiply by exp(-j pi rate t^2))."""
    t = np.arange(len(y)) / fs
    return (y * np.exp(-1j * np.pi * rate * t * t)).astype(np.complex64)


def try_drift(y, sf, bw, f_est, fs, opts, tried):
    """The header decoded but the CRC failed and no clock correction helped: the carrier may drift during the frame
    (Doppler rate near the top of a pass).  Eight cheap retries, one sync algorithm.  Returns (best, rate) or (None, None)."""
    for rate in DRIFT_GRID:
        best, _ = _try(deramp(y, rate, fs), sf, bw, f_est, opts, [("xhonneux", 8, "hard")], [], None)
        if best is not None and best[0].crc_valid:
            tried.append(f"{rate:+d} Hz/s drift: CRC ok")
            return best, rate
    tried.append("drift grid: CRC still bad")
    return None, None


PPM_BUDGET_S = 6.0          # the clock grid gives up after this long on one frame (it took 46 s on a hopeless one)


def try_ppm(y, sf, bw, f_est, opts, tried, ldro=False, budget_s=None):
    """The header decoded but the CRC failed: retry with small clock corrections.  A frame counts only if the CRC is
    then valid.  Returns (best, ppm) or (None, None)."""
    t_end = time.time() + (PPM_BUDGET_S if budget_s is None else budget_s)
    for ppm in PPM_GRID:
        if time.time() > t_end:
            tried.append("clock grid: out of time")
            return None, None
        try:
            z = retime(y, ppm)
        except Exception:                                   # noqa: BLE001
            return None, None
        if ldro:
            best = None
            for alg in ("xhonneux", "gr-lora-sdr"):
                best = try_ldro(z, sf, bw, f_est, [], alg)
                if best is not None and best[0].crc_valid:
                    break
        else:
            best, _ = _try(z, sf, bw, f_est, opts, [("xhonneux", 8, "hard")], [], None)
        if best is not None and best[0].crc_valid:
            tried.append(f"{ppm:+d} ppm{', LDRO' if ldro else ''}: CRC ok")
            return best, ppm
    tried.append("clock grid%s: CRC still bad" % (" with LDRO" if ldro else ""))
    return None, None


def decode(iq, fs, slice_center, f_est, sf, bw, opts):
    """Returns a dict; never raises."""
    t0 = time.time()
    out = dict(decoded=False, crc_ok=None, tried=[])
    if not HAVE_SOFTLORA:
        out["error"] = "softlora not installed: " + SOFTLORA_ERR
        return out
    try:
        y = extract_channel(iq, fs, slice_center, f_est, 2 * bw)
    except Exception as e:
        out["error"] = f"channel extract: {e}"
        return out
    if opts.get("save_dir"):
        try:                                # keep the channel snippet for offline decoding experiments
            import json
            import os
            os.makedirs(opts["save_dir"], exist_ok=True)
            base = os.path.join(opts["save_dir"], "det_%s_SF%d_BW%d" % (opts.get("tag", "x"), sf, int(bw)))
            np.save(base + ".npy", y)
            with open(base + ".json", "w") as f:
                json.dump(dict(f_est_hz=f_est, sf=sf, bw=bw, fs=2 * bw, slice_center_hz=slice_center,
                               dtype="complex64", note="baseband centred on f_est, fs = 2*bw"), f)
        except Exception as e:              # noqa: BLE001
            out["save_error"] = str(e)
    best, used = _try(y, sf, bw, f_est, opts, attempts(opts), out["tried"], None)
    if used is None:
        used = (sf, bw)
    if (best is None or not best[0].crc_valid) and opts.get("alias", True):
        # chirp slope is bw^2/2^sf: SF8/62.5k = SF10/125k = SF6/31k, SF8/125k = SF10/250k ...
        # the detector cannot tell them apart, so retry the same-slope pairs
        for sf2, bw2 in alias_pairs(sf, bw):
            try:
                y2 = extract_channel(iq, fs, slice_center, f_est, 2 * bw2)
            except Exception:
                continue
            b2, u2 = _try(y2, sf2, bw2, f_est, opts, ALIAS_ATTEMPTS, out["tried"], "SF%d/%dk" % (sf2, bw2 // 1000))
            if b2 is not None and (best is None or (b2[0].crc_valid and not best[0].crc_valid)):
                best, used = b2, u2
            if best is not None and best[0].crc_valid:
                break
    # LDRO forced on: always tried from SF10 up; below that only when a header decoded (so noise is not retried)
    header_ok = best is not None and used == (sf, bw)
    if (best is None or not best[0].crc_valid) and (sf >= 10 or header_ok) and opts.get("ldro", True):
        for alg in ("xhonneux", "gr-lora-sdr"):
            b3 = try_ldro(y, sf, bw, f_est, out["tried"], alg)
            if b3 is not None and b3[0].crc_valid:
                best, used = b3, (sf, bw)
                out["ldro"] = True
                break
            if b3 is not None and best is None:
                best, used = b3, (sf, bw)
    if best is not None and not best[0].crc_valid and opts.get("ppm", True):
        # the header decoded; retry with the SF/BW that decoded it (an alias of the detected one is common)
        sf_u, bw_u = used
        try:
            yu = y if (sf_u, bw_u) == (sf, bw) else extract_channel(iq, fs, slice_center, f_est, 2 * bw_u)
        except Exception:                                           # noqa: BLE001
            yu = None
        b4, ppm = None, None                                        # drift first (cheap), then a clock a little off
        if yu is not None and opts.get("drift", True):
            b4, rate = try_drift(yu, sf_u, bw_u, f_est, 2.0 * bw_u, opts, out["tried"])
            if b4 is not None:
                out["drift_hz_s"] = rate
        if yu is not None and b4 is None:
            b4, ppm = try_ppm(yu, sf_u, bw_u, f_est, opts, out["tried"])
        if yu is not None and b4 is None and opts.get("ldro", True):
            b4, ppm = try_ppm(yu, sf_u, bw_u, f_est, opts, out["tried"], ldro=True)
            if b4 is not None:
                out["ldro"] = True
        if b4 is not None:
            best, out["ppm"] = b4, ppm
    bw = used[1]
    out["ms"] = int((time.time() - t0) * 1000)
    if best is None:
        return out
    p, alg, pre, mode, sf_u, bw_u = best
    out.update(sf=sf_u, bw=bw_u, decoded=True, crc_ok=bool(p.crc_valid), sync=alg, preamble=pre, mode=mode,
               payload_hex=bytes(np.asarray(p.payload_bytes, dtype=np.uint8)).hex(),
               payload_text=p.payload_text or "",
               snr=None if p.snr_est is None else float(p.snr_est))
    fo = p.freq_offset_hz
    if fo is not None and abs(fo) < bw / 2:
        out["f_hz"] = float(f_est + fo)
    return out
