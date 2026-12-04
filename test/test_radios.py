# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
"""Tests radios.py against fake libairspy / SoapySDR objects (no hardware needed)."""
import ctypes, os, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
import radios

# ---------------------------------------------------------------- fake libairspy
class FakeLib:
    def __init__(self, rates):
        self.rates, self.calls, self.cb, self.stop = rates, [], None, False
    def __getattr__(self, name):
        def f(*a):
            self.calls.append((name, a))
            return 0
        return f
    def airspy_get_samplerates(self, dev, buf, n):
        if n == 0:
            ctypes.cast(buf, ctypes.POINTER(ctypes.c_uint32))[0] = len(self.rates)
        else:
            for i, r in enumerate(self.rates):
                buf[i] = r
        return 0
    def airspy_is_streaming(self, dev):
        return 1
    def airspy_start_rx(self, dev, cb, ctx):
        self.calls.append(("airspy_start_rx", ()))
        def run():
            n = 4096
            x = (np.arange(n) + 1j * np.arange(n)).astype(np.complex64)
            keep = (ctypes.c_float * (2 * n)).from_buffer_copy(x.view(np.float32).tobytes())
            t = radios._Transfer(None, None, ctypes.addressof(keep), n, 7, 0)
            for _ in range(5):
                assert cb(ctypes.pointer(t)) == 0
        threading.Thread(target=run).start()
        return 0

def native(model, rates, **kw):
    lib = FakeLib(rates)
    s = radios.AirspyNative(model, lib=lib, **kw)
    return s, lib

s, lib = native("auto", [2500000, 10000000], gain=14)
info = s.connect()
assert info["model"] == "r2", info
assert s.start(437e6) == 2.5e6
assert s.start(437e6) == 2.5e6                         # idempotent
names = [c[0] for c in lib.calls]
assert "airspy_set_sensitivity_gain" in names and "airspy_set_linearity_gain" not in names
it = s.blocks(); x = next(it)
assert x.dtype == np.complex64 and len(x) == 4096 and x[5] == 5 + 5j, x[:6]
assert s.dropped_samples >= 7
s.retune(438e6); assert lib.calls[-1][0] == "airspy_set_freq"
print("native R2 ok:", s.describe())
s.close()

s, lib = native("auto", [3000000, 6000000, 10000000], gain=10, gain_mode="linearity", bias_t=True)
s.connect(); assert s.detected == "mini"; assert s.start(437e6) == 3e6
names = [c[0] for c in lib.calls]
assert "airspy_set_linearity_gain" in names and "airspy_set_rf_bias" in names
s.close()
s, lib = native("mini", [2500000, 10000000])
try:
    s.connect(); raise SystemExit("FAIL: mini request on an R2 was accepted")
except radios.RadioError as e:
    print("model mismatch rejected:", e)
s, lib = native("r2", [2500000, 10000000], fs=3e6); s.connect()
try:
    s.start(437e6); raise SystemExit("FAIL: bad rate accepted")
except radios.RadioError as e:
    print("bad rate rejected:", e)

# queue overflow bookkeeping
b = radios._StreamSource(max_queue_s=0.001); b.fs = 1e6
for _ in range(10):
    b._push(np.zeros(500, np.complex64))
assert b.overflow_samples > 0 and b._queued <= 1000 + 500

# ---------------------------------------------------------------- fake SoapySDR
class FakeSoapy:
    SOAPY_SDR_RX, SOAPY_SDR_CF32, SOAPY_SDR_OVERFLOW, SOAPY_SDR_TIMEOUT = 1, "CF32", -4, -1
    class Result:
        def __init__(self, ret): self.ret = ret
    class Device:
        log = []
        def __init__(self, args): self.n = 0; FakeSoapy.Device.log.append(("open", args))
        def getHardwareKey(self): return "AirspyMini"
        def listSampleRates(self, d, c): return [3e6, 6e6, 10e6]
        def setSampleRate(self, d, c, v): self.log.append(("rate", v))
        def setFrequency(self, d, c, v): self.log.append(("freq", v))
        def setGainMode(self, d, c, v): pass
        def setGain(self, d, c, v): self.log.append(("gain", v))
        def setupStream(self, d, f): return "stream"
        def activateStream(self, s): pass
        def deactivateStream(self, s): pass
        def closeStream(self, s): pass
        def readStream(self, s, bufs, n, timeoutUs=0):
            time.sleep(0.01)
            bufs[0][:1000] = np.arange(1000) * (1 + 1j)
            return FakeSoapy.Result(1000)

ss = radios.SoapySource("driver=airspy", gain=12, module=FakeSoapy)
assert ss.connect()["hardware"] == "AirspyMini"
assert ss.start(437e6) == 3e6
x = next(ss.blocks()); assert len(x) == 1000 and x[3] == 3 + 3j
ss.retune(436e6)
assert ("freq", 436e6) in FakeSoapy.Device.log and ("gain", 12.0) in FakeSoapy.Device.log
ss.close()
print("soapy ok:", ss.describe())
# bias-T: goes into the device string (works with forks that read it there) and a missing writeSetting is not fatal
FakeSoapy.Device.log.clear()
sb = radios.SoapySource("driver=airspy", gain=12, bias_t=True, module=FakeSoapy)
assert sb.args == "driver=airspy,biastee=true", sb.args
sb2 = radios.SoapySource("driver=airspy,biastee=true", bias_t=True, module=FakeSoapy)
assert sb2.args.count("biastee") == 1
sb.start(436e6)                       # the fake device has no writeSetting: must not be fatal
assert "writeSetting" in sb.bias_note and "bias-T" in sb.describe(), sb.bias_note
sb.close()
print("soapy bias-T args ok")
print("OK")
