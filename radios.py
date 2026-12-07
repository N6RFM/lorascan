# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Direct radio sources: Airspy R2 / Airspy Mini through libairspy, or anything through SoapySDR.

Same interface as spyserver.SpyServerSource and simsource.SimSource, which is what the engine uses:
    fs, describe(), start(center_hz), retune(center_hz), blocks(), close(), measure_rate()

Typical rates (the detector needs fs / bw to be an integer for every bandwidth in use):
    Airspy R2    2.5 MS/s (default) or 10 MS/s
    Airspy Mini  3 MS/s (default), 6 or 10 MS/s
Higher rates mean more CPU in the scanner: 2.5-3 MS/s is what the default settings are tuned for.

Nothing here has been run against real hardware by the author: see README "Not verified here".
"""
import ctypes
import ctypes.util
import queue
import threading
import time

import numpy as np


class RadioError(RuntimeError):
    pass


# --------------------------------------------------------------------------- shared base
class _StreamSource:
    """Producer thread / driver callback pushes complex64 chunks; the engine pulls them in blocks()."""

    def __init__(self, max_queue_s=6.0):
        self.fs = None
        self.max_queue_s = max_queue_s
        self._q = queue.Queue()
        self._queued = 0
        self._lock = threading.Lock()
        self._closed = False
        self.dropped_samples = 0        # lost inside the driver (USB)
        self.overflow_samples = 0       # lost because the engine did not keep up
        self.seq_gaps = 0               # kept for interface compatibility with the spyserver source
        self.measured_sps = None
        self.last_sync = None
        self.started = False

    def _push(self, x):
        with self._lock:
            self._q.put(x)
            self._queued += len(x)
            limit = int(self.max_queue_s * (self.fs or 2.5e6))
            while self._queued > limit:
                try:
                    old = self._q.get_nowait()
                except queue.Empty:
                    break
                self._queued -= len(old)
                self.overflow_samples += len(old)

    def blocks(self):
        while not self._closed:
            try:
                x = self._q.get(timeout=0.5)
            except queue.Empty:
                self._check_alive()
                continue
            with self._lock:
                self._queued -= len(x)
            yield x

    def _check_alive(self):
        pass

    def release(self):
        """Close the device so another program can open it; a later start() opens it again."""
        self.close()
        with self._lock:
            self._q = queue.Queue()
            self._queued = 0
        self._closed = False

    def measure_rate(self, seconds=2.5):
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
        return 0.0


# --------------------------------------------------------------------------- libairspy
FLOAT32_IQ = 0
_LIB_NAMES = ("libairspy.so.0", "libairspy.so", "libairspy.dylib", "airspy.dll", "libairspy-0.dll")


class _Transfer(ctypes.Structure):
    _fields_ = [("device", ctypes.c_void_p), ("ctx", ctypes.c_void_p), ("samples", ctypes.c_void_p),
                ("sample_count", ctypes.c_int), ("dropped_samples", ctypes.c_uint64),
                ("sample_type", ctypes.c_int)]


_CALLBACK = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(_Transfer))


def _load_airspy():
    names = list(_LIB_NAMES)
    found = ctypes.util.find_library("airspy")
    if found:
        names.insert(0, found)
    err = None
    for n in names:
        try:
            return ctypes.CDLL(n)
        except OSError as e:
            err = e
    raise RadioError("libairspy not found (%s). Debian/Ubuntu: sudo apt install libairspy0 airspy ; "
                     "macOS: brew install airspy" % err)


class AirspyNative(_StreamSource):
    """Airspy R2 or Mini straight through libairspy (ctypes, no extra Python package)."""

    def __init__(self, model="auto", fs=None, gain=None, gain_mode="sensitivity", serial=None,
                 bias_t=False, lib=None):
        super().__init__()
        self.model, self.req_fs, self.gain, self.gain_mode = model, fs, gain, gain_mode
        self.serial, self.bias_t = serial, bias_t
        self.lib = lib or _load_airspy()
        self.dev = ctypes.c_void_p()
        self.rates = []
        self.detected = None
        self._cb = _CALLBACK(self._on_samples)          # keep a reference: ctypes would free it
        self._opened = False

    def _chk(self, rc, what):
        if rc != 0:
            raise RadioError("libairspy %s failed (code %d)" % (what, rc))

    def connect(self):
        L = self.lib
        self._chk(L.airspy_init(), "airspy_init")
        if self.serial:
            rc = L.airspy_open_sn(ctypes.byref(self.dev), ctypes.c_uint64(int(str(self.serial), 16)))
        else:
            rc = L.airspy_open(ctypes.byref(self.dev))
        if rc != 0:
            raise RadioError("no Airspy found (code %d). Is it plugged in, and do you have udev permission "
                             "(or run once with sudo)? Another program (SDR++, SDR#, spyserver) may hold it." % rc)
        self._opened = True
        n = ctypes.c_uint32()
        self._chk(L.airspy_get_samplerates(self.dev, ctypes.byref(n), 0), "get_samplerates(count)")
        arr = (ctypes.c_uint32 * n.value)()
        self._chk(L.airspy_get_samplerates(self.dev, arr, n.value), "get_samplerates")
        self.rates = sorted(int(r) for r in arr)
        self.detected = "mini" if any(r in (3000000, 6000000) for r in self.rates) else "r2"
        if self.model not in ("auto", self.detected):
            raise RadioError("you asked for the %s but the connected Airspy offers rates %s (that is an %s)"
                             % (self.model, self.rates, self.detected))
        return dict(model=self.detected, rates=self.rates)

    def start(self, center_hz):
        if self.started:
            return self.fs
        if not self._opened:
            self.connect()
        L = self.lib
        fs = int(self.req_fs or (3e6 if self.detected == "mini" else 2.5e6))
        if fs not in self.rates:
            raise RadioError("this Airspy %s does not offer %.3f MS/s; it offers %s"
                             % (self.detected, fs / 1e6, ", ".join("%g" % (r / 1e6) for r in self.rates)))
        self._chk(L.airspy_set_sample_type(self.dev, FLOAT32_IQ), "set_sample_type")
        self._chk(L.airspy_set_samplerate(self.dev, ctypes.c_uint32(fs)), "set_samplerate")
        self._chk(L.airspy_set_freq(self.dev, ctypes.c_uint32(int(center_hz))), "set_freq")
        if self.gain is not None:
            fn = L.airspy_set_linearity_gain if self.gain_mode == "linearity" else L.airspy_set_sensitivity_gain
            self._chk(fn(self.dev, ctypes.c_uint8(int(self.gain))), "set_%s_gain" % self.gain_mode)
        if self.bias_t:
            self._chk(L.airspy_set_rf_bias(self.dev, ctypes.c_uint8(1)), "set_rf_bias")
        self.fs = float(fs)
        self._chk(L.airspy_start_rx(self.dev, self._cb, None), "start_rx")
        self.started = True
        return self.fs

    def retune(self, center_hz):
        self._chk(self.lib.airspy_set_freq(self.dev, ctypes.c_uint32(int(center_hz))), "set_freq")

    def _on_samples(self, tp):
        """Runs on libairspy's USB thread: copy out quickly and return 0 to keep streaming."""
        try:
            t = tp.contents
            if t.dropped_samples:
                self.dropped_samples += int(t.dropped_samples)
            n = int(t.sample_count)
            if n > 0 and t.samples:
                buf = (ctypes.c_float * (2 * n)).from_address(t.samples)
                self._push(np.frombuffer(buf, dtype=np.float32).copy().view(np.complex64))
        except Exception:                       # never let an exception cross into C
            return -1
        return 0

    def _check_alive(self):
        if self.started and self.lib.airspy_is_streaming(self.dev) != 1 and not self._closed:
            raise RadioError("Airspy stopped streaming (unplugged, or USB error)")

    def describe(self):
        g = "default gain" if self.gain is None else "%s gain %s" % (self.gain_mode, self.gain)
        return ("Airspy %s (native libairspy)  %s MS/s  %s%s  dropped by driver %d"
                % (self.detected or "?", "%g" % (self.fs / 1e6) if self.fs else "?", g,
                   "  bias-T ON" if self.bias_t else "", self.dropped_samples))

    def close(self):
        self._closed = True
        try:
            if self.started:
                self.lib.airspy_stop_rx(self.dev)
            if self._opened:
                self.lib.airspy_close(self.dev)
                self.lib.airspy_exit()
        except Exception:
            pass
        self.started = self._opened = False


