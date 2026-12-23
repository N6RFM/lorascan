# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Minimal SpyServer (Airspy) IQ client, INT16 / FLOAT / UINT8.

Constants are from the published spyserver_protocol.h. Message framing:
  client -> server : <cmd:u32><body_len:u32><body>
  server -> client : 20-byte header <protocol:u32><type:u32><stream:u32><seq:u32><body_len:u32><body>

Why not UINT8: with a strong carrier in band (TETRA at 438.45 MHz) 8-bit IQ leaves about
48 dB of range, and weak LoRa then sits in the quantization noise. INT16 costs 2x the
network rate (2.5 MS/s -> 10 MB/s = 80 Mbit/s) but keeps the full 12-bit ADC range.
"""
import socket
import struct
import time

import numpy as np

PROTOCOL_VERSION = (2 << 24) | (0 << 16) | 1700
CMD_HELLO, CMD_GET_SETTING, CMD_SET_SETTING, CMD_PING = 0, 1, 2, 3
SET_STREAMING_MODE, SET_STREAMING_ENABLED, SET_GAIN = 0, 1, 2
SET_IQ_FORMAT, SET_IQ_FREQUENCY, SET_IQ_DECIMATION, SET_IQ_DIGITAL_GAIN = 100, 101, 102, 103
FMT_UINT8, FMT_INT16, FMT_INT24, FMT_FLOAT, FMT_DINT4 = 1, 2, 3, 4, 5
STREAM_MODE_IQ_ONLY = 1
MSG_DEVICE_INFO, MSG_CLIENT_SYNC = 0, 1
MSG_UINT8_IQ, MSG_INT16_IQ, MSG_INT24_IQ, MSG_FLOAT_IQ = 100, 101, 102, 103

DEVICE_INFO_FIELDS = ("DeviceType", "DeviceSerial", "MaximumSampleRate", "MaximumBandwidth",
                      "DecimationStageCount", "GainStageCount", "MaximumGainIndex",
                      "MinimumFrequency", "MaximumFrequency", "Resolution",
                      "MinimumIQDecimation", "ForcedIQFormat")


class SpyServerError(RuntimeError):
    pass


class SpyServerSource:
    """Blocking IQ source with the interface the engine expects:
    fs, describe(), start(center_hz), retune(center_hz), blocks(), close()."""

    def __init__(self, host, port=5555, link_max_sps=2.5e6, decim_stage=None, gain=None,
                 fmt=FMT_INT16, name=b"lorascan", timeout=10.0):
        self.host, self.port = host, int(port)
        self.link_max, self.decim_stage, self.gain = link_max_sps, decim_stage, gain
        self.fmt, self.name, self.timeout = fmt, name, timeout
        self.sock = None
        self.info = {}
        self.fs = None
        self.last_sync = None
        self.sync_n = 0                             # ClientSync messages seen so far
        self.seq_gaps = 0
        self._last_seq = None
        self.measured_sps = None

    # ------------------------------------------------------------------ plumbing
    def _recv_exact(self, n):
        buf = bytearray(n)
        view, got = memoryview(buf), 0
        while got < n:
            k = self.sock.recv_into(view[got:], n - got)
            if k == 0:
                raise SpyServerError("connection closed by server")
            got += k
        return buf

    def _send_cmd(self, cmd, body=b""):
        self.sock.sendall(struct.pack("<II", cmd, len(body)) + body)

    def _set(self, setting, value):
        self._send_cmd(CMD_SET_SETTING, struct.pack("<II", setting, int(value) & 0xFFFFFFFF))

    def _read_msg(self):
        hdr = self._recv_exact(20)
        _pid, mtype, _stream, seq, size = struct.unpack("<IIIII", hdr)
        body = bytes(self._recv_exact(size)) if size else b""
        return mtype & 0xFFFF, seq, body

    # ---------------------------------------------------------------- connection
    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
        self._send_cmd(CMD_HELLO, struct.pack("<I", PROTOCOL_VERSION) + self.name)
        deadline = time.time() + self.timeout
        while time.time() < deadline and not self.info:
            mtype, _, body = self._read_msg()
            if mtype == MSG_DEVICE_INFO and len(body) >= 48:
                vals = struct.unpack("<12I", body[:48])
                self.info = dict(zip(DEVICE_INFO_FIELDS, vals))
            elif mtype == MSG_CLIENT_SYNC:
                self.last_sync = struct.unpack("<%dI" % (len(body) // 4), body)
                self.sync_n += 1
        if not self.info:
            raise SpyServerError("no device info from server (wrong port / not a spyserver?)")
        return self.info

    def _pick_stage(self):
        mx = float(self.info["MaximumSampleRate"])
        if self.decim_stage is not None:
            return int(self.decim_stage)
        stage = 0
        while mx / (1 << stage) > self.link_max * 1.0001 and stage < 16:
            stage += 1
        return max(stage, int(self.info.get("MinimumIQDecimation", 0)) if
                   self.info.get("MinimumIQDecimation", 0) < 12 else 0)

    def start(self, center_hz):
        if not self.info:
            self.connect()
        stage = self._pick_stage()
        self.stage = stage
        self.fs = float(self.info["MaximumSampleRate"]) / (1 << stage)
        forced = int(self.info.get("ForcedIQFormat", 0))
        self._set(SET_STREAMING_MODE, STREAM_MODE_IQ_ONLY)
        self._set(SET_IQ_FORMAT, self.fmt)
        self._set(SET_IQ_DECIMATION, stage)
        self._set(SET_IQ_FREQUENCY, int(center_hz))
        if self.gain is not None:
            self._set(SET_GAIN, self.gain)
        self._set(SET_STREAMING_ENABLED, 1)
        self.forced_format = forced
        return self.fs

    def retune(self, center_hz):
        self._set(SET_IQ_FREQUENCY, int(center_hz))

    def sync(self):
        """What the server last said about the radio (the ClientSync message), in Hz: can_control (0/1), device_center (the
        hardware), iq_center (this client's stream) and the stage the stream runs at. None before the first message."""
        v = self.last_sync
        if not v or len(v) < 5:
            return None
        return dict(can_control=int(v[0]), device_center=float(v[2]), iq_center=float(v[3]), stage=getattr(self, "stage", None), n=self.sync_n)

    def describe(self):
        i = self.info
        return (f"spyserver {self.host}:{self.port}  max {i.get('MaximumSampleRate', 0)/1e6:g} MS/s  "
                f"stage {getattr(self, 'stage', '?')} -> {self.fs/1e6 if self.fs else 0:g} MS/s  "
                f"fmt {['', 'UINT8', 'INT16', 'INT24', 'FLOAT'][self.fmt]}")

    def close(self):
        try:
            if self.sock:
                self._set(SET_STREAMING_ENABLED, 0)
                self.sock.close()
        except OSError:
            pass
        self.sock = None

    def release(self):
        """Give the radio back (the server sees the client leave) so another program can open it. A later start() reconnects."""
        self.close()
        self.info = {}
        self._last_seq = None

    # --------------------------------------------------------------------- data
    def _to_complex(self, mtype, body):
        if mtype == MSG_INT16_IQ:
            a = np.frombuffer(body, dtype="<i2")
            return (a.astype(np.float32) * (1.0 / 32768.0)).view(np.complex64)
        if mtype == MSG_FLOAT_IQ:
            return np.frombuffer(body, dtype="<f4").astype(np.float32).view(np.complex64)
        if mtype == MSG_UINT8_IQ:
            a = np.frombuffer(body, dtype=np.uint8).astype(np.float32)
            return ((a - 128.0) * (1.0 / 128.0)).view(np.complex64)
        return None

    def blocks(self):
        """Yield complex64 chunks as they arrive (blocking)."""
        while True:
            mtype, seq, body = self._read_msg()
            if mtype == MSG_CLIENT_SYNC:
                self.last_sync = struct.unpack("<%dI" % (len(body) // 4), body)
                self.sync_n += 1
                continue
            if mtype in (MSG_UINT8_IQ, MSG_INT16_IQ, MSG_FLOAT_IQ):
                if self._last_seq is not None and seq != (self._last_seq + 1) & 0xFFFFFFFF:
                    self.seq_gaps += 1
                self._last_seq = seq
                x = self._to_complex(mtype, body)
                if x is not None and len(x):
                    yield x

    def measure_rate(self, seconds=2.5):
        """Count samples over wall time; compares the stream with the expected fs."""
        n, t0 = 0, None
        for x in self.blocks():
            now = time.time()
            if t0 is None:
                t0 = now
                continue
            n += len(x)
            if now - t0 >= seconds:
                self.measured_sps = n / (now - t0)
                return self.measured_sps
