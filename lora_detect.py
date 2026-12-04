# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Blind LoRa detection inside one SDR slice.

A slice is a block of complex baseband at fs (2.5 MS/s from the spyserver link).
Steps, all in numpy/scipy:

1. channelize   one big FFT of the block, then one small IFFT per channel.
                Channels are `bw` wide, critically sampled (fs_channel == bw),
                spaced bw/2 so no signal falls between two channels.
2. dechirp      per (bw, SF): multiply each symbol-length window by the
                conjugate up-chirp and FFT. A LoRa preamble (identical up-chirps)
                becomes one tone, at the same bin in every window, whatever the
                window alignment.
3. run detect   >= min_run consecutive strong windows with the same bin = preamble.
4. refine       the 2.25 down-chirps after the sync word dechirp (with an
                up-chirp) to a second bin. Up bin = CFO - delay, down bin =
                CFO + delay, so their mean is the carrier offset to a fraction of
                a bin and the timing offset drops out.
"""
import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy.fft import fft, ifft

_CHIRPS = {}


def chirps(sf):
    """(up, down) reference chirps, same definition as softlora.chirp.generate_chirps."""
    if sf not in _CHIRPS:
        N = 1 << sf
        n = np.arange(N, dtype=np.float64)
        up = np.exp(1j * 2 * np.pi * (n**2 / (2 * N) - n / 2)).astype(np.complex64)
        _CHIRPS[sf] = (up, np.conj(up))
    return _CHIRPS[sf]


def parabolic(S, k):
    """Fractional peak offset in [-0.5, 0.5] from log-power at k-1, k, k+1 (cyclic)."""
    M = len(S)
    a = math.log(S[(k - 1) % M] + 1e-30)
    b = math.log(S[k] + 1e-30)
    c = math.log(S[(k + 1) % M] + 1e-30)
    d = a - 2 * b + c
    return 0.0 if d == 0 else max(-0.5, min(0.5, 0.5 * (a - c) / d))


def runs_of_true(row):
    """Yield (start, length) of maximal runs of True in a 1-D bool array."""
    idx = np.flatnonzero(row)
    if len(idx) == 0:
        return
    splits = np.flatnonzero(np.diff(idx) > 1) + 1
    for seg in np.split(idx, splits):
        yield int(seg[0]), len(seg)


class SliceDetector:
    def __init__(self, fs, usable_hz, bws, sfs, skip_hz=(), spacing=0.5,
                 thr_off=3.5, min_run=4, workers=2):
        """bws: iterable of Hz; sfs: {bw: [sf,...]}; skip_hz: [(lo_hz, hi_hz)] absolute."""
        self.fs, self.usable, self.bws = float(fs), float(usable_hz), list(bws)
        self.sfs = {bw: list(sfs[bw]) for bw in self.bws}
        self.skip, self.spacing = list(skip_hz), spacing
        self.thr_off, self.min_run = thr_off, min_run
        self.pool = ThreadPoolExecutor(max_workers=max(1, workers))
        qs = []
        for bw in self.bws:
            q = self.fs / bw
            if abs(q - round(q)) > 1e-9:
                raise ValueError(f"fs/bw must be an integer (fs={fs}, bw={bw})")
            qs.append(int(round(q)))
        self.N = int(np.lcm.reduce(qs)) * (1 << 16)      # hop N/2 keeps symbol grids aligned

    # ------------------------------------------------------------ channel plan
    def channel_offsets(self, bw, center_hz):
        """Channel center offsets (Hz, relative to the slice center) for one bandwidth."""
        step = bw * self.spacing
        n = int(math.floor((self.usable / 2 - bw / 2) / step))
        offs = np.arange(-n, n + 1) * step
        keep = []
        for o in offs:
            c = center_hz + o
            if any(lo <= c + bw / 2 and c - bw / 2 <= hi for lo, hi in self.skip):
                continue
            keep.append(o)
        return np.array(keep, dtype=np.float64)

    def channelize(self, Xs, bw, offs):
        """Xs: fftshifted block spectrum (length N). Returns (C, m) complex64 at fs=bw."""
        N = len(Xs)
        m = int(round(N * bw / self.fs))
        centers = N // 2 + np.rint(offs * N / self.fs).astype(np.int64)
        idx = centers[:, None] + np.arange(-m // 2, m // 2)[None, :]
        Y = Xs[idx]
        Y = np.fft.ifftshift(Y, axes=1)
        return (ifft(Y, axis=1) * (m / N)).astype(np.complex64)

    # ---------------------------------------------------------------- detection
    def _dechirp_one(self, chs, sf, bw, offs, center_hz):
        C, m = chs.shape
        M = 1 << sf
        n = m // M
        if n < self.min_run + 2:
            return []
        up, down = chirps(sf)
        W = chs[:, :n * M].reshape(C, n, M) * down
        S = np.abs(fft(W, axis=2, workers=1)) ** 2
        pk = S.argmax(axis=2)
        ratio = S.max(axis=2) / (S.mean(axis=2) + 1e-30)
        thr = math.log(M) + self.thr_off
        tol = 1 if sf <= 10 else 2
        strong = ratio > thr
        d = (pk[:, 1:] - pk[:, :-1] + M // 2) % M - M // 2
        same = strong[:, 1:] & strong[:, :-1] & (np.abs(d) <= tol)
        hits = []
        for c in np.flatnonzero(same.sum(axis=1) >= self.min_run - 1):
            for s0, L in runs_of_true(same[c]):
                nwin = L + 1
                if nwin < self.min_run:
                    continue
                i0, i1 = s0, s0 + nwin
                rel = (pk[c, i0:i1] - pk[c, i0] + M // 2) % M - M // 2
                b0 = (pk[c, i0] + int(np.median(rel))) % M
                mid = i0 + nwin // 2
                k = int(pk[c, mid])
                # (bw, sf) and (2 bw, sf + 2) share one chirp slope. A narrow packet seen through the
                # wide hypothesis dechirps to TWO equal tones M/2 bins apart (its two repeated
                # chirps inside the longer window); a genuine tone has no partner. Drop the alias.
                s1 = S[c, mid, k]
                s2 = max(S[c, mid, (k + M // 2 + j) % M] for j in (-1, 0, 1))
                if s2 > 0.5 * s1 and s2 / (S[c, mid].mean() + 1e-30) > 0.7 * thr:
                    continue
                frac = parabolic(S[c, mid], k)
                hit = dict(bw=bw, sf=sf, f_ch=center_hz + float(offs[c]), ch=int(c),
                           i0=int(i0), nwin=int(nwin), b_up=float(pk[c, mid] + frac),
                           ratio=float(ratio[c, i0:i1].mean()), thr=thr,
                           t_off_s=i0 * M / bw)
                self._refine(hit, chs[c], i1 - 1, n)
                hits.append(hit)
        return hits

    def _refine(self, hit, row, i_last, n):
        """Second tone from the SFD down-chirps -> carrier offset without timing bias."""
        sf, bw = hit["sf"], hit["bw"]
        M = 1 << sf
        up, _ = chirps(sf)
        best = None
        for j in range(i_last + 1, min(i_last + 10, n)):
            w = row[j * M:(j + 1) * M]
            if len(w) < M:
                break
            S = np.abs(fft(w * up)) ** 2
            k = int(S.argmax())
            r = float(S[k] / (S.mean() + 1e-30))
            if best is None or r > best[0]:
                best = (r, k + parabolic(S, k))
        if best and best[0] > hit["thr"]:
            s = (hit["b_up"] + best[1]) % M
            half = s / 2.0
            half = ((half + M / 4) % (M / 2)) - M / 4         # |CFO| < bw/4 assumed
            hit["cfo_hz"] = half * bw / M
            hit["b_down"] = best[1]
            hit["f_hz"] = hit["f_ch"] + hit["cfo_hz"]
            hit["f_src"] = "sfd"
        else:
            hit["cfo_hz"] = None
            hit["f_hz"] = hit["f_ch"]
            hit["f_src"] = "chan"

    @staticmethod
    def _dedupe(hits):
        """Same packet seen in neighbouring channels / SFs: keep the strongest."""
        hits = sorted(hits, key=lambda h: -h["ratio"] / (math.log(1 << h["sf"]) + 3.5))
        out = []
        for h in hits:
            T = (1 << h["sf"]) / h["bw"]
            dup = False
            for o in out:
                if abs(o["f_ch"] - h["f_ch"]) < max(o["bw"], h["bw"]) and \
                        abs(o["t_off_s"] - h["t_off_s"]) < 14 * max(T, (1 << o["sf"]) / o["bw"]):
                    dup = True
                    break
            if not dup:
                out.append(h)
        return sorted(out, key=lambda h: h["t_off_s"])

    def _upgrade_wide(self, hit, Xs, center_hz):
        """(bw, sf) and (2bw, sf+2) have the same chirp slope, so a wide packet also dechirps as
        the narrow one (weaker). Test the wide hypothesis directly, scanned or not; keep the
        stronger."""
        bw2, sf2 = hit["bw"] * 2, hit["sf"] + 2
        if sf2 > 12 or bw2 > 250000 or bw2 > self.fs / 4:
            return hit
        offs = np.array([hit["f_hz"] - center_hz])
        if abs(offs[0]) > self.fs / 2 - bw2:
            return hit
        chs = self.channelize(Xs, bw2, offs)
        cands = self._dechirp_one(chs, sf2, bw2, offs, center_hz)
        if not cands:
            return hit
        t0 = hit["t_off_s"]
        near = [c for c in cands if abs(c["t_off_s"] - t0) < 16 * (1 << sf2) / bw2]
        if not near:
            return hit
        best = max(near, key=lambda c: c["ratio"])
        return best if best["ratio"] > 1.3 * hit["ratio"] else hit

    def _resolve_alias(self, hit, Xs, center_hz):
        """The (up+down)/2 carrier estimate is only known modulo bw/2, and the chosen channel
        can be the wrong neighbour when the signal sits near a channel boundary. Re-channelize
        centred on f, f-bw/2, f+bw/2: the centring that captures the whole chirp wins."""
        bw, sf = hit["bw"], hit["sf"]
        M = 1 << sf
        _, down = chirps(sf)
        ks = [k for k in (-1, 0, 1)
              if abs(hit["f_hz"] - center_hz + k * bw / 2) < self.fs / 2 - bw]
        if len(ks) < 2:
            return
        offs = np.array([hit["f_hz"] - center_hz + k * bw / 2 for k in ks])
        chs = self.channelize(Xs, bw, offs)
        i0, nw = hit["i0"], hit["nwin"]
        seg = chs[:, i0 * M:(i0 + nw) * M]
        if seg.shape[1] < nw * M:
            return
        S = np.abs(fft(seg.reshape(len(ks), nw, M) * down, axis=2)) ** 2
        score = (S.max(axis=2) / (S.mean(axis=2) + 1e-30)).mean(axis=1)
        k = ks[int(score.argmax())]
        if k:
            hit["f_hz"] += k * bw / 2
            hit["cfo_hz"] += k * bw / 2
        hit["alias_k"] = k

    def process(self, block, center_hz):
        """block: complex64 of length self.N. Returns (psd_row_uint8, hits)."""
        N = self.N
        X = fft(block, workers=2)
        P = np.abs(X) ** 2
        Xs = np.fft.fftshift(X)
        nb = 512
        psd = np.fft.fftshift(P).reshape(nb, -1).mean(axis=1) / N**2
        db = 10 * np.log10(psd + 1e-20)
        row = np.clip((db + 110.0) * 3.0, 0, 255).astype(np.uint8)

        jobs = []
        for bw in self.bws:
            offs = self.channel_offsets(bw, center_hz)
            if len(offs) == 0:
                continue
            chs = self.channelize(Xs, bw, offs)
            for sf in self.sfs[bw]:
                jobs.append(self.pool.submit(self._dechirp_one, chs, sf, bw, offs, center_hz))
        hits = []
        for j in jobs:
            hits.extend(j.result())
        final = []
        for h in self._dedupe(hits):
            h = self._upgrade_wide(h, Xs, center_hz)
            if h["f_src"] == "sfd":
                self._resolve_alias(h, Xs, center_hz)
            final.append(h)
        return row, self._dedupe(final)