# --------------------------------------------------------------------------- SoapySDR
class SoapySource(_StreamSource):
    """Any SoapySDR device (SoapyAirspy for R2/Mini, but also RTL-SDR, HackRF, SDRplay ...)."""

    def __init__(self, args="driver=airspy", fs=None, gain=None, bias_t=False, module=None):
        super().__init__()
        self.bias_t, self.bias_note = bias_t, ""
        if bias_t and "biastee" not in args:
            args = args + ",biastee=true"     # forks such as N6RFM/SoapyAirspy_n6rfm read it from the device string
        self.args, self.req_fs, self.gain = args, fs, gain
        if module is None:
            try:
                import SoapySDR as module
            except ImportError as e:
                raise RadioError("SoapySDR python bindings not found (%s). Debian/Ubuntu: sudo apt install "
                                 "python3-soapysdr soapysdr-module-airspy  -- and create the venv with "
                                 "--system-site-packages so it can see them." % e)
        self.S = module
        self.dev = self.stream = None
        self.thread = None
        self.error = None
        self.label = ""

    def connect(self):
        S = self.S
        try:
            self.dev = S.Device(self.args)
        except Exception as e:
            raise RadioError("SoapySDR could not open '%s': %s. List devices with: SoapySDRUtil --find" % (self.args, e))
        self.label = str(self.dev.getHardwareKey())
        return dict(hardware=self.label, rates=[float(r) for r in self.dev.listSampleRates(S.SOAPY_SDR_RX, 0)])

    def start(self, center_hz):
        if self.started:
            return self.fs
        S = self.S
        if self.dev is None:
            self.connect()
        rates = [float(r) for r in self.dev.listSampleRates(S.SOAPY_SDR_RX, 0)]
        fs = float(self.req_fs or (3e6 if 3e6 in rates else 2.5e6))
        if rates and fs not in rates:
            raise RadioError("device offers %s MS/s, not %g" % (", ".join("%g" % (r / 1e6) for r in rates), fs / 1e6))
        self.dev.setSampleRate(S.SOAPY_SDR_RX, 0, fs)
        self.dev.setFrequency(S.SOAPY_SDR_RX, 0, float(center_hz))
        if self.gain is not None:
            self.dev.setGainMode(S.SOAPY_SDR_RX, 0, False)
            self.dev.setGain(S.SOAPY_SDR_RX, 0, float(self.gain))
        if self.bias_t:
            # The device string already carries biastee=true (see __init__); also try the setting, which some drivers
            # use instead. A driver without it is not an error as long as the device string was honoured.
            try:
                self.dev.writeSetting("biastee", "true")
            except Exception as e:                 # noqa: BLE001
                self.bias_note = "writeSetting('biastee') failed (%s)" % e
        self.fs = fs
        self.stream = self.dev.setupStream(S.SOAPY_SDR_RX, S.SOAPY_SDR_CF32)
        self.dev.activateStream(self.stream)
        self.started = True
        self.thread = threading.Thread(target=self._reader, daemon=True, name="soapy-rx")
        self.thread.start()
        return self.fs

    def retune(self, center_hz):
        self.dev.setFrequency(self.S.SOAPY_SDR_RX, 0, float(center_hz))

    def _reader(self):
        buf = np.empty(1 << 16, dtype=np.complex64)
        while not self._closed:
            try:
                r = self.dev.readStream(self.stream, [buf], len(buf), timeoutUs=500000)
            except Exception as e:
                self.error = "readStream: %s" % e
                return
            n = getattr(r, "ret", r if isinstance(r, int) else 0)
            if n > 0:
                self._push(buf[:n].copy())
            elif n == getattr(self.S, "SOAPY_SDR_OVERFLOW", -4):
                self.dropped_samples += len(buf)
            elif n not in (0, getattr(self.S, "SOAPY_SDR_TIMEOUT", -1)):
                self.error = "readStream returned %d" % n
                return

    def _check_alive(self):
        if self.error and not self._closed:
            raise RadioError(self.error)

    def describe(self):
        return ("SoapySDR '%s' (%s)  %s MS/s  gain %s  dropped by driver %d%s"
                % (self.args, self.label or "?", "%g" % (self.fs / 1e6) if self.fs else "?",
                   "default" if self.gain is None else self.gain, self.dropped_samples,
                   ("  bias-T: " + self.bias_note) if self.bias_note else ""))

    def close(self):
        self._closed = True
        th = getattr(self, "thread", None)
        if th is not None and th.is_alive() and th is not threading.current_thread():
            th.join(3.0)                           # the reader sees _closed within its 0.5 s read timeout
        try:
            if self.started:
                self.dev.deactivateStream(self.stream)
                self.dev.closeStream(self.stream)
        except Exception:
            pass
        self.started = False

    def release(self):
        super().release()
        self.dev = self.stream = None              # drop the device handle itself so the driver lets go of the radio
        self.error = None
