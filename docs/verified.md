# What is verified

[← lorascan README](../README.md) · [all pages](../README.md#documentation)

**On a real Airspy R2 through a spyserver, with real satellites:** blind detection, a 125 kHz / 252-byte PROVES-Electra decode with a valid CRC, softlora decoding of 62.5 kHz SF8
CSTP frames with valid CRCs, the frame layout (against a TinyGS decode), and the Doppler identification (several
groups fit with rms under 15 Hz).

**Only against simulators or fake objects:** detector accuracy, false alarms and timing against ground truth; the sweep
and retune logic; the spyserver client against a loopback fake server; the web UI; and `radios.py` (native Airspy and
SoapySDR, tested in `test/test_radios.py` against fake libairspy / SoapySDR objects; the detector was also checked at
3 MS/s).

**Alias retry verified live:** on 2026-12-04 15:44:03 UTC the running scanner detected a burst at 436.896 MHz as SF10/125k, failed the CRC, retried at the same-slope pair and logged `same-slope alias: detected SF10/125k, decoded SF8/62k` with a good CRC (a 130-byte frame). It was one event. The same retry also decoded the saved snippet of an earlier SF10/125k detection offline: the SF10/125k detection at 437.4757 MHz (04:52 UTC, 2026-12-04) decoded with a good CRC as SF8/62.5k, a 130-byte frame with the same header as the frames on 437.48 that were detected at SF8/62.5k, at the first guess and at +/-31.2 kHz. That ran `tools/iqalias.py` on the saved snippet, which uses the same decode call as the live retry; the live retry itself has not yet fired on a real signal.

**Not yet verified:** the native Airspy and SoapySDR sources on real hardware; and softlora's frequency-offset sign
(`test/selftest_decode.py` is the check). `selftest_decode.py` currently fails in at least one environment (numpy 2.5.3),
where the synthetic transmitter's packets decode to garbage, so treat the simulator's decode results with care.

Reports of what happens on your hardware are the most useful contribution.
