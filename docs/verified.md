# What is verified

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

**On a real Airspy R2 through a spyserver, with real satellites:** blind detection, a 125 kHz / 252-byte PROVES-Electra decode with a valid CRC, softlora decoding of 62.5 kHz SF8
CSTP frames with valid CRCs, the frame layout (against a TinyGS decode), and the Doppler identification (several
groups fit with rms under 15 Hz).

**Only against simulators or fake objects:** detector accuracy, false alarms and timing against ground truth; the sweep
and retune logic; the spyserver client against a loopback fake server; the web UI; and `radios.py` (native Airspy and
SoapySDR, tested in `test/test_radios.py` against fake libairspy / SoapySDR objects; the detector was also checked at
3 MS/s).

**Not yet verified:** the native Airspy and SoapySDR sources on real hardware; the same-slope alias retry on a real alias signal; and softlora's frequency-offset sign
(`test/selftest_decode.py` is the check). `selftest_decode.py` currently fails in at least one environment (numpy 2.5.3),
where the synthetic transmitter's packets decode to garbage, so treat the simulator's decode results with care.

Reports of what happens on your hardware are the most useful contribution.
