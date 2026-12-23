# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Simulated IQ source (and a fake spyserver around it) for trying the UI without hardware.

SimSource has the same interface as SpyServerSource. It holds a few LoRa transmitters at
absolute frequencies with Doppler drift, plus a CW carrier standing in for TETRA, and
renders whichever ones fall inside the currently tuned 2.5 MHz slice.
"""
import select
import socket
import struct
import threading
import time
from dataclasses import dataclass

import numpy as np
from scipy.signal import resample_poly

import spyserver as ss
from lora_tx import modulate


@dataclass
class SimTx:
    name: str
    freq: float
    sf: int
    bw: float
    period: float
    phase: float
    snr_db: float
    doppler: float = 0.0          # Hz/s, linear drift
    payload_len: int = 16
    cr: int = 1


def default_txs():
    return [
        SimTx("SIM-A", 436.0972e6, 8, 125000, 9.0, 1.0, -3, -120.0),
        SimTx("SIM-B", 435.8400e6, 8, 62500, 7.0, 2.5, -4, +60.0),
        SimTx("SIM-C", 436.3503e6, 9, 62500, 11.0, 4.0, -7, -80.0),
        SimTx("SIM-D", 430.9104e6, 8, 62500, 13.0, 5.5, -5, +40.0),
        SimTx("SIM-E", 436.5500e6, 10, 62500, 17.0, 3.0, -9, -30.0),
        SimTx("SIM-F", 439.2000e6, 8, 125000, 15.0, 6.5, -4, +90.0),
    ]


class SimSource:
    def __init__(self, fs=2.5e6, center=435e6, txs=None, seed=7, realtime=True, chunk=32768,
                 carriers=((438.45e6, 14.0), (435.20e6, 7.0), (437.10e6, 4.0), (431.60e6, 5.0), (439.60e6, 6.0))):
        self.fs, self.center = float(fs), float(center)
        self.txs = txs if txs is not None else default_txs()
        self.rng = np.random.default_rng(seed)
        self.realtime, self.chunk, self.carriers = realtime, int(chunk), carriers
        self.idx = 0
        self._cache = {}
        self.sent_log = []            # (sim_time_s, name, k) for tests

    # ---------------------------------------------------------------- interface
    def describe(self):
        return f"SIMULATOR  {self.fs/1e6:g} MS/s  {len(self.txs)} synthetic transmitters"

    def start(self, center_hz):
        self.center = float(center_hz)
        return self.fs

    def retune(self, center_hz):
        self.center = float(center_hz)

    def close(self):
        pass

    # ------------------------------------------------------------------ waveform
    def _wave(self, ti, tx, k):
        key = (ti, k)
        w = self._cache.get(key)
        if w is None:
            payload = f"{tx.name}-{k:05d}".encode().ljust(tx.payload_len)[:tx.payload_len]
            base = modulate(payload, tx.sf, cr=tx.cr, rng=self.rng)
            q = int(round(self.fs / tx.bw))
            amp = np.sqrt(10 ** (tx.snr_db / 10) * tx.bw / self.fs)
            w = (amp * resample_poly(base, q, 1)).astype(np.complex64)
            if len(self._cache) > 64:
                self._cache.pop(next(iter(self._cache)))
            self._cache[key] = w
        return w

    def _render(self, x, idx, center):
        n = len(x)
        t = (idx + np.arange(n)) / self.fs
        for f, amp in self.carriers:
            if abs(f - center) < 0.48 * self.fs:
                x += (amp * np.exp(2j * np.pi * (f - center) * t)).astype(np.complex64)
        for ti, tx in enumerate(self.txs):
            if abs(tx.freq - center) > 0.46 * self.fs:
                continue
            Ps = tx.period * self.fs
            L = int(self._wave(ti, tx, 0).shape[0])
            k0 = int(np.floor((idx - L - tx.phase * self.fs) / Ps))
            k1 = int(np.floor((idx + n - tx.phase * self.fs) / Ps))
            for k in range(max(0, k0), k1 + 1):
                s = int(tx.phase * self.fs + k * Ps)
                a, b = max(s, idx), min(s + L, idx + n)
                if b <= a:
                    continue
                w = self._wave(ti, tx, k)[a - s:b - s]
                tau = (np.arange(a, b) - s) / self.fs
                ph = 2 * np.pi * ((tx.freq - center) * tau + 0.5 * tx.doppler * tau ** 2)
                x[a - idx:b - idx] += (w * np.exp(1j * ph)).astype(np.complex64)
                if a == s:
                    self.sent_log.append((s / self.fs, tx.name, k))

    def release(self):
        pass

    def blocks(self):
        t0 = time.time() - self.idx / self.fs       # a restart after a hold carries on from where the stream was
        self.t_wall0 = t0
        while True:
            n = self.chunk
            x = (self.rng.standard_normal(n, dtype=np.float32)
                 + 1j * self.rng.standard_normal(n, dtype=np.float32)).astype(np.complex64)
            x *= np.float32(1 / np.sqrt(2))
            self._render(x, self.idx, self.center)
            self.idx += n
            if self.realtime:
                wait = t0 + self.idx / self.fs - time.time()
                if wait > 0:
                    time.sleep(wait)
            yield x


# ------------------------------------------------------------------ fake spyserver
class FakeSpyServer(threading.Thread):
    """Speaks enough of the spyserver protocol to exercise SpyServerSource over TCP."""

    def __init__(self, host="127.0.0.1", port=5555, max_rate=10_000_000, scale=2000.0, **simkw):
        super().__init__(daemon=True)
        self.host, self.port, self.max_rate, self.scale = host, port, max_rate, scale
        self.simkw = simkw
        self.srv = socket.socket()
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind((host, port))
        self.srv.listen(1)
        self.settings = {}
        self.retunes = []
        self.min_decim = 2                          # MinimumIQDecimation the server reports (0 = a full-rate stream is allowed)
        self.stuck_device = None                    # test: the hardware stays here whatever the client asks (another program's tune)

    def _send(self, conn, mtype, body, seq):
        conn.sendall(struct.pack("<IIIII", ss.PROTOCOL_VERSION, mtype, 0, seq, len(body)) + body)

    def run(self):
        conn, _ = self.srv.accept()
        sim = None
        seq = 0
        stream = False
        gen = None
        rx = b""
        while True:
            try:
                if select.select([conn], [], [], 0 if stream else 0.05)[0]:
                    data = conn.recv(65536)
                    if not data:
                        return
                    rx += data
            except OSError:
                return
            while len(rx) >= 8:
                cmd, ln = struct.unpack("<II", rx[:8])
                if len(rx) < 8 + ln:
                    break
                body, rx = rx[8:8 + ln], rx[8 + ln:]
                if cmd == ss.CMD_HELLO:
                    info = (2, 1234, self.max_rate, 9_000_000, 6, 1, 21, 24_000_000, 1_750_000_000,
                            12, self.min_decim, 0)
                    self._send(conn, ss.MSG_DEVICE_INFO, struct.pack("<12I", *info), seq)
                    self._send(conn, ss.MSG_CLIENT_SYNC, struct.pack("<9I", 1, 0, 435_000_000,
                               435_000_000, 435_000_000, 0, 0, 0, 0), seq)
                elif cmd == ss.CMD_SET_SETTING:
                    setting, value = struct.unpack("<II", body[:8])
                    self.settings[setting] = value
                    if setting == ss.SET_IQ_FREQUENCY:
                        self.retunes.append(value)
                        if sim:
                            sim.retune(value)
                        dev = self.stuck_device or value
                        self._send(conn, ss.MSG_CLIENT_SYNC, struct.pack("<9I", 1, 0, int(dev), int(value), int(value),
                                   0, 0, 0, 0), seq)
                    if setting == ss.SET_STREAMING_ENABLED:
                        stream = bool(value)
                        if stream and sim is None:
                            fs = self.max_rate / (1 << self.settings.get(ss.SET_IQ_DECIMATION, 0))
                            sim = SimSource(fs=fs, center=self.settings.get(ss.SET_IQ_FREQUENCY, 435e6),
                                            chunk=8192, **self.simkw)
                            gen = sim.blocks()
            if stream and gen is not None:
                x = next(gen)
                iq = np.empty(len(x) * 2, dtype="<i2")
                iq[0::2] = np.clip(x.real * self.scale, -32768, 32767)
                iq[1::2] = np.clip(x.imag * self.scale, -32768, 32767)
                seq += 1
                try:
                    self._send(conn, ss.MSG_INT16_IQ, iq.tobytes(), seq)
                except OSError:
                    return


if __name__ == "__main__":
    # python3 simsource.py [port]   -> a fake spyserver, to try scan.py --spy 127.0.0.1:PORT without hardware
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5555
    while True:
        s = FakeSpyServer("0.0.0.0", port)
        print(f"fake spyserver on :{port} (one client at a time)")
        s.start()
        s.join()
